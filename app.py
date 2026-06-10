"""
RAG Document Q&A System — Main Application
Ask questions from any PDF using RAG + Groq LLM + FAISS
Author: Paladugu Nandith Kumar
"""

import streamlit as st
import os
import time
from src.document_loader import DocumentLoader
from src.embedder import Embedder
from src.retriever import Retriever
from src.generator import Generator
from src.conversation import ConversationHistory
from src.utils import format_sources, get_file_info

# ── Page Config ────────────────────────────────────────────────
st.set_page_config(
    page_title="RAG Document Q&A",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
.main-title {
    font-size: 2.2rem; font-weight: 800;
    background: linear-gradient(135deg, #6366f1, #8b5cf6);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}
.sub-title { color: #6b7280; font-size: 0.95rem; margin-bottom: 1rem; }
.user-msg {
    background: #ede9fe; border-left: 4px solid #6366f1;
    border-radius: 0 12px 12px 12px; padding: 12px 16px; margin: 8px 0;
}
.bot-msg {
    background: #f0fdf4; border-left: 4px solid #22c55e;
    border-radius: 12px 0 12px 12px; padding: 12px 16px; margin: 8px 0;
}
.source-chip {
    display: inline-block; background: #dcfce7; color: #15803d;
    font-size: 11px; padding: 2px 8px; border-radius: 12px; margin: 2px;
}
.stats-card {
    background: #f8fafc; border: 1px solid #e2e8f0;
    border-radius: 10px; padding: 12px; text-align: center;
}
</style>
""", unsafe_allow_html=True)


def init_state():
    defaults = {
        "messages": [], "retriever": None, "generator": None,
        "history": ConversationHistory(), "doc_ready": False,
        "doc_name": None, "n_chunks": 0, "proc_time": 0.0
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def sidebar():
    with st.sidebar:
        st.markdown("## ⚙️ Settings")

        api_key = st.text_input("🔑 Groq API Key", type="password",
                                placeholder="gsk_...",
                                help="Free key at console.groq.com")
        if api_key:
            os.environ["GROQ_API_KEY"] = api_key

        model = st.selectbox("🤖 Model", [
            "llama3-8b-8192", "llama3-70b-8192",
            "mixtral-8x7b-32768", "gemma-7b-it"
        ])

        st.markdown("### 📐 Chunking")
        chunk_size    = st.slider("Chunk Size",    200, 1000, 500, 50)
        chunk_overlap = st.slider("Chunk Overlap",  0,  200,  50, 10)
        top_k         = st.slider("Top K",          1,    8,   4,  1,
                                   help="Chunks retrieved per query")

        st.markdown("### 📁 Upload")
        uploaded = st.file_uploader("PDF or TXT", type=["pdf", "txt"])

        disabled = not (uploaded and api_key)
        process  = st.button("⚡ Process Document", type="primary",
                              use_container_width=True, disabled=disabled)

        if not api_key:
            st.warning("Add your Groq API key to start")
        elif not uploaded:
            st.info("Upload a document to begin")

        if st.session_state.doc_ready:
            st.divider()
            st.markdown("### 📊 Stats")
            c1, c2 = st.columns(2)
            c1.metric("Chunks", st.session_state.n_chunks)
            c2.metric("Time",   f"{st.session_state.proc_time:.1f}s")
            st.success(f"✅ {st.session_state.doc_name}")

        if st.session_state.messages:
            st.divider()
            if st.button("🗑️ Clear Chat", use_container_width=True):
                st.session_state.messages = []
                st.session_state.history  = ConversationHistory()
                st.rerun()

    return uploaded, process, model, chunk_size, chunk_overlap, top_k, api_key


def process_doc(uploaded, model, chunk_size, chunk_overlap, api_key):
    t0 = time.time()

    with st.spinner("📄 Loading document..."):
        path = f"/tmp/{uploaded.name}"
        with open(path, "wb") as f:
            f.write(uploaded.getbuffer())
        loader  = DocumentLoader(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        chunks  = loader.load(path)

    with st.spinner("🔢 Embedding chunks..."):
        embedder   = Embedder()
        vectorstore = embedder.embed(chunks)

    with st.spinner("🤖 Initializing RAG chain..."):
        retriever = Retriever(vectorstore)
        generator = Generator(
            model_name=model,
            api_key=api_key
        )

    st.session_state.retriever  = retriever
    st.session_state.generator  = generator
    st.session_state.doc_ready  = True
    st.session_state.doc_name   = uploaded.name
    st.session_state.n_chunks   = len(chunks)
    st.session_state.proc_time  = time.time() - t0
    st.session_state.messages   = []
    st.session_state.history    = ConversationHistory()


def chat_ui():
    for msg in st.session_state.messages:
        if msg["role"] == "user":
            st.markdown(
                f'<div class="user-msg"><strong>You</strong><br>{msg["content"]}</div>',
                unsafe_allow_html=True
            )
        else:
            st.markdown(
                f'<div class="bot-msg"><strong>Assistant</strong><br>{msg["content"]}</div>',
                unsafe_allow_html=True
            )
            if msg.get("sources"):
                with st.expander(f"📚 View Sources ({len(msg['sources'])} chunks)", expanded=False):
                    for i, src in enumerate(msg["sources"], 1):
                        st.markdown(f"**[Chunk {i}]** ...{src[:250]}...")

    # Quick suggestions on first load
    if st.session_state.doc_ready and len(st.session_state.messages) == 0:
        st.markdown("**💡 Try asking:**")
        cols = st.columns(3)
        qs   = [
            "Summarize the main points",
            "What are the key conclusions?",
            "List all statistics mentioned"
        ]
        for col, q in zip(cols, qs):
            if col.button(q, use_container_width=True):
                handle_query(q)
                st.rerun()

    query = st.chat_input(
        "Ask a question about your document...",
        disabled=not st.session_state.doc_ready
    )
    if query:
        handle_query(query)
        st.rerun()


def handle_query(query: str):
    st.session_state.messages.append({"role": "user", "content": query})
    st.session_state.history.add("user", query)

    chunks  = st.session_state.retriever.retrieve(query)
    context = "\n\n---\n\n".join(c.page_content for c in chunks)
    history = st.session_state.history.format()
    answer  = st.session_state.generator.generate(query, context, history)
    sources = [c.page_content[:200] for c in chunks]

    st.session_state.history.add("assistant", answer)
    st.session_state.messages.append({
        "role": "assistant", "content": answer, "sources": sources
    })


def main():
    init_state()

    st.markdown('<p class="main-title">🧠 RAG Document Q&A</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="sub-title">Upload any PDF → Ask questions → Get answers grounded in your document</p>',
        unsafe_allow_html=True
    )

    uploaded, process, model, chunk_size, chunk_overlap, top_k, api_key = sidebar()

    if process and uploaded:
        process_doc(uploaded, model, chunk_size, chunk_overlap, api_key)
        st.success(f"✅ Ready! {st.session_state.n_chunks} chunks indexed.")
        st.rerun()

    if not st.session_state.doc_ready:
        c1, c2, c3 = st.columns(3)
        cards = [
            ("📄 Upload", "Add any PDF or TXT document"),
            ("⚡ Process", "Chunks are embedded into FAISS vector store"),
            ("💬 Ask", "Get precise answers with source references"),
        ]
        for col, (title, desc) in zip([c1, c2, c3], cards):
            col.markdown(
                f'<div class="stats-card"><h3>{title}</h3><p>{desc}</p></div>',
                unsafe_allow_html=True
            )
        st.info("👈 Add your Groq API key and upload a document in the sidebar!")
    else:
        chat_ui()


if __name__ == "__main__":
    main()
