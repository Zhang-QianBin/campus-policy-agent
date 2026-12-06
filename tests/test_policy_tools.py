import unittest
from unittest.mock import patch

from scripts.policy_tools import ReadPolicyTool


class ReadPolicyToolTests(unittest.TestCase):
    def setUp(self):
        self.tool = ReadPolicyTool()

    def test_registered_body_returns_text_and_source_url(self):
        result = self.tool.invoke({"source_id": "policy-002"})

        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["metadata"]["source_id"], "policy-002")
        self.assertEqual(result["page_url"], "https://i.hdu.edu.cn/mnews/_s2/c4/db/c50a50395/page.psp")
        self.assertEqual(result["records"][0]["type"], "body")
        self.assertIn("调整到11月10日至11日", result["records"][0]["text"])
        self.assertEqual(result["records"][0]["location"], {})

    def test_unknown_source_does_not_call_reader(self):
        with patch("scripts.policy_tools.read_document") as reader:
            result = self.tool.invoke({"source_id": "policy-999"})

        self.assertEqual(result["status"], "not_found")
        self.assertEqual(result["source_id"], "policy-999")
        reader.assert_not_called()

    def test_registered_body_read_failure_returns_read_error(self):
        with (
            patch("scripts.policy_tools.read_document", side_effect=FileNotFoundError("body.md")),
            self.assertLogs("scripts.policy_tools", level="WARNING"),
        ):
            result = self.tool.invoke({"source_id": "policy-002"})

        self.assertEqual(result["status"], "read_error")
        self.assertEqual(result["source_id"], "policy-002")
        self.assertNotIn("records", result)

    def test_source_without_parseable_body_does_not_read_an_attachment(self):
        sources = {"sources": [{
            "source_id": "policy-test",
            "files": [
                {"role": "body", "parse": False, "path": "body.md"},
                {"role": "attachment", "parse": True, "path": "attachments/guide.pdf"},
            ],
        }]}

        with (
            patch("scripts.policy_tools.load_sources", return_value=sources),
            patch("scripts.policy_tools.read_document") as reader,
        ):
            result = self.tool.invoke({"source_id": "policy-test"})

        self.assertEqual(result["status"], "read_error")
        self.assertEqual(result["source_id"], "policy-test")
        reader.assert_not_called()
