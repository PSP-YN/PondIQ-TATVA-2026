"""Static-host security header and inline-script CSP regression tests."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestVercelSecurityHeaders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config = json.loads((ROOT / "docs" / "vercel.json").read_text(encoding="utf-8"))
        cls.headers = {item["key"].lower(): item["value"] for item in config["headers"][0]["headers"]}
        cls.csp = cls.headers["content-security-policy"]
        cls.directives = {}
        for directive in cls.csp.split(";"):
            parts = directive.strip().split()
            if parts:
                cls.directives[parts[0]] = set(parts[1:])

    def test_repository_and_deployed_root_vercel_configs_stay_in_sync(self):
        root_config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
        docs_config = json.loads((ROOT / "docs" / "vercel.json").read_text(encoding="utf-8"))
        self.assertEqual(root_config, docs_config)

    def test_static_host_sets_baseline_browser_security_headers(self):
        self.assertEqual(self.headers["x-content-type-options"], "nosniff")
        self.assertEqual(self.headers["x-frame-options"], "DENY")
        self.assertIn("strict-transport-security", self.headers)
        self.assertIn("frame-ancestors 'none'", self.csp)
        self.assertIn("object-src 'none'", self.csp)

    def test_csp_allows_only_hashed_inline_scripts_from_repository_html(self):
        script_sources = self.directives["script-src"]
        self.assertIn("'self'", script_sources)
        for html_path in (ROOT / "docs").rglob("*.html"):
            content = html_path.read_text(encoding="utf-8")
            for attributes, body in re.findall(r"<script\b([^>]*)>([\s\S]*?)</script>", content, re.IGNORECASE):
                if re.search(r"\bsrc\s*=", attributes, re.IGNORECASE) or not body.strip():
                    continue
                digest = base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode("ascii")
                self.assertIn("'sha256-" + digest + "'", script_sources, f"CSP hash missing for {html_path}")
        self.assertNotIn("'unsafe-inline'", script_sources)

    def test_csp_allows_only_the_configured_hosted_api_for_cross_origin_fetches(self):
        connect_sources = self.directives["connect-src"]
        self.assertEqual(connect_sources, {"'self'", "https://pondiq-api-gg5w.onrender.com"})


if __name__ == "__main__":
    unittest.main()
