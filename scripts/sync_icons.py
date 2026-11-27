#!/usr/bin/env python3
"""Download and validate Surge PNG icons and ISO 3166-1 alpha-2 country flags."""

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

# Mapping from Semporia/Hand-Painted-icon Rounded_Rectangle filenames to ISO 3166-1 alpha-2 codes
# (plus EU, UN, XK).
FLAG_NAME_TO_ISO2: dict[str, str] = {
    "Afghanistan.png": "AF",
    "Aland_Islands.png": "AX",
    "Albania.png": "AL",
    "Algeria.png": "DZ",
    "American_Samoa.png": "AS",
    "Andorra.png": "AD",
    "Angola.png": "AO",
    "Anguilla.png": "AI",
    "Antigua_And_Barbuda.png": "AG",
    "Argentina.png": "AR",
    "Armenia.png": "AM",
    "Aruba.png": "AW",
    "Australia.png": "AU",
    "Austria.png": "AT",
    "Azerbaijan.png": "AZ",
    "Bahamas.png": "BS",
    "Bahrain.png": "BH",
    "Bangladesh.png": "BD",
    "Barbados.png": "BB",
    "Belarus.png": "BY",
    "Belgium.png": "BE",
    "Belize.png": "BZ",
    "Benin.png": "BJ",
    "Bermuda.png": "BM",
    "Bhutan.png": "BT",
    "Bolivia.png": "BO",
    "Bonaire.png": "BQ",
    "Bosnia_And_Herzegovina.png": "BA",
    "Botswana.png": "BW",
    "Brazil.png": "BR",
    "British_Indian_Ocean_Territory.png": "IO",
    "British_Virgin_Islands.png": "VG",
    "Brunei.png": "BN",
    "Bulgaria.png": "BG",
    "Burkina_Faso.png": "BF",
    "Burundi.png": "BI",
    "Cambodia.png": "KH",
    "Cameroon.png": "CM",
    "Canada.png": "CA",
    "Cape_Verde.png": "CV",
    "Cayman_Islands.png": "KY",
    "Central_African_Republic.png": "CF",
    "Chad.png": "TD",
    "Chile.png": "CL",
    "China.png": "CN",
    "Christmas_Island.png": "CX",
    "Cocos_Island.png": "CC",
    "Colombia.png": "CO",
    "Comoros.png": "KM",
    "Cook_Islands.png": "CK",
    "Costa_Rica.png": "CR",
    "Croatia.png": "HR",
    "Cuba.png": "CU",
    "Curacao.png": "CW",
    "Cyprus.png": "CY",
    "Czech_Republic.png": "CZ",
    "Democratic_Republic_Of_Congo.png": "CD",
    "Denmark.png": "DK",
    "Djibouti.png": "DJ",
    "Dominica.png": "DM",
    "Dominican_Republic.png": "DO",
    "East_Timor.png": "TL",
    "Ecuador.png": "EC",
    "Egypt.png": "EG",
    "El_Salvador.png": "SV",
    "Equatorial_Guinea.png": "GQ",
    "Eritrea.png": "ER",
    "Estonia.png": "EE",
    "Ethiopia.png": "ET",
    "European_Union.png": "EU",
    "Falkland_Islands.png": "FK",
    "Faroe_Islands.png": "FO",
    "Fiji.png": "FJ",
    "Finland.png": "FI",
    "France.png": "FR",
    "French_Polynesia.png": "PF",
    "Gabon.png": "GA",
    "Gambia.png": "GM",
    "Georgia.png": "GE",
    "Germany.png": "DE",
    "Ghana.png": "GH",
    "Gibraltar.png": "GI",
    "Greece.png": "GR",
    "Greenland.png": "GL",
    "Grenada.png": "GD",
    "Guam.png": "GU",
    "Guatemala.png": "GT",
    "Guinea.png": "GN",
    "Guinea_Bissau.png": "GW",
    "Guyana.png": "GY",
    "Haiti.png": "HT",
    "Honduras.png": "HN",
    "Hong_Kong.png": "HK",
    "Hungary.png": "HU",
    "Iceland.png": "IS",
    "India.png": "IN",
    "Indonesia.png": "ID",
    "Iran.png": "IR",
    "Iraq.png": "IQ",
    "Ireland.png": "IE",
    "Isle_Of_Man.png": "IM",
    "Israel.png": "IL",
    "Italy.png": "IT",
    "Ivory_Coast.png": "CI",
    "Jamaica.png": "JM",
    "Japan.png": "JP",
    "Jersey.png": "JE",
    "Jordan.png": "JO",
    "Kazakhstan.png": "KZ",
    "Kenya.png": "KE",
    "Kiribati.png": "KI",
    "Kosovo.png": "XK",
    "Kuwait.png": "KW",
    "Kyrgyzstan.png": "KG",
    "Laos.png": "LA",
    "Latvia.png": "LV",
    "Lebanon.png": "LB",
    "Lesotho.png": "LS",
    "Liberia.png": "LR",
    "Libya.png": "LY",
    "Liechtenstein.png": "LI",
    "Lithuania.png": "LT",
    "Luxembourg.png": "LU",
    "Macao.png": "MO",
    "Madagascar.png": "MG",
    "Malasya.png": "MY",
    "Malawi.png": "MW",
    "Maldives.png": "MV",
    "Mali.png": "ML",
    "Malta.png": "MT",
    "Marshall_Island.png": "MH",
    "Martinique.png": "MQ",
    "Mauritania.png": "MR",
    "Mauritius.png": "MU",
    "Mexico.png": "MX",
    "Micronesia.png": "FM",
    "Moldova.png": "MD",
    "Monaco.png": "MC",
    "Mongolia.png": "MN",
    "Montenegro.png": "ME",
    "Montserrat.png": "MS",
    "Morocco.png": "MA",
    "Mozambique.png": "MZ",
    "Myanmar.png": "MM",
    "Namibia.png": "NA",
    "Nauru.png": "NR",
    "Nepal.png": "NP",
    "Netherlands.png": "NL",
    "New_Zealand.png": "NZ",
    "Nicaragua.png": "NI",
    "Niger.png": "NE",
    "Nigeria.png": "NG",
    "Niue.png": "NU",
    "Norfolk_Island.png": "NF",
    "North_Korea.png": "KP",
    "Northern_Marianas_Islands.png": "MP",
    "Norway.png": "NO",
    "Oman.png": "OM",
    "Pakistan.png": "PK",
    "Palau.png": "PW",
    "Palestine.png": "PS",
    "Panama.png": "PA",
    "Papua_New_Guinea.png": "PG",
    "Paraguay.png": "PY",
    "Peru.png": "PE",
    "Philippines.png": "PH",
    "Pitcairn_Islands.png": "PN",
    "Portugal.png": "PT",
    "Puerto_Rico.png": "PR",
    "Qatar.png": "QA",
    "Republic_Of_Macedonia.png": "MK",
    "Republic_Of_Poland.png": "PL",
    "Republic_Of_The_Congo.png": "CG",
    "Romania.png": "RO",
    "Russia.png": "RU",
    "Rwanda.png": "RW",
    "Sahrawi_Arab_Democratic_Republic.png": "EH",
    "Saint_Kitts_And_Nevis.png": "KN",
    "Samoa.png": "WS",
    "San_Marino.png": "SM",
    "Sao_Tome_And_Prince.png": "ST",
    "Saudi_Arabia.png": "SA",
    "Senegal.png": "SN",
    "Serbia.png": "RS",
    "Seychelles.png": "SC",
    "Sierra_Leone.png": "SL",
    "Singapore.png": "SG",
    "Sint_Maarten.png": "SX",
    "Slovakia.png": "SK",
    "Slovenia.png": "SI",
    "Solomon_Islands.png": "SB",
    "Somalia.png": "SO",
    "South_Africa.png": "ZA",
    "South_Korea.png": "KR",
    "South_Sudan.png": "SS",
    "Spain.png": "ES",
    "Sri_Lanka.png": "LK",
    "St_Barts.png": "BL",
    "St_Lucia.png": "LC",
    "St_Vincent_And_The_Grenadines.png": "VC",
    "Sudan.png": "SD",
    "Suriname.png": "SR",
    "Swaziland.png": "SZ",
    "Sweden.png": "SE",
    "Switzerland.png": "CH",
    "Syria.png": "SY",
    "Taiwan.png": "TW",
    "Tajikistan.png": "TJ",
    "Tanzania.png": "TZ",
    "Thailand.png": "TH",
    "Togo.png": "TG",
    "Tokelau.png": "TK",
    "Tonga.png": "TO",
    "Trinidad_And_Tobago.png": "TT",
    "Tunisia.png": "TN",
    "Turkey.png": "TR",
    "Turkmenistan.png": "TM",
    "Turks_And_Caicos.png": "TC",
    "Tuvalu.png": "TV",
    "Uganda.png": "UG",
    "Ukraine.png": "UA",
    "United_Arab_Emirates.png": "AE",
    "United_Kingdom.png": "GB",
    "United_Nations.png": "UN",
    "United_States.png": "US",
    "Uruguay.png": "UY",
    "Uzbekistn.png": "UZ",
    "Vanuatu.png": "VU",
    "Vatican_City.png": "VA",
    "Venezuela.png": "VE",
    "Vietnam.png": "VN",
    "Virgin_Islands.png": "VI",
    "Yemen.png": "YE",
    "Zambia.png": "ZM",
    "Zimbabwe.png": "ZW",
}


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
    assert len(set(FLAG_NAME_TO_ISO2.values())) == len(FLAG_NAME_TO_ISO2), "Duplicate ISO2 code!"
    repo = flag_cfg["repo"]
    branch = flag_cfg["branch"]
    remote_path = flag_cfg["path"]
    out_dir = ROOT_DIR / flag_cfg["output_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)

    def download_one(item: tuple[str, str]) -> tuple[str, bytes]:
        src_name, iso2 = item
        raw_url = (
            f"https://raw.githubusercontent.com/{repo}/{branch}/{remote_path}/"
            f"{urllib.parse.quote(src_name)}"
        )
        return f"{iso2}.png", fetch_png(raw_url)

    updated = 0
    expected_files: set[str] = set()
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        futures = [pool.submit(download_one, pair) for pair in FLAG_NAME_TO_ISO2.items()]
        for fut in concurrent.futures.as_completed(futures):
            out_name, data = fut.result()
            expected_files.add(out_name)
            out = out_dir / out_name
            if not out.exists() or out.read_bytes() != data:
                out.write_bytes(data)
                updated += 1

    # Remove stale files not in mapping
    for existing in out_dir.glob("*.png"):
        if existing.name not in expected_files:
            existing.unlink()

    return len(expected_files), updated


def main() -> int:
    spec = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    print("Syncing service icons...", file=sys.stderr)
    svc_total, svc_updated = sync_service_icons(spec["icons"])
    print(f"Service icons: {svc_total} total, {svc_updated} updated")

    if "flag_directory" in spec:
        print("Syncing ISO-2 country/region flags...", file=sys.stderr)
        flag_total, flag_updated = sync_flag_directory(spec["flag_directory"])
        print(f"Country flags: {flag_total} total, {flag_updated} updated")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
