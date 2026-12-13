# Engineering and operating guide

## Local architecture

```mermaid
flowchart TD
  A[React browser] -->|same origin| B[FastAPI on loopback]
  B -->|raw bytes| C[Short lived parser]
  C -->|located passages| D[(SQLite and FTS5)]
  B --> E[Scoped search]
  D --> E
  E -->|optional embeddings| F[Local Ollama]
  E --> G[Ranked evidence]
  G -->|optional chat| F
  G -->|per request consent| H[Hosted model]
  F -->|chat output| I[Quote and reference checks]
  H --> I
  I --> B
  G --> B
  D --> J[Compare and extract]
  J --> B
```

`app.py` binds Uvicorn to 127.0.0.1. `src/api.py` creates the application, static mount, resource gates and typed REST routes. Web UI state lives in `web/src/main.tsx`. `web/src/api.ts` defines request and response types, examples and downloads. The benchmark component is `web/src/Evaluation.tsx`.

### Ingestion and persistence

`src/parse_worker.py` launches in a separate interpreter with a reduced environment, byte streams and a 30 second timeout. Linux additionally limits the child's address space to 512 MiB. A process boundary limits crashes but does not sandbox hostile files. Windows still needs an OS memory constraint for untrusted deployment. The API processes one import and two search/evaluation requests concurrently per process. Processing runs off the event loop and the browser queues multiple files. There is no durable background queue.

`src/document_loader.py` validates names, extension, format and size. PDF text stays within page boundaries. UTF-8 inputs are decoded strictly. CSV uses the first record as the header. Office archives are limited to 1,200 entries and 24 MiB of declared uncompressed data. XML parsing uses defusedxml. No macros or formulas run. Slide numbers refer to part numbers, which can differ from presentation order. Spreadsheet values can include unformatted date serials. Text from drawings, comments, footnotes or embedded objects may be absent. The preview is extracted text. Keep originals to verify layout.

A block splits at up to 800 characters, preferring spaces, with 80 characters of overlap inside that block. Up to 1.2 million extracted characters and 5,000 passages per file. This is a character budget, so token counts vary. PDF pages without extractable text appear in the upload response. All-scan inputs require an external OCR pass.

`src/library.py` stores workspace, version, SHA-256, name, size, time, passage position, location and page. The original bytes are discarded after ingestion. Duplicate content in a workspace reuses the existing record, even with another name. Names are case sensitive. Search defaults to the newest surviving version per name. Select a document ID to include an archived version instead. IDs are stable for the lifetime of a record. Deleted version numbers can be reused. An immediate write transaction serializes checks and inserts. FTS triggers keep text search consistent with passage creation and deletion. Workspace ceiling is 200 versions or 25,000 passages.

### Search and generation

1. Normalize the first 24 significant query terms. Query SQLite FTS5 using quoted alternatives and BM25. Require 60% overlap after light English inflection normalization. Lexical candidates need an initial exact word match. Short queries and synonyms remain challenging.
2. Optional `src/embedder.py` uses Ollama's loopback embed endpoint. It caches normalized float arrays by passage and model name, batches 24 at a time, limits scope to 1,500 passages and checks elapsed time between batches. Cosine similarity must reach 0.60. This threshold is provisional and model dependent. Reindex after replacing model weights under an unchanged name.
3. `src/retriever.py` sums `1 / (60 + rank)` per result across ranked lists. Rank fusion avoids assuming cosine and BM25 values are comparable. Apply explicit weekday, email and numeric identifier checks, deduplicate repeated text within a version and return up to K sources. Cross-file repetitions remain attributable. A score is never presented as a probability.
4. Optional follow-up concatenates previous query text, limited to 200 characters, with the current question. It is a simple context aid. No previous model answers go to the provider. Leave it off for a topic change.
5. `src/generator.py` sends only selected text and the search query. The ranked text budget is 5,200 UTF-8 bytes. Ollama requests a 4,096-token context and up to 480 generated tokens. Hosted adapters request 480 output tokens. Some models may require different parameters. No automatic paid fallback. HTTP connections use a 3 second connection timeout and 45 second operation timeouts. One retry is allowed on connection errors or short 429/503 retry delays.
6. Model output must contain 1–5 claims and known source IDs. Quotes must occur verbatim. Checks cover question overlap, claim overlap, numbers, simple negation and a limited instruction-override pattern. A failed claim blocks the entire generated answer. These checks cannot guarantee truth, catch every injection or detect every contradiction. The user should read the passage, especially around exclusions.

