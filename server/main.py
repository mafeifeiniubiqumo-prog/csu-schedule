# -*- coding: utf-8 -*-
"""服务入口：python -m server   （或 python server/main.py）"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn  # noqa: E402

from internal import config as C  # noqa: E402
from internal.api.app import app  # noqa: E402,F401


def main():
    host = os.getenv("ZONENAN_HOST", "127.0.0.1")
    port = int(os.getenv("ZONENAN_PORT", "8000"))
    reload = os.getenv("ZONENAN_RELOAD", "0") == "1"
    print(f"[*] data dir: {C.DATA}")
    print(f"[*] db: {C.DB_PATH}")
    uvicorn.run("internal.api.app:app", host=host, port=port, reload=reload)


if __name__ == "__main__":
    main()
