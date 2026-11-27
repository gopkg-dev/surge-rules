#!/usr/bin/env python3
"""Download and validate Surge PNG icons and full country flags from config/icons.json."""

from __future__ import annotations

import concurrent.futures
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "config" / "icons.json"
ICONS_DIR = ROOT_DIR / "icons"

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
USER_AGENT = "gopkg-dev-surge-rules/1.0 (+https://github.com/gopkg-dev/surge-rules)"


def fetch_bytes(url: str, retries: int = 3, timeout: int = 25, auth: bool = False) -> bytes:
    headers = {"User-Agent": USER_AGENT}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if auth and token:
        headers["Authorization"] = f"Bearer {token}"
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status != 200:
                    raise RuntimeError(f"HTTP {resp.status}")
                return resp.read()
        except (urllib.error.URLError, TimeoutError, RuntimeError) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(1.5 * attempt)
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def fetch_png(url: str) -> bytes:
    data = fetch_bytes(url)
    if not data.startswith(PNG_MAGIC):
        raise RuntimeError(f"{url} did not return a valid PNG image")
    return data


def sync_service_icons(icons: list[dict[str, str]]) -> tuple[int, int]:
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    updated = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        fmap = {pool.submit(fetch_png, item["url"]): item["name"] for item in icons}
        results = {fmap[fut]: fut.result() for fut in concurrent.futures.as_completed(fmap)}

    for item in icons:
        name = item["name"]
        data = results[name]
        out = ICONS_DIR / name
        if not out.exists() or out.read_bytes() != data:
            out.write_bytes(data)
            updated += 1
    return len(icons), updated


def sync_flag_directory(flag_cfg: dict[str, str]) -> tuple[int, int]:
    repo = flag_cfg["repo"]
    branch = flag_cfg["branch"]
    remote_path = flag_cfg["path"]
    out_dir = ROOT_DIR / flag_cfg["output_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)

    api_url = f"https://api.github.com/repos/{repo}/contents/{remote_path}?ref={branch}"
    entries = json.loads(fetch_bytes(api_url, auth=True).decode("utf-8"))
    png_entries = [
        e for e in entries
        if e.get("type") == "file"
        and e.get("name", "").lower().endswith(".png")
        and not e.get("name", "").startswith(".")
    ]

    def download_one(entry: dict[str, str]) -> tuple[str, bytes]:
        name = entry["name"]
        raw_url = (
            f"https://raw.githubusercontent.com/{repo}/{branch}/{remote_path}/"
            f"{urllib.parse.quote(name)}"
        )
        return name, fetch_png(raw_url)

    updated = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        futures = [pool.submit(download_one, e) for e in png_entries]
        for fut in concurrent.futures.as_completed(futures):
            name, data = fut.result()
            out = out_dir / name
            if not out.exists() or out.read_bytes() != data:
                out.write_bytes(data)
                updated += 1

    return len(png_entries), updated


def main() -> int:
    spec = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    print("Syncing service icons...", file=sys.stderr)
    svc_total, svc_updated = sync_service_icons(spec["icons"])
    print(f"Service icons: {svc_total} total, {svc_updated} updated")

    if "flag_directory" in spec:
        print("Syncing country/region flags...", file=sys.stderr)
        flag_total, flag_updated = sync_flag_directory(spec["flag_directory"])
        print(f"Country flags: {flag_total} total, {flag_updated} updated")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
