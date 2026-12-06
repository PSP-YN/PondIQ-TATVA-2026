"""Verified-email invitation and password-recovery integration tests."""

import asyncio
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from backend.asgi import create_asgi_app
from backend.mailer import MailDeliveryError
from backend.server import PondIQApp


class TestVerifiedEmailFlows(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pond = PondIQApp(db_path=Path(self.tmp.name) / "email.db")
        self.api = create_asgi_app(self.pond)
        self.env = patch.dict(os.environ, {"PONDIQ_PUBLIC_APP_URL": "https://pondiq.vercel.app"})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.pond.close()
        self.tmp.cleanup()

    def request(self, method, path, payload=None, headers=None):
        async def send():
            transport = httpx.ASGITransport(app=self.api)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                return await client.request(method, path, json=payload, headers=headers)
        return asyncio.run(send())

    def admin_token(self):
        response = self.request("POST", "/api/auth/login", {"username": "admin", "password": "pondiq123"})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["token"]

    def test_admin_invitation_verifies_email_and_is_single_use(self):
        headers = {"Authorization": f"Bearer {self.admin_token()}"}
        with patch("backend.asgi.send_transactional_email") as send_mail:
            invite = self.request("POST", "/api/invitations", {
                "username": "new-operator", "email": "new.operator@example.com",
                "display_name": "New Operator", "role": "operator",
            }, headers)
        self.assertEqual(invite.status_code, 202, invite.text)
        self.assertEqual(send_mail.call_count, 1)
        self.assertIn("https://pondiq.vercel.app/app/?invite=", send_mail.call_args.args[2])
        token = self.pond.conn.execute("SELECT token_hash FROM invitation_tokens").fetchone()[0]
        # The raw bearer token is delivered only by email; it is not stored in the database.
        self.assertNotIn(token, send_mail.call_args.args[2])
        raw = re.search(r"invite=([^\s]+)", send_mail.call_args.args[2]).group(1)
        accepted = self.request("POST", "/api/invitations/accept", {"token": raw, "password": "a-long-unique-passphrase"})
        self.assertEqual(accepted.status_code, 201, accepted.text)
        user = self.pond.conn.execute("SELECT email, email_verified_at FROM users WHERE username = 'new-operator'").fetchone()
        self.assertEqual(user["email"], "new.operator@example.com")
        self.assertTrue(user["email_verified_at"])
        replay = self.request("POST", "/api/invitations/accept", {"token": raw, "password": "another-long-password"})
        self.assertEqual(replay.status_code, 400)

    def test_password_reset_is_generic_single_use_and_revokes_sessions(self):
        token = self.admin_token()
        headers = {"Authorization": f"Bearer {token}"}
        with patch("backend.asgi.send_transactional_email") as verify_mail:
            email_change = self.request("POST", "/api/auth/email/change", {
                "email": "admin@example.com", "current_password": "pondiq" + str(123),
            }, headers)
        self.assertEqual(email_change.status_code, 202, email_change.text)
        email_token = re.search(r"verify_email=([^\s]+)", verify_mail.call_args.args[2]).group(1)
        verified_email = self.request("POST", "/api/auth/email/verify", {"token": email_token})
        self.assertEqual(verified_email.status_code, 200, verified_email.text)
        with patch("backend.asgi.send_transactional_email") as send_mail:
            response = self.request("POST", "/api/auth/password-reset/request", {"email": "admin@example.com"})
        self.assertEqual(response.status_code, 202)
        self.assertEqual(send_mail.call_count, 1)
        body = send_mail.call_args.args[2]
        raw = re.search(r"reset=([^\s]+)", body).group(1)
        reset = self.request("POST", "/api/auth/password-reset/confirm", {"token": raw, "password": "a-new-unique-password"})
        self.assertEqual(reset.status_code, 200, reset.text)
        self.assertEqual(self.pond.conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 0)
        old_session = self.request("GET", "/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(old_session.status_code, 401)
        replay = self.request("POST", "/api/auth/password-reset/confirm", {"token": raw, "password": "another-new-password"})
        self.assertEqual(replay.status_code, 400)

    def test_invitation_delivery_failure_does_not_leave_live_invitation(self):
        headers = {"Authorization": f"Bearer {self.admin_token()}"}
        with patch("backend.asgi.send_transactional_email", side_effect=MailDeliveryError("SMTP down")):
            response = self.request("POST", "/api/invitations", {
                "username": "pending-user", "email": "pending@example.com",
                "display_name": "Pending User", "role": "operator",
            }, headers)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.pond.conn.execute("SELECT COUNT(*) FROM invitation_tokens").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
