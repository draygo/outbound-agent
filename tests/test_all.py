import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import checks, crm

URL = "https://example.com/news"
BODY = "Acme opened a second support center last month. That adds shifts to staff. Open to a 15-minute look at your top call reasons?"


def make_run(d, body=BODY, hook=URL, subject="Acme support"):
    d = Path(d)
    (d / "research.json").write_text(json.dumps({
        "company": "Acme", "domain": "acme.com", "slug": "acme-com",
        "facts": [{"fact": "x", "source_url": URL, "date": "2026-01-01", "hook_text": "second support center"}],
        "persona": {"title": "VP Customer Experience", "name": None, "name_source_url": None}}))
    (d / "email.md").write_text(f"Subject: {subject}\nHook-source: {hook}\n\n{body}\n")
    return d / "email.md"


class ChecksTest(unittest.TestCase):
    def run_check(self, **kw):
        with tempfile.TemporaryDirectory() as d:
            return checks.check(make_run(d, **kw))

    def test_good_draft_passes(self):
        self.assertEqual(self.run_check(), [])

    def test_too_long(self):
        self.assertTrue(any("words" in p for p in self.run_check(body=("word " * 95) + "second support center?")))

    def test_dashes(self):
        for dash in ("\u2014", "\u2013"):
            self.assertTrue(any("dash" in p for p in self.run_check(body=BODY + f" a {dash} b")))

    def test_banned_words(self):
        for w in ("leverage", "seamless", "I hope this finds you well", "synergy"):
            self.assertTrue(any("banned" in p for p in self.run_check(body=BODY + " " + w)), w)

    def test_exactly_one_question(self):
        self.assertTrue(any("question" in p for p in self.run_check(body="Second support center. No ask here.")))
        self.assertTrue(any("question" in p for p in self.run_check(body=BODY + " Right?")))

    def test_hook_must_be_a_source(self):
        self.assertTrue(any("Hook-source" in p for p in self.run_check(hook="https://other.com")))

    def test_hook_text_must_be_in_body(self):
        self.assertTrue(any("hook text" in p for p in self.run_check(body="Totally different opener. Open to a call?")))

    def test_no_email_addresses(self):
        self.assertTrue(any("email address" in p for p in self.run_check(body=BODY + " Try jane@acme.com")))


class CrmTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.email = make_run(self.tmp.name)
        self.research = self.email.parent / "research.json"
        self.con = crm.connect(":memory:")

    def test_log_and_list(self):
        with mock.patch.dict("os.environ", {}, clear=False) as env:
            env.pop("HUBSPOT_TOKEN", None)
            with mock.patch.object(crm, "_hs") as hs:
                crm.log(self.research, self.email, self.con)
                hs.assert_not_called()
        out = crm.format_list(self.con)
        self.assertIn("Acme", out)
        self.assertIn("First touch drafted", out)
        self.assertNotIn("sent", out.replace("First touch drafted", ""))

    def test_relog_updates_one_account(self):
        crm.log(self.research, self.email, self.con)
        crm.log(self.research, self.email, self.con)
        self.assertEqual(self.con.execute("select count(*) from accounts").fetchone()[0], 1)
        self.assertEqual(self.con.execute("select count(*) from touches").fetchone()[0], 2)

    def test_page_shows_sources(self):
        crm.log(self.research, self.email, self.con)
        self.assertIn(URL, crm.render_page(self.con))

    def test_hubspot_creates_company_and_note(self):
        calls = []
        def fake(method, path, body=None):
            calls.append((method, path))
            return {"results": []} if "search" in path else {"id": "42"}
        with mock.patch.dict("os.environ", {"HUBSPOT_TOKEN": "t"}), mock.patch.object(crm, "_hs", fake):
            crm.log(self.research, self.email, self.con)
        self.assertEqual([c[1] for c in calls], [
            "/crm/v3/objects/companies/search", "/crm/v3/objects/companies", "/crm/v3/objects/notes"])

    def test_hubspot_failure_keeps_local_log(self):
        with mock.patch.dict("os.environ", {"HUBSPOT_TOKEN": "t"}), \
             mock.patch.object(crm, "_hs", side_effect=OSError("boom")):
            crm.log(self.research, self.email, self.con)
        self.assertEqual(self.con.execute("select count(*) from touches").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()


class SafeLinkTest(unittest.TestCase):
    def test_only_http_links(self):
        import crm
        self.assertIn('href="https://a.com/x"', crm.safe_link("https://a.com/x"))
        self.assertNotIn("href", crm.safe_link("javascript:alert(1)"))
        self.assertNotIn("href", crm.safe_link("https:///nohost"))
