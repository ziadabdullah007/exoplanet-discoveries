from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

NUMERIC_CANDIDATES = [
    "discovery_year",
    "mass_jupiter",
    "radius_jupiter",
    "orbital_period_days",
    "distance_ly",
    "pl_rade",
    "pl_insol",
    "pl_eqt",
]


def resolve_nasa_interim_path(interim_dir: Path) -> Path:
    shared = interim_dir / "nasa_planets_shared.csv"
    raw = interim_dir / "nasa_planets_raw.csv"
    return shared if shared.exists() else raw


def profile_dataframe(df: pd.DataFrame, source_name: str) -> str:
    total_rows = len(df)
    total_cols = len(df.columns)

    key_col = "normalized_planet_name" if "normalized_planet_name" in df.columns else (
        "planet_name" if "planet_name" in df.columns else df.columns[0]
    )
    exact_row_dups = int(df.duplicated().sum())
    key_dups = int(df[key_col].dropna().duplicated().sum()) if key_col in df.columns else 0

    lines: list[str] = [
        f"## Source: `{source_name}`",
        f"- **Total rows:** {total_rows}",
        f"- **Total columns:** {total_cols}",
        f"- **Exact duplicate rows:** {exact_row_dups}",
        f"- **Duplicate keys (`{key_col}`):** {key_dups}",
        "",
        "### Column Missingness & Data Types",
        "| Column | Dtype | Non-Null | Missing | Missing % |",
        "|---|---|---:|---:|---:|",
    ]

    for col in df.columns:
        missing = int(df[col].isna().sum())
        non_null = total_rows - missing
        pct = (missing / total_rows * 100.0) if total_rows > 0 else 0.0
        lines.append(f"| `{col}` | `{df[col].dtype}` | {non_null} | {missing} | {pct:.2f}% |")

    present_num_cols = [c for c in NUMERIC_CANDIDATES if c in df.columns]
    if present_num_cols:
        lines.extend(
            [
                "",
                "### Numeric Ranges (Actual Values)",
                "| Column | Min | Median | Max | Non-Positive Count (<=0) |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for col in present_num_cols:
            series = pd.to_numeric(df[col], errors="coerce").dropna()
            if series.empty:
                lines.append(f"| `{col}` | N/A | N/A | N/A | 0 |")
            else:
                non_pos = int((series <= 0).sum())
                lines.append(
                    f"| `{col}` | {series.min():.4g} | {series.median():.4g} | {series.max():.4g} | {non_pos} |"
                )

    lines.append("")
    return "\n".join(lines)


def generate_data_quality_report(
    interim_dir: Path = Path("data/interim"),
    report_path: Path = Path("reports/data_quality_report.md"),
) -> Path:
    sources: dict[str, Path] = {
        "xml": interim_dir / "xml_planets.csv",
        "nasa": resolve_nasa_interim_path(interim_dir),
        "wikipedia": interim_dir / "wikipedia_planets.csv",
    }

    now_utc = datetime.now(timezone.utc).isoformat()
    sections: list[str] = [
        "# Data Quality Report (Team 2 — Profiling)",
        f"- **Generated at (UTC):** {now_utc}",
        "- **Rule:** All metrics below are computed directly from actual interim datasets (no manual estimates).",
        "",
    ]

    for name, path in sources.items():
        if not path.exists():
            sections.append(f"## Source: `{name}`\n- **Status:** File not found at `{path.as_posix()}`\n")
            continue
        df = pd.read_csv(path, low_memory=False)
        sections.append(profile_dataframe(df, name))

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(sections), encoding="utf-8")
    return report_path


if __name__ == "__main__":
    out = generate_data_quality_report()
    print(f"Data quality report written to {out}")
