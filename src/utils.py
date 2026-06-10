"""
utils.py — Utility functions
Author: Paladugu Nandith Kumar
"""

import os
from typing import List


def format_sources(sources: List[str]) -> str:
    return "\n".join(f"[{i+1}] ...{s[:200]}..." for i, s in enumerate(sources))


def get_file_info(path: str) -> dict:
    size = os.path.getsize(path)
    return {
        "name": os.path.basename(path),
        "size": f"{size/1024:.1f} KB",
        "ext":  os.path.splitext(path)[1].lower()
    }
