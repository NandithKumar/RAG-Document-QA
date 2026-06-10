"""
embedder.py — HuggingFace embeddings + FAISS vector store builder
Author: Paladugu Nandith Kumar
"""

from typing import List
from langchain.schema import Document
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings


class Embedder:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        print(f"Loading embedding model: {model_name}")
        self.embeddings = HuggingFaceEmbeddings(
            model_name=model_name,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True}
        )

    def embed(self, chunks: List[Document]) -> FAISS:
        """Embed document chunks into a FAISS vector store."""
        print(f"Embedding {len(chunks)} chunks...")
        store = FAISS.from_documents(chunks, self.embeddings)
        print("FAISS index built successfully!")
        return store

    def save(self, store: FAISS, path: str):
        store.save_local(path)
        print(f"Vector store saved: {path}")

    def load(self, path: str) -> FAISS:
        return FAISS.load_local(
            path, self.embeddings,
            allow_dangerous_deserialization=True
        )
