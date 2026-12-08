from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.text.name_normalizer import extract_planet_text_features

MISSING_VALUE_POLICY_SUMMARY = {
    "planet_name / normalized_planet_name": "Mandatory identifier; drop & log to rejected if missing.",
    "scientific_measurements": "Keep missing as NaN; never impute or fabricate values.",
    "non_positive_measurements": "Replace <= 0 mass/radius/period/distance with NaN and log rule.",
    "discovery_method / host_star": "Fill missing categorical text with 'Unknown'.",
}

POSITIVE_ONLY_COLUMNS = [
    "mass_jupiter",
    "radius_jupiter",
    "orbital_period_days",
    "distance_ly",
    "pl_rade",
    "pl_insol",
    "pl_eqt",
]


def ensure_normalized_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "planet_name" not in df.columns:
        for alt in ("pl_name", "name", "planet"):
            if alt in df.columns:
                df["planet_name"] = df[alt]
                break

    if "planet_name" in df.columns:
        feats = df["planet_name"].apply(extract_planet_text_features).apply(pd.Series)
        for col in feats.columns:
            if col not in df.columns or col == "normalized_planet_name":
                df[col] = feats[col]
    return df


def clean_single_source(
    df: pd.DataFrame,
    source_name: str,
    rejected_dir: Path,
    changelog_rows: list[dict[str, Any]],
) -> pd.DataFrame:
    df = ensure_normalized_columns(df)
    input_count = len(df)
    rejected_frames: list[pd.DataFrame] = []

    def record_step(step: str, before: int, after: int, rejected: int, rule: str) -> None:
        changelog_rows.append(
            {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "source": source_name,
                "step": step,
                "rows_before": before,
                "rows_after": after,
                "rows_rejected": rejected,
                "rule_description": rule,
            }
        )

    if source_name == "nasa":
        flag_col = next((c for c in ("default_flag", "nasa_default_flag") if c in df.columns), None)
        if flag_col is not None:
            before = len(df)
            flag_numeric = pd.to_numeric(df[flag_col], errors="coerce").fillna(0)
            non_default_mask = flag_numeric != 1
            if non_default_mask.any():
                rej = df[non_default_mask].copy()
                rej["reject_reason"] = f"{flag_col} != 1 (non-default NASA parameter row)"
                rejected_frames.append(rej)
                df = df[~non_default_mask].copy()
            record_step(
                "nasa_default_row_selection",
                before,
                len(df),
                int(non_default_mask.sum()),
                f"Retain only rows where {flag_col} == 1",
            )

    before = len(df)
    invalid_name_mask = (
        df["planet_name"].isna()
        | (df["planet_name"].astype(str).str.strip() == "")
        | df["normalized_planet_name"].isna()
    )
    if invalid_name_mask.any():
        rej = df[invalid_name_mask].copy()
        rej["reject_reason"] = "Missing or empty planet_name / normalized_planet_name"
        rejected_frames.append(rej)
        df = df[~invalid_name_mask].copy()
    record_step(
        "drop_missing_planet_name",
        before,
        len(df),
        int(invalid_name_mask.sum()),
        "Reject rows without valid planet_name or normalized_planet_name",
    )

    before = len(df)
    df["_non_null_score"] = df.notna().sum(axis=1)
    df = df.sort_values(by="_non_null_score", ascending=False)
    dup_mask = df.duplicated(subset=["normalized_planet_name"], keep="first")
    if dup_mask.any():
        rej = df[dup_mask].drop(columns=["_non_null_score"]).copy()
        rej["reject_reason"] = "Duplicate normalized_planet_name within source (kept highest completeness row)"
        rejected_frames.append(rej)
        df = df[~dup_mask].copy()
    df = df.drop(columns=["_non_null_score"])
    record_step(
        "deduplicate_by_normalized_name",
        before,
        len(df),
        int(dup_mask.sum()),
        "Deduplicate on normalized_planet_name keeping row with most non-null fields",
    )

    for col in POSITIVE_ONLY_COLUMNS:
        if col in df.columns:
            num_series = pd.to_numeric(df[col], errors="coerce")
            invalid_val_mask = num_series.notna() & (num_series <= 0)
            bad_count = int(invalid_val_mask.sum())
            df[col] = num_series.mask(invalid_val_mask, pd.NA)
            if bad_count > 0:
                record_step(
                    f"nullify_non_positive_{col}",
                    len(df),
                    len(df),
                    0,
                    f"Replaced {bad_count} non-positive (<=0) values in {col} with NaN (no imputation)",
                )

    for cat_col in ("discovery_method", "host_star"):
        if cat_col in df.columns:
            df[cat_col] = df[cat_col].fillna("Unknown").replace("", "Unknown")

    rejected_df = (
        pd.concat(rejected_frames, ignore_index=True)
        if rejected_frames
        else pd.DataFrame(columns=list(df.columns) + ["reject_reason"])
    )
    rejected_dir.mkdir(parents=True, exist_ok=True)
    rejected_path = rejected_dir / f"{source_name}_rejected.csv"
    rejected_df.to_csv(rejected_path, index=False, encoding="utf-8")

    retained_count = len(df)
    rejected_count = len(rejected_df)
    assert input_count == retained_count + rejected_count, (
        f"Row count mismatch for {source_name}: "
        f"{input_count} != {retained_count} + {rejected_count}"
    )

    return df


def run_cleaning_pipeline(
    interim_dir: Path = Path("data/interim"),
    rejected_dir: Path = Path("data/rejected"),
    changelog_path: Path = Path("reports/cleaning_changelog.csv"),
) -> dict[str, pd.DataFrame]:
    nasa_path = (
        interim_dir / "nasa_planets_shared.csv"
        if (interim_dir / "nasa_planets_shared.csv").exists()
        else interim_dir / "nasa_planets_raw.csv"
    )
    sources = {
        "xml": interim_dir / "xml_planets.csv",
        "nasa": nasa_path,
        "wikipedia": interim_dir / "wikipedia_planets.csv",
    }

    changelog_rows: list[dict[str, Any]] = []
    cleaned_outputs: dict[str, pd.DataFrame] = {}

    for source_name, path in sources.items():
        if not path.exists():
            continue
        raw_df = pd.read_csv(path, low_memory=False)
        cleaned_df = clean_single_source(
            df=raw_df,
            source_name=source_name,
            rejected_dir=rejected_dir,
            changelog_rows=changelog_rows,
        )
        out_path = interim_dir / f"{source_name}_planets_clean.csv"
        cleaned_df.to_csv(out_path, index=False, encoding="utf-8")
        cleaned_outputs[source_name] = cleaned_df

    changelog_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "timestamp_utc",
        "source",
        "step",
        "rows_before",
        "rows_after",
        "rows_rejected",
        "rule_description",
    ]
    with changelog_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(changelog_rows)

    return cleaned_outputs


if __name__ == "__main__":
    results = run_cleaning_pipeline()
    for src, frame in results.items():
        print(f"Cleaned {src}: {len(frame)} retained rows.")
