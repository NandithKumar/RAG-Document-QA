# Development history

## Unreleased · 0.2.0 development branch · 13 December 2026

- Audited main at `39dfde1`. Reproduced the dependency failure and history growth. Recorded the original implementation's risks and product research in [the audit](docs/AUDIT.md).
- Reworked the existing Python modules. Removed the mandatory model stack, unsafe index loader and shared process keys. Added bounded parsing and persistent SQLite workspaces.
- Added versioned REST routes, opt-in model adapters, local hybrid retrieval, checks for cited claims and an explicit evidence-only path.
- Added text comparison, numeric change flags, field extraction, exports and an original web client named Folio.
- Recorded labelled retrieval runs, built an isolated evaluation screen and added a separate offline model review tool. Added Windows scripts and a two-platform CI workflow.

**Migration.** The former Streamlit command, LangChain-specific interfaces and FAISS serialization format are no longer used. Install fresh dependencies, rebuild the browser client and upload original documents. Keep any old data until the new library has been verified. See [the setup guide](README.md) and [engineering notes](docs/ENGINEERING.md).

This is branch work. No release, marketplace listing or network deployment has been made.
