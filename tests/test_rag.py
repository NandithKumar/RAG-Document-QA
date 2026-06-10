"""
test_rag.py — Unit tests for RAG Document Q&A system
Author: Paladugu Nandith Kumar
"""

import unittest
from src.document_loader import DocumentLoader
from src.conversation import ConversationHistory
import tempfile
import os


class TestDocumentLoader(unittest.TestCase):

    def setUp(self):
        self.loader = DocumentLoader(chunk_size=100, chunk_overlap=10)

    def test_load_txt(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt',
                                         delete=False) as f:
            f.write("This is a test document. " * 50)
            path = f.name
        chunks = self.loader.load(path)
        self.assertGreater(len(chunks), 0)
        os.unlink(path)

    def test_chunk_size_respected(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt',
                                         delete=False) as f:
            f.write("word " * 500)
            path = f.name
        chunks = self.loader.load(path)
        for chunk in chunks:
            self.assertLessEqual(len(chunk.page_content), 200)
        os.unlink(path)

    def test_unsupported_format_raises(self):
        with self.assertRaises(ValueError):
            self.loader.load("test.docx")


class TestConversationHistory(unittest.TestCase):

    def test_add_and_format(self):
        h = ConversationHistory()
        h.add("user", "Hello")
        h.add("assistant", "Hi!")
        result = h.format()
        self.assertIn("User: Hello", result)
        self.assertIn("Assistant: Hi!", result)

    def test_max_turns_respected(self):
        h = ConversationHistory(max_turns=2)
        for i in range(10):
            h.add("user", f"msg {i}")
            h.add("assistant", f"resp {i}")
        formatted = h.format()
        self.assertNotIn("msg 0", formatted)

    def test_clear(self):
        h = ConversationHistory()
        h.add("user", "test")
        h.clear()
        self.assertEqual(h.format(), "No previous messages.")


if __name__ == "__main__":
    unittest.main()
