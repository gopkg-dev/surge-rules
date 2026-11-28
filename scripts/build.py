#!/usr/bin/env python3
"""Build Surge RULE-SET files from configured upstream sources and local overrides.

Pure Python 3 standard library implementation (no third-party dependencies).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import ipaddress
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "config" / "sources.json"
RULES_DIR = ROOT_DIR / "rules"
DOMAINSET_DIR = RULES_DIR / "domainset"

USER_AGENT = "gopkg-dev-surge-rules/1.0 (+https://github.com/gopkg-dev/surge-rules)"

VALID_DOMAIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*$")
VALID_WILDCARD_RE = re.compile(r"^[a-z0-9.*?_-]+$")

SURGE_RULE_TYPES = {
    "DOMAIN",
    "DOMAIN-SUFFIX",
    "DOMAIN-KEYWORD",
    "DOMAIN-WILDCARD",
    "IP-CIDR",
    "IP-CIDR6",
    "IP-ASN",
    "PROCESS-NAME",
    "USER-AGENT",
    "URL-REGEX",
}

IP_RULE_TYPES = {"IP-CIDR", "IP-CIDR6", "IP-ASN"}

RULE_TYPE_ORDER = [
    "DOMAIN",
    "DOMAIN-SUFFIX",
    "DOMAIN-WILDCARD",
    "DOMAIN-KEYWORD",
    "IP-CIDR",
    "IP-CIDR6",
    "IP-ASN",
    "PROCESS-NAME",
    "USER-AGENT",
    "URL-REGEX",
]


def fetch_url(url: str, retries: int = 3, timeout: int = 25) -> str:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status != 200:
                    raise RuntimeError(f"HTTP {resp.status}")
                return resp.read().decode("utf-8", errors="replace")
        except (urllib.error.URLError, TimeoutError, RuntimeError) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(1.5 * attempt)
    raise RuntimeError(f"Failed to fetch {url} after {retries} attempts: {last_err}")


def strip_comment(line: str) -> str:
    line = line.strip()
    if not line or line.startswith("#") or line.startswith(";") or line.startswith("//"):
        return ""
    # Strip inline comments separated by whitespace
    for marker in (" //", "\t//", " #", "\t#"):
        idx = line.find(marker)
        if idx != -1:
            line = line[:idx].strip()
    return line


def normalize_domain(raw: str) -> str | None:
    d = raw.strip().lower().rstrip(".")
    if not d or " " in d or "/" in d or ":" in d:
        return None
    if VALID_DOMAIN_RE.match(d):
        return d
    return None


def parse_metacubex_domain(text: str) -> list[tuple[str, str, list[str]]]:
    rules: list[tuple[str, str, list[str]]] = []
    for raw_line in text.splitlines():
        line = strip_comment(raw_line)
        if not line or line.startswith("regexp:"):
            continue
        if line.startswith("+."):
            domain = normalize_domain(line[2:])
            if domain:
                rules.append(("DOMAIN-SUFFIX", domain, []))
        elif line.startswith("."):
            domain = normalize_domain(line[1:])
            if domain:
                rules.append(("DOMAIN-SUFFIX", domain, []))
        elif "*" in line or "?" in line:
            val = line.lower().strip()
            if VALID_WILDCARD_RE.match(val):
                rules.append(("DOMAIN-WILDCARD", val, []))
        else:
            domain = normalize_domain(line)
            if domain:
                rules.append(("DOMAIN", domain, []))
    return rules


def parse_loyalsoldier_domainset(text: str) -> list[tuple[str, str, list[str]]]:
    return parse_metacubex_domain(text)


def parse_metacubex_ip(text: str) -> list[tuple[str, str, list[str]]]:
    rules: list[tuple[str, str, list[str]]] = []
    for raw_line in text.splitlines():
        line = strip_comment(raw_line)
        if not line:
            continue
        try:
            net = ipaddress.ip_network(line, strict=False)
        except ValueError:
            continue
        rule_type = "IP-CIDR6" if net.version == 6 else "IP-CIDR"
        rules.append((rule_type, str(net), []))
    return rules


def parse_surge_ruleset(text: str) -> list[tuple[str, str, list[str]]]:
    rules: list[tuple[str, str, list[str]]] = []
    for raw_line in text.splitlines():
        line = strip_comment(raw_line)
        if not line:
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 2:
            # Handle bare DOMAIN-SET lines if mixed in
            if line.startswith("."):
                domain = normalize_domain(line[1:])
                if domain:
                    rules.append(("DOMAIN-SUFFIX", domain, []))
            continue
        rule_type = parts[0].upper()
        if rule_type not in SURGE_RULE_TYPES:
            continue
        value = parts[1]
        flags = [p.lower() for p in parts[2:] if p.lower() in {"no-resolve", "extended-matching"}]

        if rule_type in {"DOMAIN", "DOMAIN-SUFFIX"}:
            domain = normalize_domain(value)
            if domain:
                rules.append((rule_type, domain, flags))
        elif rule_type == "DOMAIN-WILDCARD":
            val = value.lower().strip()
            if val and VALID_WILDCARD_RE.match(val):
                rules.append((rule_type, val, flags))
        elif rule_type == "DOMAIN-KEYWORD":
            val = value.lower().strip()
            if val:
                rules.append((rule_type, val, flags))
        elif rule_type in {"IP-CIDR", "IP-CIDR6"}:
            try:
                net = ipaddress.ip_network(value, strict=False)
            except ValueError:
                continue
            canonical_type = "IP-CIDR6" if net.version == 6 else "IP-CIDR"
            rules.append((canonical_type, str(net), flags))
        elif rule_type == "IP-ASN":
            if value.isdigit():
                rules.append(("IP-ASN", value, flags))
        else:
            if value:
                rules.append((rule_type, value, flags))
    return rules


PARSERS = {
    "metacubex_domain": parse_metacubex_domain,
    "metacubex_ip": parse_metacubex_ip,
    "surge_ruleset": parse_surge_ruleset,
    "loyalsoldier_domainset": parse_loyalsoldier_domainset,
}


def is_excluded_domain(domain: str, excluded: set[str]) -> bool:
    if not excluded:
        return False
    if domain in excluded:
        return True
    parts = domain.split(".")
    for i in range(1, len(parts)):
        if ".".join(parts[i:]) in excluded:
            return True
    return False


def has_parent_suffix(domain: str, suffixes: set[str], include_self: bool) -> bool:
    if include_self and domain in suffixes:
        return True
    parts = domain.split(".")
    for i in range(1, len(parts)):
        if ".".join(parts[i:]) in suffixes:
            return True
    return False


def optimize_rules(
    raw_rules: list[tuple[str, str, list[str]]],
    force_no_resolve: bool,
    exclude_domains: list[str],
    exclude_rule_types: list[str] | None = None,
    exclude_asns: list[int | str] | None = None,
    exclude_keywords: list[str] | None = None,
) -> tuple[list[str], Counter[str]]:
    excluded = {d.strip().lower().rstrip(".") for d in exclude_domains if d.strip()}
    excluded_types = {t.strip().upper() for t in (exclude_rule_types or []) if t.strip()}
    excluded_asns = {int(str(a).strip()) for a in (exclude_asns or []) if str(a).strip().isdigit()}
    excluded_keywords = {k.strip().lower() for k in (exclude_keywords or []) if k.strip()}

    domains: set[str] = set()
    suffixes: set[str] = set()
    wildcards: set[str] = set()
    keywords: set[str] = set()
    ipv4_nets: list[ipaddress.IPv4Network] = []
    ipv6_nets: list[ipaddress.IPv6Network] = []
    asns: set[int] = set()
    others: dict[str, set[str]] = {}

    for rule_type, value, _flags in raw_rules:
        if rule_type in excluded_types:
            continue
        if rule_type == "DOMAIN":
            if not is_excluded_domain(value, excluded):
                domains.add(value)
        elif rule_type == "DOMAIN-SUFFIX":
            if not is_excluded_domain(value, excluded):
                suffixes.add(value)
        elif rule_type == "DOMAIN-WILDCARD":
            wildcards.add(value)
        elif rule_type == "DOMAIN-KEYWORD":
            if value not in excluded_keywords:
                keywords.add(value)
        elif rule_type == "IP-CIDR":
            ipv4_nets.append(ipaddress.IPv4Network(value, strict=False))
        elif rule_type == "IP-CIDR6":
            ipv6_nets.append(ipaddress.IPv6Network(value, strict=False))
        elif rule_type == "IP-ASN":
            asn_int = int(value)
            if asn_int not in excluded_asns:
                asns.add(asn_int)
        else:
            others.setdefault(rule_type, set()).add(value)

    # Prune redundant DOMAIN-SUFFIX covered by a broader parent DOMAIN-SUFFIX
    pruned_suffixes = {
        s for s in suffixes if not has_parent_suffix(s, suffixes, include_self=False)
    }

    # Prune redundant DOMAIN covered by any DOMAIN-SUFFIX
    pruned_domains = {
        d for d in domains if not has_parent_suffix(d, pruned_suffixes, include_self=True)
    }

    # Prune redundant DOMAIN-KEYWORD covered by a shorter substring DOMAIN-KEYWORD
    pruned_keywords = {
        k for k in keywords if not any(other != k and other in k for other in keywords)
    }

    # Collapse overlapping/adjacent CIDR ranges
    collapsed_v4 = list(ipaddress.collapse_addresses(ipv4_nets)) if ipv4_nets else []
    collapsed_v6 = list(ipaddress.collapse_addresses(ipv6_nets)) if ipv6_nets else []

    ip_suffix = ",no-resolve" if force_no_resolve else ""

    lines: list[str] = []
    counts: Counter[str] = Counter()

    for d in sorted(pruned_domains):
        lines.append(f"DOMAIN,{d}")
        counts["DOMAIN"] += 1

    for s in sorted(pruned_suffixes):
        lines.append(f"DOMAIN-SUFFIX,{s}")
        counts["DOMAIN-SUFFIX"] += 1

    for w in sorted(wildcards):
        lines.append(f"DOMAIN-WILDCARD,{w}")
        counts["DOMAIN-WILDCARD"] += 1

    for k in sorted(pruned_keywords):
        lines.append(f"DOMAIN-KEYWORD,{k}")
        counts["DOMAIN-KEYWORD"] += 1

    for net4 in collapsed_v4:
        lines.append(f"IP-CIDR,{net4}{ip_suffix}")
        counts["IP-CIDR"] += 1

    for net6 in collapsed_v6:
        lines.append(f"IP-CIDR6,{net6}{ip_suffix}")
        counts["IP-CIDR6"] += 1

    for asn in sorted(asns):
        lines.append(f"IP-ASN,{asn}{ip_suffix}")
        counts["IP-ASN"] += 1

    for rtype in RULE_TYPE_ORDER:
        if rtype in others:
            for val in sorted(others[rtype]):
                lines.append(f"{rtype},{val}")
                counts[rtype] += 1

    return lines, counts


def render_ruleset(spec: dict[str, Any], lines: list[str], counts: Counter[str]) -> str:
    header = [
        f"# NAME: {spec['name']}",
        f"# DESCRIPTION: {spec.get('description', '')}",
        f"# TOTAL: {len(lines)}",
    ]
    for rtype in RULE_TYPE_ORDER:
        if counts[rtype]:
            header.append(f"# {rtype}: {counts[rtype]}")
    if spec.get("sources"):
        header.append("# SOURCES:")
        for src in spec["sources"]:
            header.append(f"#   - {src['url']}")
    custom_files = get_custom_files(spec)
    if custom_files:
        header.append("# CUSTOM:")
        for cf in custom_files:
            header.append(f"#   - {cf}")
    header.append("")
    return "\n".join(header + lines) + "\n"


def get_custom_files(spec: dict[str, Any]) -> list[str]:
    files: list[str] = []
    if spec.get("custom"):
        files.append(spec["custom"])
    for f in spec.get("custom_files", []):
        if f not in files:
            files.append(f)
    return files


def build_all(check_only: bool = False) -> list[dict[str, Any]]:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    rulesets: list[dict[str, Any]] = config["rulesets"]

    # Collect unique URLs to fetch concurrently
    urls = sorted({src["url"] for spec in rulesets for src in spec.get("sources", [])})
    fetched: dict[str, str] = {}

    if urls:
        print(f"Fetching {len(urls)} upstream rule sources...", file=sys.stderr)
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            future_map = {pool.submit(fetch_url, u): u for u in urls}
            for fut in concurrent.futures.as_completed(future_map):
                u = future_map[fut]
                fetched[u] = fut.result()

    RULES_DIR.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []

    for spec in rulesets:
        name = spec["name"]
        raw_rules: list[tuple[str, str, list[str]]] = []

        for src in spec.get("sources", []):
            parser = PARSERS[src["type"]]
            raw_rules.extend(parser(fetched[src["url"]]))

        for cf in get_custom_files(spec):
            cpath = ROOT_DIR / cf
            if cpath.exists():
                raw_rules.extend(parse_surge_ruleset(cpath.read_text(encoding="utf-8")))

        lines, counts = optimize_rules(
            raw_rules=raw_rules,
            force_no_resolve=bool(spec.get("force_no_resolve", True)),
            exclude_domains=spec.get("exclude_domains", []),
            exclude_rule_types=spec.get("exclude_rule_types", []),
            exclude_asns=spec.get("exclude_asns", []),
            exclude_keywords=spec.get("exclude_keywords", []),
        )

        min_rules = int(spec.get("min_rules", 1))
        if len(lines) < min_rules:
            raise RuntimeError(
                f"Ruleset {name} produced only {len(lines)} rules (min_rules={min_rules}). Aborting."
            )

        content = render_ruleset(spec, lines, counts)
        out_path = RULES_DIR / f"{name}.list"
        old_content = out_path.read_text(encoding="utf-8") if out_path.exists() else None
        changed = old_content != content

        if not check_only and changed:
            out_path.write_text(content, encoding="utf-8")

        if spec.get("emit_domainset"):
            ds_lines: list[str] = []
            for line in lines:
                if line.startswith("DOMAIN,"):
                    ds_lines.append(line.split(",", 1)[1])
                elif line.startswith("DOMAIN-SUFFIX,"):
                    ds_lines.append("." + line.split(",", 1)[1])
            ds_content = "\n".join(ds_lines) + "\n"
            DOMAINSET_DIR.mkdir(parents=True, exist_ok=True)
            ds_path = DOMAINSET_DIR / f"{name}.txt"
            old_ds = ds_path.read_text(encoding="utf-8") if ds_path.exists() else None
            if old_ds != ds_content:
                changed = True
                if not check_only:
                    ds_path.write_text(ds_content, encoding="utf-8")

        results.append(
            {
                "name": name,
                "total": len(lines),
                "changed": changed,
                "counts": dict(counts),
            }
        )

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Surge rulesets.")
    parser.add_argument("--check", action="store_true", help="Validate without writing files.")
    parser.add_argument("--markdown-summary", action="store_true", help="Print Markdown summary table.")
    args = parser.parse_args()

    results = build_all(check_only=args.check)

    if args.markdown_summary:
        print("| Ruleset | Total | Changed |")
        print("| --- | ---: | :---: |")
        for r in results:
            mark = "yes" if r["changed"] else "no"
            print(f"| `{r['name']}.list` | {r['total']} | {mark} |")
    else:
        for r in results:
            status = "UPDATED" if r["changed"] else "UNCHANGED"
            print(f"{r['name']:15s} {r['total']:6d} rules  [{status}]")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
