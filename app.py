"""Start the single-user RAG Document Q&A workspace on loopback."""

import argparse, os
from pathlib import Path
import uvicorn
from src.api import ROOT, create_app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--data", type=Path, default=Path(os.environ.get("RAG_DATA_DIR", ROOT / "data"))
    )
    args = parser.parse_args()
    if not (ROOT / "web/dist/index.html").exists():
        print(
            "Web client missing. Run npm ci and npm run build from web/. API is still available."
        )
    uvicorn.run(
        create_app(args.data / "library.sqlite3"),
        host="127.0.0.1",
        port=args.port,
        access_log=False,
        proxy_headers=False,
    )


if __name__ == "__main__":
    main()
