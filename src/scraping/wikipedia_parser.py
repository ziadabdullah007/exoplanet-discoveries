from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from bs4 import BeautifulSoup, Tag

from src.text.name_normalizer import extract_planet_text_features

SHARED_COLUMNS = [
    "planet_name",
    "normalized_planet_name",
    "host_star",
    "discovery_year",
    "discovery_method",
    "mass_jupiter",
    "radius_jupiter",
    "orbital_period_days",
    "distance_ly",
    "source",
    "source_record_id",
    "source_file_or_url",
    "retrieved_at_utc",
    "raw_footnotes",
    "planet_designation_letter",
    "has_catalog_prefix",
    "has_bracket_note",
    "name_token_count",
]


def clean_cell_text(cell: Tag) -> tuple[str, list[str]]:
    footnotes: list[str] = []
    for sup in cell.find_all("sup"):
        fn_text = sup.get_text(" ", strip=True)
        if fn_text:
            footnotes.append(fn_text)
        sup.decompose()

    text = cell.get_text(" ", strip=True)
    text = re.sub(r"\[[^\]]*\]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text, footnotes


def parse_float(value: str) -> float | None:
    if not value:
        return None
    cleaned = value.replace(",", "").strip()
    match = re.search(r"-?\d+(?:\.\d+)?", cleaned)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def parse_year(value: str) -> int | None:
    if not value:
        return None
    match = re.search(r"\b(19\d\d|20\d\d)\b", value)
    if not match:
        return None
    return int(match.group(1))


def infer_host_star(planet_name: str) -> str | None:
    if not planet_name:
        return None
    match = re.match(r"^(.+?)\s+[b-z]$", planet_name.strip())
    return match.group(1).strip() if match else None


def parse_html_file(html_path: Path, retrieved_at_utc: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html_path.read_text(encoding="utf-8"), "html.parser")
    tables = soup.find_all("table", class_=lambda c: c and "wikitable" in c)
    records: list[dict[str, Any]] = []

    for t_idx, table in enumerate(tables):
        headers: list[str] = []
        header_row = table.find("tr")
        if header_row:
            ths = header_row.find_all(["th", "td"])
            headers = [clean_cell_text(th)[0].lower() for th in ths]

        if not headers:
            continue

        def find_col(*candidates: str) -> int | None:
            for idx, h in enumerate(headers):
                if any(cand in h for cand in candidates):
                    return idx
            return None

        name_idx = find_col("planet", "name", "exoplanet")
        if name_idx is None:
            name_idx = 0

        mass_idx = find_col("mass")
        radius_idx = find_col("radius")
        period_idx = find_col("period", "orbital period")
        dist_idx = find_col("distance")
        year_idx = find_col("year", "discovery year")
        method_idx = find_col("method", "detection", "discovery method")

        for r_idx, row in enumerate(table.find_all("tr")[1:], start=1):
            cells = row.find_all(["td", "th"])
            if len(cells) <= name_idx:
                continue

            row_footnotes: list[str] = []
            planet_name, fns = clean_cell_text(cells[name_idx])
            row_footnotes.extend(fns)

            if not planet_name or planet_name.lower() in {"planet", "name"}:
                continue

            def get_cell(idx: int | None) -> str:
                if idx is None or idx >= len(cells):
                    return ""
                txt, cell_fns = clean_cell_text(cells[idx])
                row_footnotes.extend(cell_fns)
                return txt

            mass_val = parse_float(get_cell(mass_idx))
            radius_val = parse_float(get_cell(radius_idx))
            period_val = parse_float(get_cell(period_idx))
            dist_val = parse_float(get_cell(dist_idx))
            year_val = parse_year(get_cell(year_idx))
            method_val = get_cell(method_idx) or None

            text_feats = extract_planet_text_features(planet_name)

            records.append(
                {
                    "planet_name": planet_name,
                    "normalized_planet_name": text_feats["normalized_planet_name"],
                    "host_star": infer_host_star(planet_name),
                    "discovery_year": year_val,
                    "discovery_method": method_val,
                    "mass_jupiter": mass_val,
                    "radius_jupiter": radius_val,
                    "orbital_period_days": period_val,
                    "distance_ly": dist_val,
                    "source": "wikipedia",
                    "source_record_id": f"wiki:{html_path.stem}:t{t_idx}:r{r_idx}",
                    "source_file_or_url": str(html_path.as_posix()),
                    "retrieved_at_utc": retrieved_at_utc,
                    "raw_footnotes": "; ".join(dict.fromkeys(row_footnotes)) or None,
                    "planet_designation_letter": text_feats["planet_designation_letter"],
                    "has_catalog_prefix": text_feats["has_catalog_prefix"],
                    "has_bracket_note": text_feats["has_bracket_note"],
                    "name_token_count": text_feats["name_token_count"],
                }
            )

    return records


def parse_wikipedia_snapshots(
    raw_wiki_dir: Path = Path("data/raw/wikipedia"),
    output_csv: Path = Path("data/interim/wikipedia_planets.csv"),
) -> pd.DataFrame:
    html_files = sorted(raw_wiki_dir.rglob("*.html"))
    now_utc = datetime.now(timezone.utc).isoformat()
    all_rows: list[dict[str, Any]] = []

    for html_file in html_files:
        all_rows.extend(parse_html_file(html_file, retrieved_at_utc=now_utc))

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(all_rows, columns=SHARED_COLUMNS)
    df.to_csv(output_csv, index=False, encoding="utf-8")
    return df


if __name__ == "__main__":
    df_out = parse_wikipedia_snapshots()
    print(f"Parsed {len(df_out)} Wikipedia planet rows into data/interim/wikipedia_planets.csv")