`src/review.py` compares two passage sequences. Matching unique locations allow adjacent replacements to be shown independently. Changes to number strings are review flags. Large comparisons over two million possible passage pairs are rejected. Literal extraction supports ISO and slash dates, common currencies and up to ten labels in key/value text. Dates are patterns, not calendar validation. Review duplicated values from overlapping passages. Up to 2,000 extraction rows are returned. CSV quotes fields and prefixes formula-like cell values. Open exports as untrusted data.

## API v1

Send `X-RAG-Client: local` on every API request. Browser requests must be same origin. JSON bodies use `Content-Type: application/json`. Send uploads as raw bytes with the URL-encoded file name and a known Content-Length. The maximum JSON request size is 16 KiB. The versioned machine-readable schema is available at `GET /api/v1/schema` with the same header.

In this table `W` means `/api/v1/spaces/{workspace_id}` and `D` means `W/documents/{document_id}`. The initial workspace ID is `local`.

| Method | Path | Input or result |
| --- | --- | --- |
| GET, POST | `/api/v1/spaces` | List or create with `{"name":"Policies"}` |
| DELETE | `W` | Delete a non-default workspace and its data |
| GET, POST | `W/documents` | List versions or upload bytes with `?name=rules.md` |
| GET, DELETE | `D` | Preview passages or remove one version |
| POST | `D/reindex` | Refresh FTS and discard cached embeddings for that version |
| POST | `W/ask` | `{"question":"meal allowance","k":4}`, optionally `doc`, `follow_up`, `embedding`, `provider`, `model`, `key` and `consent` |
| GET | `W/compare?left=ID&right=ID` | Changed passage groups |
| POST | `D/extract?fmt=json` | `{"labels":["Owner"]}` or use `fmt=csv` |
| POST | `/api/v1/models` | `{"provider":"ollama"}` or a hosted provider and key |
| POST | `/api/v1/evaluation` | Run a synthetic keyword trial in a temporary database |

```powershell
$api = "http://127.0.0.1:8000/api/v1"
$headers = @{ "X-RAG-Client" = "local" }
Invoke-RestMethod "$api/spaces" -Headers $headers
$body = @{ question = "meal allowance"; k = 3 } | ConvertTo-Json
Invoke-RestMethod "$api/spaces/local/ask" -Headers $headers -Method Post -ContentType "application/json" -Body $body
```

A search response contains `sources`, `claims`, `status`, `query`, `ms` and `note`. Status is `evidence` for excerpts, `generated` for checked claims, `unverified` when checks fail or `insufficient` when retrieval is empty. Invalid input can return 400, 411, 413 or 422. Other cases include 403 for local guard failures, 404 for missing records, 429 for concurrency limits and 502 for provider discovery errors. Search can return 200 with a fallback note when a provider is unavailable.

## Privacy, migration and recovery

- This is a personal application. The header, host check and restrictive browser content policy reduce cross-site risks. Another local program can still call the API. Never forward the port, publish this service or put it on a shared host. Before team deployment add authenticated identities, per-document authorization before retrieval and export, TLS, rate limits, isolated parser workers, backup controls and access auditing.
- React displays plain source text. No model tools run. Logged application events include timings, counts and byte sizes. Access logging is disabled in the launcher. Avoid sharing raw error dumps. Credentials live in browser state and request memory. Do not set hosted keys in source files. `.env.example` documents settings only. Set `RAG_COMPATIBLE_URL` in the server environment only for a trusted HTTPS base including its API prefix. The compatible provider sends your key there.
- Enabling embeddings sends the question and scoped passage text to the local Ollama process, including for an evidence-only answer. Explicit cloud model tags are blocked locally. Verify the Ollama configuration, installed weights and any custom proxy. A loopback address cannot guarantee how another service routes data. Leave models and embeddings off for sensitive offline review.
- The SQLite file is plaintext. Choose an access-controlled, encrypted local disk. Stop the server before copying the entire data directory for backup. Restore into a new directory and launch with `--data` pointing to it. Schema initialization uses `PRAGMA user_version=1` and rejects newer schemas. Back up before future migrations. Reimport originals to move from the Streamlit project or to use a new parser.
- Deletes cascade to passages and cached vectors. Search entries are removed. Secure deletion is requested in SQLite but forensic erasure, OS caches, provider retention, separate exports and backups are outside these controls. Clear the tab, downloads and backups according to your retention requirements.
- If startup reports missing web assets, run setup again. For a port conflict use `python app.py --port 8090` with the intended data directory. For a missing model, check `ollama list` and the local service before retrying. Stop waiting aborts the browser request. Processing may continue until the server times out. Reindex clears stale vector caches. Search by a specific phrase if a paraphrase returns no results.
