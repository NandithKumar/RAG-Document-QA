# Verification report · 13 December 2026

## Platform checks

[Hosted run 49135991476](https://github.com/NandithKumar/RAG-Document-QA/actions/runs/49135991476) passed on Windows and Ubuntu at commit 261b824, including the Windows setup script. That run preceded the human-review command and two tests. The exact current status is visible in the branch checks. A hosted runner does not establish performance on a specific laptop.

## Local checks

The combined check ran on Linux with CPython 3.11.18, Node 24.24.0, the locked dependencies and Chromium 140 via `CHROMIUM_PATH`. No keys, hosted calls, GPU or model downloads were used.

| Check | Observation |
| --- | --- |
| Python tests | 52 passed, including six original regression cases |
| Python statement coverage | 89% for `src`, 664 of 749 statements. Parser child process lines were outside collection. This excludes evaluation scripts and the UI. |
| TypeScript and Vite | Type checking and production build passed |
| Chromium end to end | 4 passed against the live local server, using temporary data |
| Python runtime audit | pip-audit reported no known vulnerabilities across 19 pinned packages |
| npm audit | No reported advisories in the locked dependency tree |

The API tests exercise scope isolation, malformed requests, duplicate imports, concurrent writes, consent, discovery, fallback and invalid citations. The PDF test generates a two-page file. Office test fixtures exercise minimal XML parts, so full-fidelity Office behavior remains unverified. The model tests use simulated HTTP or provider responses. Browser tests cover the sample review workflow, CSV download, mobile upload, literal HTML rendering, reload, deletion, workspace switching, unsupported queries, dark mode and evaluation. The mobile test originally raced library startup. It now waits for the visible Add documents control and selects a file through the browser chooser.

Known warnings include the Starlette TestClient transition away from httpx and Vite ignoring client directives in the icon package. Audit results are a point-in-time check. They cannot certify security.

## Retrieval trial

See [the 38 labelled questions](../evaluation/cases.json), [baseline](../evaluation/baseline.json), [updated run](../evaluation/results.json) and [evaluation code](../evaluation/run.py). Five fictional Markdown files contain 25 paragraphs. Each of the 28 answerable questions has one labelled passage. Ten questions have no supporting passage. Baseline refers to the first working keyword engine on this branch. The original main failed test collection.

| Metric | Baseline | Updated |
| --- | ---: | ---: |
| Recall@5 | 21/28 (75.0%) | 25/28 (89.29%) |
| Precision@5 | 0.1500 | 0.1786 |
| Mean reciprocal rank | 0.7500 | 0.8929 |
| Unsupported queries returning no results | 8/10 | 10/10 |
| Returned text matches its indicated source position | 23/23 | 25/25 |

Precision divides the number of labelled hits by five even if fewer results are returned. The highest possible value on this single-gold set is 0.20. MRR assigns zero to a miss. Locator integrity checks literal text and position, so a topically irrelevant result can still pass. The 95% generated-citation target is unmeasured. The 90% recall target is unmet. The 90% unsupported target was exceeded on this small development set only. No held-out quality claim.

The second run used the same labels after examining errors. Light inflection matching improved direct queries. Explicit identifiers, weekdays and email constraints filtered misleading matches. The remaining failures were **Can I work from home?**, **How many days until I get my money back?** and **How long is the guarantee?**. The next experiment should compare a local embedding model against this baseline on new unseen paraphrases before enabling it by default.

The saved updated trial measured median retrieval 4.063 ms, p95 236.189 ms, sampled Python process RSS 30.12 MiB and five tiny documents indexed in 0.0228 seconds (218.98 documents/s). This single shared-host run includes SQLite lookups and excludes upload, parser child startup, HTTP, UI and model generation. RSS is sampled between queries. Timings vary substantially between runs. Do not extrapolate throughput to large PDFs or a personal laptop.

![Real offline trial with three misses](screens/evaluation.jpg)

## Reproduce

After [setup](../README.md), use the environment with `requirements-dev.txt` installed. Install Chromium through Playwright in `web`. The development command rebuilds the web client before testing it.

```powershell
$python = ".\.folio-venv\Scripts\python.exe"
& $python scripts\check.py
& $python -m evaluation.run
npm.cmd --prefix web audit
```

For Linux use `python scripts/check.py` from the active environment. To recapture screenshots set `FOLIO_SHOTS=yes` in the process environment before running the suite. To rescan the Python runtime, install pip-audit separately and run `pip-audit -r requirements.txt --no-deps --disable-pip`. Dependencies are exact versions, without distribution hashes. [CI runs](https://github.com/NandithKumar/RAG-Document-QA/actions/workflows/ci.yml) show separate hosted runner status.

### Optional real Ollama checks

Use only installed local models. Run `ollama list` before these commands. Replace the example names with models actually available on your computer. The first command compares hybrid retrieval against the same labels. The second tests generation with keyword retrieval only. It may take several minutes on CPU.

```powershell
& $python -m evaluation.run --embedding "your-installed-embedding-model"
& $python -m evaluation.model_review --model "llama3.2:3b" --out data\review-01.json
```

Read each row in the saved JSON. For rows with generated claims, replace `correct` and `faithful` nulls with true or false. Mark correct only for a complete answer matching the question and expected evidence. Mark faithful only if **every** claim follows from its quote with the same scope, units, conditions and negation. Leave other fields intact. Have a second reviewer independently check disputed rows before publishing scores.

```powershell
& $python -m evaluation.model_review --score data\review-01.json
```

The automatic citation metric compares claims with the gold file, paragraph and literal quotation. Unsupported rejection counts empty validated answers on negative cases. Answer correctness includes all positives and scores abstentions as misses. Faithfulness uses only answered rows. The report withholds both subjective scores until the returned answers are graded. A missing provider stops the trial. The command will not overwrite an existing review.

### Before wider use

Record actual Windows memory, disk use, parser time and model latency on representative files. Include scans, non-English questions, document conflicts, malicious instructions, long tables and duplicate clauses. Create a held-out set before further tuning. Require successful source navigation, no workspace leakage and independent evaluation of generated citations.
