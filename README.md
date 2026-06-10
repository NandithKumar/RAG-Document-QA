# 🧠 RAG Document Q&A System

An intelligent document question-answering system powered by **Retrieval Augmented Generation (RAG)**. Upload any PDF or text document and get precise, grounded answers with source references — powered by **Groq LLM**, **FAISS** vector search, and **HuggingFace** embeddings.

![Python](https://img.shields.io/badge/Python-3.8+-3776AB?style=flat-square&logo=python&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-0.1+-1C3C3C?style=flat-square)
![Groq](https://img.shields.io/badge/Groq-LLM-F55036?style=flat-square)
![FAISS](https://img.shields.io/badge/FAISS-Vector%20Store-0078D4?style=flat-square)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)

---

## 🎯 Live Demo Output

### Chat Interface
![RAG Chat Demo](outputs/demo_rag_chat.png)

### Sources Expanded View
![Sources View](outputs/demo_sources_expanded.png)

---

## 📌 Overview

Traditional keyword search fails on complex questions. This system uses **RAG**:
1. Document is split into semantic chunks
2. Chunks are embedded into a FAISS vector database
3. Most relevant chunks are retrieved for each question
4. Groq LLM generates a grounded, precise answer

**Zero hallucination** — answers only come from your document.

---

## 🏗️ Architecture

```
User Question
     │
     ▼
DocumentLoader → chunks (RecursiveCharacterTextSplitter)
     │
     ▼
Embedder → FAISS vector store (all-MiniLM-L6-v2)
     │
     ▼
Retriever → top-K relevant chunks
     │
     ▼
Generator → Groq LLM (llama3-8b-8192) → Answer + Sources
```

---

## ✨ Features

| Feature | Details |
|---------|---------|
| 📄 Document Support | PDF and TXT files |
| 🔢 Embeddings | HuggingFace `all-MiniLM-L6-v2` — free, local |
| 🗄️ Vector Store | FAISS — fast similarity search |
| 🤖 LLM | Groq API — llama3, mixtral, gemma |
| 💬 Multi-turn Chat | Conversation history maintained |
| 📚 Source References | Every answer shows retrieved chunks |
| ⚙️ Configurable | Chunk size, overlap, top-k, model |
| 🚀 Fast | Groq inference ~10x faster than OpenAI |

---

## 📁 Project Structure

```
RAG-Document-QA/
├── app.py                      # Main Streamlit application
├── src/
│   ├── __init__.py
│   ├── document_loader.py      # PDF/TXT loading & chunking
│   ├── embedder.py             # HuggingFace embeddings + FAISS builder
│   ├── retriever.py            # Similarity search retriever
│   ├── generator.py            # Groq LLM answer generator
│   ├── conversation.py         # Multi-turn history manager
│   └── utils.py                # Helper utilities
├── tests/
│   └── test_rag.py             # Unit tests
├── sample_docs/
│   └── ml_overview.txt         # Sample document to test with
├── outputs/
│   ├── demo_rag_chat.png       # Chat interface screenshot
│   └── demo_sources_expanded.png # Sources view screenshot
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## ⚙️ Setup & Installation

### 1. Clone the repo
```bash
git clone https://github.com/NandithKumar/RAG-Document-QA.git
cd RAG-Document-QA
```

### 2. Create virtual environment
```bash
python -m venv venv
source venv/bin/activate      # Linux/Mac
venv\Scripts\activate         # Windows
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Add Groq API key
```bash
cp .env.example .env
# Edit .env and add your key
```
👉 Get your **free** key at [console.groq.com](https://console.groq.com)

### 5. Run
```bash
streamlit run app.py
```

---

## 🚀 Quick Test

Try it immediately with the included sample document:
1. Run the app
2. Upload `sample_docs/ml_overview.txt`
3. Ask: *"What are the key deep learning architectures?"*

---

## 🧪 Tests

```bash
python -m pytest tests/
```

---

## 👤 Author

**Paladugu Nandith Kumar**
- 🎓 B.Tech CSE (AI & ML) — RGMCET, Kadapa
- 💼 [LinkedIn](https://www.linkedin.com/in/paladugunandith/)
- 🌐 [Portfolio](https://monumental-alfajores-8fa62e.netlify.app/)
- 📧 nandith1411@gmail.com

---

## 📄 License
MIT License
