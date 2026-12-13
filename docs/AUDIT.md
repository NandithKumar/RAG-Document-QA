# RAG Document Q&A • baseline review

13 December 2026 • original main at [39dfde1](https://github.com/NandithKumar/RAG-Document-QA/tree/39dfde1bf3c1e10f7414cb727f214ae0f5340291)

Reviewed all 15 tracked files, including the sample text, test suite and both screenshots. The original path goes from a Streamlit upload through a recursive character splitter, a CPU MiniLM model and in-memory FAISS, then a Groq chain. The user gets the answer and several prefixes of matching chunks.

## Reproduction

On isolated Linux with Python 3.12.16, stock unittest could not collect because LangChain was missing. In a separate environment with pytest, pypdf 7.3.1, langchain 1.6.0, langchain-community 0.4.2 and langchain-groq 1.2.1, running python -m pytest -q failed during collection at src/document_loader.py line 8. The error was ModuleNotFoundError for langchain.schema. No assertion in the six original cases ran. This is a compatible subset of the declared lower bounds. I did not install the entire unbounded Torch stack or call a paid provider to reproduce the import error.

An isolated run of the original ConversationHistory(max_turns=2) stored 1,000 messages and displayed four. An AST check found the Top K value returned from sidebar and assigned in main, with no downstream read. No Windows device, real cloud key or local Ollama installation was available to the inspection environment.

## Priorities

| Priority | Evidence in original files | Classification and response |
| --- | --- | --- |
| P0 | src/__init__.py imports the entire pipeline. Loader line 8 fails even for text-only tests. Other modules use old imports too. All eight dependency entries only specify lower bounds. The README omits pytest. | Reproduced collection failure. Decouple modules and lock a smaller runtime. |
| P0 | app.py 68–94, 119–123, 149–161 | Confirmed global environment mutation, predictable upload path, absent cleanup and unescaped HTML rendering. Cross-session disclosure and platform failures are risks. No live exploit or Windows run. Use request-local settings, bounded bytes, escaped text and local access. |
| P0 | src/embedder.py 32–36 | Dangerous deserialization enabled in a dormant helper. No UI path to it found. Do not migrate pickle files. Rebuild from original documents. |
| P0 | app.py 74–77 and src/generator.py 32 | All four IDs have [retirement entries](https://console.groq.com/docs/deprecations). Model and key changes after indexing don't rebuild the generator. The setup's .env does not populate the required UI field. Discover models per provider. |
| P1 | app.py 82, 130, 188–194, 211–214 | Confirmed ignored Top K, current question repeated in history and prompt, unbounded UI and history arrays. Raw question alone drives retrieval. A processing failure can leave a previously active document. |
| P1 | src/document_loader.py 32–51 | PDF pages are merged. Literal page markers are not metadata. Ignoring invalid UTF-8 loses data. Silent omissions on scanned pages. Equal overlap and size permitted in the UI. |
| P1 | src/retriever.py 16–22, src/generator.py 10–28 and 42–50 | Evidence and instructions share a prompt, no relevance gate, no validated references, provider failure returned as answer text. Screenshots show per-passage scores the visible chat path never calculates. Remove accuracy and speed guarantees. |
| P2 | app.py 125–143 | Model reconstructed per processing run, no durable catalogue, single-document session. Missing comparisons, structured export, isolation, evaluation, CI and retention controls. |
| Release | README 159–160 | MIT named but license text absent. Confirm ownership, sample provenance, notices and marketplace eligibility before offering terms. |

The lightweight loader, retrieval, generation and history boundaries are useful. Retain the module names, public DocumentLoader.load path, the example and regression tests. Replace global Streamlit state with an explicit API and workspace-scoped records.

## Product research and choices

Vendor capabilities, checked 13 December 2026, are claims from the linked documentation, not a comparative performance test.

| Product | Advertised capability | Design implication |
| --- | --- | --- |
| [AnythingLLM](https://docs.anythingllm.com/chatting-with-documents/introduction) | Attachments, scoped documents, retrieval and reranking | Workspace boundaries matter. |
| [RAGFlow](https://ragflow.io/docs) | Parsing, indexing and openable sources | Keep source locations through processing. |
| [Open WebUI](https://docs.openwebui.com/features/chat-conversations/rag/) | Retrieval, citations and hybrid options | Basic PDF chat is crowded. |
| [Dify](https://docs.dify.ai/en/use-dify/knowledge/create-knowledge/setting-indexing-methods) | Keyword, semantic and hybrid search, reranking | Compare retrieval modes before adding compute. |
| [AskYourPDF](https://askyourpdf.com/features/knowledge-base) | Cross-document Q&A | Multiple uploads alone are weak differentiation. |
| [Chatbase](https://www.chatbase.co/llm-info) | Business agents and integrations | Defer a public widget until there are tenant permissions. |

[Codester ChatPDF](https://www.codester.com/items/45895/ChatPDF---Chat-with-your-Documents-using-AI-SAAS) advertised a $35 regular license. [CodeCanyon's document category](https://codecanyon.net/search/document) showed GroundNote AI at $16 with one displayed sale. This is a marketplace counter, not verified revenue. No sales data for this project or defensible revenue forecast. [Gumroad](https://gumroad.com/help/article/155-things-you-cant-sell-on-gumroad) restricts resale of purchased software. Check platform and payout eligibility separately. [Envato policy](https://help.author.envato.com/hc/en-us/articles/13313674070681-AI-generated-content-policy-for-Market-and-Elements) restricts AI-generated content as a primary component. Do not submit this AI-assisted build as eligible without a determination. [Codester's seller page](https://www.codester.com/info/seller/) is not proof of AI eligibility either.

Hypothesis to validate with small teams and consultants: finding changed deadlines and amounts across two policy versions, with exact evidence for every difference, saves review time. Give five volunteers two synthetic policies. Time manual and assisted review in alternating order. Record missed changes, false changes and time to verify each source. Require at least four successful independent reviews, no missed critical changes and a median time saving of 25% before expanding the pilot. Ask whether they would pay for offline installation, templates or support. No demand interviews or purchases have happened here.

## Technical decision record

- The [LangChain migration guide](https://docs.langchain.com/oss/python/migrate/langchain-v1) documents a reduced namespace. Explicit interfaces and HTTP clients suffice for these few calls.
- Use [SQLite FTS5](https://www.sqlite.org/fts5.html) with BM25 for exact identifiers. Evaluate an optional [Ollama embedding](https://docs.ollama.com/api/embed) index and [rank fusion](https://learn.microsoft.com/en-us/azure/search/hybrid-search-ranking) against the same labels. Small local collections can use exact cosine scoring. Consider pgvector or Qdrant only after measuring the limit. Keep model files out of the project.
- [Ollama discovery](https://docs.ollama.com/api/tags) and [Groq's catalogue](https://console.groq.com/docs/models) avoid guessing model names. Sending content to a hosted model requires an explicit decision.
- Treat untrusted sources as data. See [OWASP RAG guidance](https://cheatsheetseries.owasp.org/cheatsheets/RAG_Security_Cheat_Sheet.html) and [pypdf extraction limits](https://pypdf.readthedocs.io/en/stable/user/extract-text.html). PDF size alone does not bound decoded memory.
- Targets before broader trials are Recall@5 ≥ .90, correct source references ≥ .95 and rejection of unsupported questions ≥ .90. Evaluate model faithfulness separately. Future Windows runs must include setup on D:, RAM measurement, file cleanup, reindex and restart. No claim of commercial readiness.
