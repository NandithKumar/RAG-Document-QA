"""
retriever.py — FAISS-based similarity retriever
Author: Paladugu Nandith Kumar
"""

from typing import List
from langchain.schema import Document
from langchain_community.vectorstores import FAISS


class Retriever:
    def __init__(self, vectorstore: FAISS, k: int = 4):
        self.vectorstore = vectorstore
        self.k = k

    def retrieve(self, query: str) -> List[Document]:
        """Retrieve top-k most relevant chunks for a query."""
        return self.vectorstore.similarity_search(query, k=self.k)

    def retrieve_with_scores(self, query: str):
        """Retrieve with relevance scores."""
        return self.vectorstore.similarity_search_with_score(query, k=self.k)
