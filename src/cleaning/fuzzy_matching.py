from __future__ import annotations

from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import pandas as pd


def similarity_score(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def generate_fuzzy_candidates(
    reference_df: pd.DataFrame,
    target_df: pd.DataFrame,
    ref_source: str,
    target_source: str,
    min_score: float = 0.86,
    max_score: float = 0.9999,
) -> list[dict[str, Any]]:
    ref_keys = set(reference_df["normalized_planet_name"].dropna().unique())
    target_keys = sorted(set(target_df["normalized_planet_name"].dropna().unique()))

    unmatched_targets = [k for k in target_keys if k not in ref_keys]
    ref_list = sorted(ref_keys)

    candidates: list[dict[str, Any]] = []
    for t_key in unmatched_targets:
        prefix = t_key[:2]
        pool = [r for r in ref_list if r.startswith(prefix) and abs(len(r) - len(t_key)) <= 3]

        best_match: str | None = None
        best_score = 0.0
        for r_key in pool:
            score = similarity_score(t_key, r_key)
            if score > best_score:
                best_score = score
                best_match = r_key

        if best_match is not None and min_score <= best_score <= max_score:
            candidates.append(
                {
                    "target_source": target_source,
                    "target_normalized_name": t_key,
                    "reference_source": ref_source,
                    "candidate_normalized_name": best_match,
                    "similarity_score": round(best_score, 4),
                    "review_status": "PENDING_MANUAL_REVIEW",
                    "reviewer_notes": "Suggested only; do not auto-merge without manual verification.",
                }
            )

    return candidates


def run_fuzzy_review_pipeline(
    interim_dir: Path = Path("data/interim"),
    output_csv: Path = Path("reports/fuzzy_match_candidates.csv"),
) -> pd.DataFrame:
    nasa_path = interim_dir / "nasa_planets_clean.csv"
    xml_path = interim_dir / "xml_planets_clean.csv"
    wiki_path = interim_dir / "wikipedia_planets_clean.csv"

    all_candidates: list[dict[str, Any]] = []

    if nasa_path.exists():
        nasa_df = pd.read_csv(nasa_path, low_memory=False)
        if xml_path.exists():
            xml_df = pd.read_csv(xml_path, low_memory=False)
            all_candidates.extend(generate_fuzzy_candidates(nasa_df, xml_df, "nasa", "xml"))
        if wiki_path.exists():
            wiki_df = pd.read_csv(wiki_path, low_memory=False)
            all_candidates.extend(generate_fuzzy_candidates(nasa_df, wiki_df, "nasa", "wikipedia"))

    columns = [
        "target_source",
        "target_normalized_name",
        "reference_source",
        "candidate_normalized_name",
        "similarity_score",
        "review_status",
        "reviewer_notes",
    ]
    out_df = pd.DataFrame(all_candidates, columns=columns)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(output_csv, index=False, encoding="utf-8")
    return out_df


if __name__ == "__main__":
    df_cand = run_fuzzy_review_pipeline()
    print(f"Generated {len(df_cand)} fuzzy match candidates for manual review.")
