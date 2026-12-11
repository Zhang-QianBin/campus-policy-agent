import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts.policy_index import PILOT_PATHS, PolicyDocumentLoader, open_policy_index, split_policy_documents


class PolicyIndexTests(unittest.TestCase):
    def test_loader_preserves_real_notice_and_pdf_provenance(self):
        notice, *pages = PolicyDocumentLoader([PILOT_PATHS[1], PILOT_PATHS[-1]]).load()

        self.assertEqual(notice.metadata["source_id"], "policy-002")
        self.assertEqual(notice.metadata["page_url"], "https://i.hdu.edu.cn/mnews/_s2/c4/db/c50a50395/page.psp")
        self.assertIn("调整到11月10日至11日", notice.page_content)
        self.assertTrue(any(page.metadata["page"] == 19 for page in pages))
        self.assertTrue(all(page.page_content.strip() for page in pages))

    def test_splitter_copies_page_and_source_to_each_chunk(self):
        pages = PolicyDocumentLoader([PILOT_PATHS[-1]]).load()
        page = next(document for document in pages if document.metadata["page"] == 19)

        chunks = split_policy_documents([page])

        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertEqual(chunk.metadata["page"], 19)
            self.assertEqual(chunk.metadata["page_url"], page.metadata["page_url"])
            self.assertGreaterEqual(chunk.metadata["start_index"], 0)

    def test_opening_an_unbuilt_index_does_not_create_a_collection(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "index"
            with patch("scripts.policy_index.Chroma") as vector_store:
                with self.assertRaises(FileNotFoundError):
                    open_policy_index(target, embeddings=None)

            vector_store.assert_not_called()
            self.assertFalse(target.exists())
