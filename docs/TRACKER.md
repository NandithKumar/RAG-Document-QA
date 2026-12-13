# Development tracker

Snapshot on 13 December 2026 · `dev/evidence-workspace` · pre-release

| Phase | Implemented and exercised | Open gate or next experiment |
| --- | --- | --- |
| 1. Audit and research | [Baseline inspection, reproduction, market evidence, technical choices and buyer test](AUDIT.md) | Obtain real buyer interviews and verify marketplace eligibility. |
| 2. Stabilization | Pinned dependency sets, bounded history, import checks, safer rendering and parser limits. Original tests retained. | Watch HTTP test client migration, rerun audits and add lock hashes. |
| 3. Architecture | FastAPI v1, SQLite schema version, React/TypeScript client and same-origin launch | Split remaining large view into feature components. Write and test migrations when schema changes. |
| 4. Document management | Persistent scoped passages, seven input types, versioning, deletion, reindex, duplicate detection, file filters, progress and text preview | Verify complex Office files, add optional OCR, folder metadata and durable import jobs. |
| 5. Retrieval and citations | BM25, deduplication, optional follow-up context, model adapters, quote checks, experimental local vectors and rank fusion with simulated model tests | Run real Ollama comparisons. Measure token budgets, semantic thresholds, answer quality and missed paraphrases. Try reranking or parent context only if useful on held-out cases. |
| 6. Review | Compare two revisions, identify numeric edits, extract literal fields with citations, download CSV and JSON | Test many-to-many edits and contradictions, add XLSX export if users need it. No automatic legal interpretation. |
| 7. Interface | Desktop and phone layouts, themes, library, search, settings, comparison, extraction, activity, benchmark and JSON API | Keyboard and screen-reader audit, long filename testing, saved queries and opt-in history. Keep external widgets disabled. |
| 8. Validation | [52 Python tests, four browser journeys, evaluation dataset and dependency scans](TEST-REPORT.md) | Recall below goal, no human-graded live-model results, no target-laptop load test. Expand security and adversarial corpus. |
| 9. Delivery | Windows setup and start scripts, CI definition, local demo, docs and screenshots | Check latest CI before merging. Harden deployment before networking. Docker, signed release, multi-user auth and public hosting deferred. |
| 10. Commercial assessment | Competitive comparison, preliminary [dependency inventory](NOTICES.md) and pilot plan | No evidence of demand for this specific build. Owner approval, rights review, support plan and pilot results are required before a commercial release. |

## Decisions to revisit with measurements

- Keep keyword search as default. The critical product test is whether a person can verify a changed policy quickly and correctly. Compare median verification time, missed changes and false positives with manual review.
- Keep local single-user storage until a workload demonstrates the need for a server database. At that point evaluate PostgreSQL with pgvector or a separate vector index. Store tenant identity and enforce access on every operation, including caches and exports.
- Run at least two repeated trials on the same hardware. Include cold start, warm cache, failed model, low disk space, resource use and recovery. Never mix a model benchmark with a keyword-only figure.

## Owner contribution for the next iteration

1. Choose two non-sensitive versions of a policy you understand. Before importing, write down which dates, amounts and exceptions changed.
2. Add ten questions in your own wording, including three whose answer is absent. Record the correct file and passage for the others. Keep these separate from the tuning set until the test.
3. Run the local comparison and follow each source. Document every wrong match and missing change. A useful first contribution is a regression test with a fictional equivalent of one failure.
4. Use the [model review instructions](TEST-REPORT.md) on an installed local chat model. Check number, unit, condition and negation in each answer. Report the model tag, RAM, latency and failed cases alongside any score.

### Interview walkthrough

Explain why searching only the latest version matters. Show an archived result next to its replacement. Point to `src/library.py` for the workspace predicate and write transaction, `src/retriever.py` for the ranking and `src/generator.py` for the quote checks. Finish with one missed paraphrase and the experiment you would run next. A matching citation tells the reviewer where the text came from. Only reading the source establishes whether it supports the conclusion.
