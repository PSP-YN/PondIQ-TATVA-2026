"""End-to-end tests for encrypted TOTP MFA and one-use recovery codes."""

import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
import pyotp
from cryptography.fernet import Fernet

from backend.asgi import create_asgi_app
from backend.server import PondIQApp


TEST_PASSWORD = "pondiq" + str(123)


class TestAccountMFA(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pond = PondIQApp(db_path=Path(self.tmp.name) / "mfa.db")
        self.api = create_asgi_app(self.pond)
        self.env = patch.dict(os.environ, {"PONDIQ_MFA_ENCRYPTION_KEY": Fernet.generate_key().decode("ascii")})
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

    def login(self):
        response = self.request("POST", "/api/auth/login", {"username": "manager", "password": TEST_PASSWORD})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["token"]

    def test_totp_enrollment_enforces_second_factor_and_one_time_recovery(self):
        token = self.login()
        auth = {"Authorization": f"Bearer {token}"}
        setup = self.request("POST", "/api/auth/mfa/setup", {"current_password": TEST_PASSWORD}, auth)
        self.assertEqual(setup.status_code, 200, setup.text)
        secret = setup.json()["secret"]
        self.assertIn("otpauth://totp/", setup.json()["provisioning_uri"])
        stored = self.pond.conn.execute("SELECT secret_ciphertext FROM user_mfa WHERE user_id = 'usr-manager'").fetchone()[0]
        self.assertNotEqual(stored, secret)

        codes_response = self.request("POST", "/api/auth/mfa/confirm", {"code": pyotp.TOTP(secret).now()}, auth)
        self.assertEqual(codes_response.status_code, 200, codes_response.text)
        recovery_codes = codes_response.json()["recovery_codes"]
        self.assertEqual(len(recovery_codes), 10)
        self.assertTrue(self.pond.mfa_enabled("usr-manager"))

        challenge = self.request("POST", "/api/auth/login", {"username": "manager", "password": TEST_PASSWORD})
        self.assertEqual(challenge.status_code, 200)
        self.assertTrue(challenge.json()["mfa_required"])
        self.assertNotIn("token", challenge.json())
        verified = self.request("POST", "/api/auth/mfa/verify", {
            "challenge_token": challenge.json()["challenge_token"], "code": pyotp.TOTP(secret).now(),
        })
        self.assertEqual(verified.status_code, 200, verified.text)
        self.assertTrue(verified.json()["token"])

        replay_challenge = self.request("POST", "/api/auth/login", {"username": "manager", "password": TEST_PASSWORD}).json()
        replay_totp = self.request("POST", "/api/auth/mfa/verify", {
            "challenge_token": replay_challenge["challenge_token"], "code": pyotp.TOTP(secret).now(),
        })
        self.assertEqual(replay_totp.status_code, 401)

        recovery_challenge = self.request("POST", "/api/auth/login", {"username": "manager", "password": TEST_PASSWORD}).json()
        recovery_login = self.request("POST", "/api/auth/mfa/verify", {
            "challenge_token": recovery_challenge["challenge_token"], "code": recovery_codes[0],
        })
        self.assertEqual(recovery_login.status_code, 200, recovery_login.text)
        replay_challenge = self.request("POST", "/api/auth/login", {"username": "manager", "password": TEST_PASSWORD}).json()
        replay = self.request("POST", "/api/auth/mfa/verify", {
            "challenge_token": replay_challenge["challenge_token"], "code": recovery_codes[0],
        })
        self.assertEqual(replay.status_code, 401)

    def test_invalid_mfa_code_does_not_issue_a_session(self):
        token = self.login()
        auth = {"Authorization": f"Bearer {token}"}
        setup = self.request("POST", "/api/auth/mfa/setup", {"current_password": TEST_PASSWORD}, auth).json()
        confirmed = self.request("POST", "/api/auth/mfa/confirm", {"code": pyotp.TOTP(setup["secret"]).now()}, auth)
        self.assertEqual(confirmed.status_code, 200)
        challenge = self.request("POST", "/api/auth/login", {"username": "manager", "password": TEST_PASSWORD}).json()
        before = self.pond.conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        response = self.request("POST", "/api/auth/mfa/verify", {
            "challenge_token": challenge["challenge_token"], "code": "000000",
        })
        self.assertEqual(response.status_code, 401)
        after = self.pond.conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        self.assertEqual(after, before)

    def test_mfa_setup_fails_closed_without_encryption_key(self):
        token = self.login()
        with patch.dict(os.environ, {}, clear=True):
            response = self.request("POST", "/api/auth/mfa/setup", {"current_password": TEST_PASSWORD}, {"Authorization": f"Bearer {token}"})
        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
