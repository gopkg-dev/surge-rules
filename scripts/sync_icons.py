#!/usr/bin/env python3
"""Download and validate Surge PNG icons defined in config/icons.json."""

from __future__ import annotations

import concurrent.futures
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "config" / "icons.json"
ICONS_DIR = ROOT_DIR / "icons"

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
USER_AGENT = "gopkg-dev-surge-rules/1.0 (+https://github.com/gopkg-dev/surge-rules)"


def fetch_png(url: str, retries: int = 3, timeout: int = 20) -> bytes:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status != 200:
                    raise RuntimeError(f"HTTP {resp.status}")
                data = resp.read()
                if not data.startswith(PNG_MAGIC):
                    raise RuntimeError("Response is not a valid PNG image")
                return data
        except (urllib.error.URLError, TimeoutError, RuntimeError) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(1.5 * attempt)
    raise RuntimeError(f"Failed to download {url}: {last_err}")


def main() -> int:
    spec = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    icons = spec["icons"]
    ICONS_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Syncing {len(icons)} icons...", file=sys.stderr)
    results: dict[str, bytes] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        fmap = {pool.submit(fetch_png, item["url"]): item["name"] for item in icons}
        for fut in concurrent.futures.as_completed(fmap):
            name = fmap[fut]
            results[name] = fut.result()

    for item in icons:
        name = item["name"]
        data = results[name]
        out = ICONS_DIR / name
        old = out.read_bytes() if out.exists() else None
        status = "UNCHANGED" if old == data else "UPDATED"
        if old != data:
            out.write_bytes(data)
        print(f"{name:28s} {len(data):7d} bytes  [{status}]")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
