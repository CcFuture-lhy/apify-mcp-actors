import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock

from src.enricher import _clean_emails, enrich_and_audit_website, normalize_and_validate_url
from src.mcp_server import handle_request


class TestB2BEnricher(unittest.TestCase):
    def test_ssrf_and_url_validation(self) -> None:
        self.assertEqual(normalize_and_validate_url("example.com"), "https://example.com/")
        with self.assertRaises(ValueError):
            normalize_and_validate_url("http://127.0.0.1/admin")
        with self.assertRaises(ValueError):
            normalize_and_validate_url("http://localhost:8000")

    def test_email_cleaning(self) -> None:
        cleaned = _clean_emails(["Sales@AcmeRoofing.com", "icon@2x.png", "test@example.com", "sales@acmeroofing.com"])
        self.assertEqual(cleaned, ["sales@acmeroofing.com"])

    def test_full_audit_scoring_and_mcp(self) -> None:
        html = """
        <html><head><title>Acme Plumbing Home</title></head>
        <body>
          <p>Call us at (512) 555-0199 or email info@acmeplumbing.com</p>
          <a href="tel:512555">Bad Phone</a>
          <a href="https://linkedin.com/company/acme-plumbing">LI</a>
          <script src="https://img1.wsimg.com/site.js"></script>
          <footer>Copyright © 2019 Acme Plumbing</footer>
        </body></html>
        """
        resp = MagicMock()
        resp.status_code = 200
        resp.url = "http://acmeplumbing.com/"
        resp.text = html
        resp.headers = {"content-type": "text/html"}
        client = AsyncMock()
        client.get = AsyncMock(return_value=resp)

        rec = asyncio.run(enrich_and_audit_website("http://acmeplumbing.com", crawl_contact_pages=False, client=client))
        self.assertEqual(rec["primary_email"], "info@acmeplumbing.com")
        self.assertIn("GoDaddy Builder", rec["tech_stack"])
        self.assertEqual(rec["copyright_year"], 2019)
        self.assertEqual(rec["lead_priority"], "hot")
        self.assertGreaterEqual(rec["redesign_opportunity_score"], 60)

        init_resp = asyncio.run(handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}))
        self.assertEqual(len(init_resp["result"]["tools"]), 2)


if __name__ == "__main__":
    unittest.main()
