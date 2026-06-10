"""
generator.py — Groq LLM response generator with RAG prompt
Author: Paladugu Nandith Kumar
"""

from langchain_groq import ChatGroq
from langchain.prompts import ChatPromptTemplate
from langchain.schema.output_parser import StrOutputParser

PROMPT = ChatPromptTemplate.from_template("""
You are a precise document assistant. Answer ONLY from the context provided.
If the answer is not in the context, say: "I couldn't find this in the document."

Rules:
- Be concise but complete
- Reference page numbers or sections when available
- Never fabricate information

Context:
{context}

Conversation History:
{history}

Question: {question}

Answer:
""")


class Generator:
    def __init__(self, model_name: str = "llama3-8b-8192",
                 api_key: str = None, temperature: float = 0.2):
        self.llm = ChatGroq(
            model_name=model_name,
            groq_api_key=api_key,
            temperature=temperature,
            max_tokens=1024
        )
        self.chain = PROMPT | self.llm | StrOutputParser()

    def generate(self, question: str, context: str, history: str = "") -> str:
        try:
            return self.chain.invoke({
                "question": question,
                "context":  context,
                "history":  history or "No previous messages."
            })
        except Exception as e:
            return f"Error generating answer: {str(e)}"
