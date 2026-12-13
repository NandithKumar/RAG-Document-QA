# RAG Document Q&A · Folio

**Compare document revisions, check claims against the source and export the values that changed.**

Paladugu Nandith Kumar · Local single-user development build · Python 3.11 / FastAPI / SQLite FTS5 / React / TypeScript / Tailwind

A travel policy changes its meal allowance from INR 700 to INR 950. Which rule applies now? Folio searches the newest revision by default. You can open the source passage, switch to the older revision, compare both versions and export the amounts alongside their source locations. The bundled example is fictional. This entire workflow runs without an API key or a model.

![Comparison of two revisions showing the old and new meal allowances](docs/screens/changes.jpg)

[Original system audit and product research](docs/AUDIT.md) · [Architecture, security and API](docs/ENGINEERING.md) · [Measured results](docs/TEST-REPORT.md) · [Tracker](docs/TRACKER.md) · [Changes](CHANGELOG.md)

## Run on Windows

Use a private directory on a local disk. Internet access is needed for setup. Check for Git, Python **3.11** with SQLite FTS5 and Node.js **24** with npm. Python 3.14 is outside the tested setup. Multiple Python versions can coexist.

```powershell
git --version
py -0p
py -3.11 --version
node --version
npm.cmd --version
```

Use PowerShell in a new folder on D. The example clones the development branch into a separate checkout to keep existing local edits safe.

```powershell
Set-Location D:\
git clone --branch dev/evidence-workspace https://github.com/NandithKumar/RAG-Document-QA.git Folio
Set-Location D:\Folio
.\Setup-Windows.cmd
.\Start-Folio.cmd --data D:\RAGData
```

Open [127.0.0.1:8000](http://127.0.0.1:8000) after startup. Stop with Ctrl+C. Reuse the start command and the same data folder on subsequent runs. Setup puts the Python environment, project dependencies and default package caches beside the checkout. It leaves your Ollama installation and model directory alone. Some tools still use the system temporary directory.

Already have a clean checkout? Run `git fetch origin` and `git switch dev/evidence-workspace` in it instead of cloning. Check `git status` before switching. Keep private files and exports outside the repository. Run setup after dependency or web source changes. It recreates `web/node_modules` from the lock file.

### Manual setup

The Windows scripts run the equivalent of these commands. Use a fresh environment for the upgrade.

```powershell
py -3.11 -m venv .folio-venv
.\.folio-venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix web ci
npm.cmd --prefix web run build
.\.folio-venv\Scripts\python.exe app.py --data D:\RAGData
```

Linux from the repository root, using the same Node version and Python 3.11 with venv support:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix web ci
npm --prefix web run build
python app.py
```

The backend serves the compiled browser client and API together. The default database is `data/library.sqlite3`. Set `RAG_DATA_DIR` in the OS or use `--data` to change it. No separate database service, GPU, model download or cloud subscription is required.

## Try the review workflow

1. Choose **Try sample policies** in an empty workspace. This indexes three documents including two revisions of the travel policy, four files in total. Add a workspace with **+** if your library already contains documents.
2. Ask **What is the meal allowance?** Open **S1** to see the passage in context. Choose the archived policy in **Search within** and repeat to see the previous amount.
3. Open **Compare**. Check the updated allowance, expense deadline and effective date. Select either passage to verify the original text. Export the differences to JSON.
4. Open **Extract**. Keep the extra field `Owner` and click **Extract fields**. Select a location to highlight its source. Download CSV or JSON. Review before relying on extracted data.
5. Open **Activity → Run evaluation**. Read the missed questions and download the JSON report. This uses an isolated synthetic dataset.
6. Use **Library → Add documents** for your own files. Upload a changed file with the same name to create a revision. Filter by file name or extension. Reindex rebuilds search from stored text. Deleting the newest revision brings back the previous surviving version.

![Search result and source preview](docs/screens/evidence.jpg)

[Search screen](docs/screens/search.jpg) · [Field extraction](docs/screens/fields.jpg) · [Mobile library](docs/screens/phone.jpg) · [Evaluation](docs/screens/evaluation.jpg)

All images above were captured from the running app in Chromium. The older `outputs/` directory belongs to the previous Streamlit UI.

## Document support

| Input | What appears in the preview |
| --- | --- |
| PDF with a text layer | Page-specific passages and skipped-page warnings. Run OCR separately for scans. |
| TXT, Markdown | UTF-8 text, paragraphs and recognized section headings |
| CSV | Header and value pairs with row numbers |
| DOCX | Paragraph text in the main document |
| PPTX | Text by slide XML number |
| XLSX | Sheet part, row and stored values, including cached formula values when present |

Maximum 8 MiB per file, 150 PDF pages, 5,000 passages per version. The database stores **extracted text**, metadata and any cached vectors. Keep your original files. This preview does not reproduce page layout, charts or every Office feature.

## Optional model settings

- **Evidence only** is the default. Leave the embedding field empty for fully offline keyword search. Results are excerpts.
- For local generation, check `ollama list`. In **Models** select **Ollama**, discover installed models and choose a local chat model such as `llama3.2:3b` if listed. Verify your own Ollama service and disable hosted routing before using sensitive data. No model is automatically installed or bundled.
- An optional dedicated Ollama embedding model enables experimental hybrid retrieval. Compare the two modes using the [evaluation instructions](docs/TEST-REPORT.md). The cache is built lazily. Initial indexing may take time.
- Groq, OpenAI and a trusted HTTPS OpenAI-compatible endpoint are optional. Discovery sends the supplied key to that provider. Each hosted question requires consent to share the search query and selected evidence. Charges and provider retention policies may apply. Start with synthetic documents.
- A generated claim must reference a returned passage and contain a matching quote. Check the interpretation yourself. An unavailable provider or failed check can leave you with evidence alone.

## What has been measured

On 28 answerable synthetic questions the keyword engine located the labelled passage in the top five **25 times**. It returned no evidence for **10 of 10** unsupported questions. Three paraphrases remain open. The dataset is small and was used during development. No live model accuracy score is claimed. See [the test report](docs/TEST-REPORT.md) for all misses, timings, dependency scans and reproduction steps.

## Development and migration

The original Git history, sample, module boundaries and six original regression tests remain. The new application replaces the Streamlit entry point. Use a fresh environment and reimport originals. Never import old FAISS pickle files. The original app has no durable session migration.

For Windows development after setup:

```powershell
.\.folio-venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:PLAYWRIGHT_BROWSERS_PATH = "D:\FolioBrowsers"
Push-Location web
npx.cmd playwright install chromium
Pop-Location
.\.folio-venv\Scripts\python.exe scripts\check.py
```

See [the engineering guide](docs/ENGINEERING.md) for the API, troubleshooting, backup procedure and security model. This build assumes a trusted single-user machine. Keep it on loopback. Workspaces organize data and provide no account authentication.

## Authorship and distribution

This upgrades Paladugu Nandith Kumar's original RAG Document Q&A repository. OpenAI ChatGPT / Codex assisted with the audit, implementation, tests, evaluation cases and documentation. The development branch records AI co-authorship. The owner still needs to validate real documents and model outputs. [Dependency notices and licensing questions](docs/NOTICES.md) remain relevant before any distribution or sale.
