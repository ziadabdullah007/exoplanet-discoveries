"""
Live NASA TAP verification for Team 1.

Checks the exact NASA ps query scope used by nasa_api.py:
- all published parameter-solution rows in ps (confirmed exoplanet systems);
- default_flag=1 rows, while preserving all solutions in Team 1's raw data;
- local interim row counts against the newest NASA snapshot run;
- SHA256 hashes recorded in MANIFEST.csv.

Run:
    python src/ingestion/verify_nasa_completeness.py
"""
import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TAP_URL = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
LOCAL_CSV = PROJECT_ROOT / "data" / "interim" / "nasa_planets_raw.csv"
MANIFEST = PROJECT_ROOT / "data" / "raw" / "MANIFEST.csv"
REPORT = PROJECT_ROOT / "logs" / "nasa_completeness_check.json"
TIMEOUT = 120
USER_AGENT = "Exoplanet-Discoveries-Team1/1.1 (NASA live completeness verification)"


def tap_csv(query):
    url = TAP_URL + "?" + urlencode({"query": query, "format": "csv"})
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/csv"})
    with urlopen(request, timeout=TIMEOUT) as response:
        payload = response.read()
    if not payload.strip():
        raise RuntimeError("NASA TAP returned an empty response.")
    reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig")))
    if not reader.fieldnames:
        raise RuntimeError("NASA TAP response has no CSV header.")
    return url, list(reader)


def read_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def latest_nasa_manifest_rows():
    if not MANIFEST.exists():
        raise FileNotFoundError(f"Manifest not found: {MANIFEST}")
    with MANIFEST.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row.get("source") == "nasa"]
    if not rows:
        raise RuntimeError("No NASA entries found in MANIFEST.csv.")
    latest = max(row.get("retrieved_at_utc", "") for row in rows)
    return latest, [row for row in rows if row.get("retrieved_at_utc", "") == latest]


def count_rows(path):
    _, rows = read_csv(path)
    return len(rows), rows


def main():
    checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    smoke_url, smoke_rows = tap_csv(
        "SELECT TOP 1 pl_name, hostname, disc_year, default_flag FROM ps"
    )
    if len(smoke_rows) != 1:
        raise RuntimeError("NASA live smoke test did not return exactly one row.")

    count_url, count_rows_live = tap_csv(
        "SELECT COUNT(*) AS total_records FROM ps"
    )
    default_url, default_rows_live = tap_csv(
        "SELECT COUNT(*) AS default_records FROM ps WHERE default_flag = 1"
    )
    live_total = int(float(count_rows_live[0]["total_records"]))
    live_defaults = int(float(default_rows_live[0]["default_records"]))

    local_fields, local_rows = read_csv(LOCAL_CSV)
    required = {"pl_name", "default_flag", "pl_refname"}
    missing = sorted(required - set(local_fields))
    if missing:
        raise RuntimeError("Local NASA CSV is missing required fields: " + ", ".join(missing))

    local_total = len(local_rows)
    local_defaults = sum(
        1 for row in local_rows
        if str(row.get("default_flag", "")).strip() in {"1", "1.0"}
    )

    latest_run, latest_manifest = latest_nasa_manifest_rows()
    raw_total = 0
    raw_pages = []
    hash_mismatches = []
    missing_raw_files = []

    for row in latest_manifest:
        relative = row.get("file_name", "")
        path = PROJECT_ROOT / "data" / "raw" / relative
        if not path.exists():
            missing_raw_files.append(relative)
            continue
        _, page_rows = read_csv(path)
        actual_count = len(page_rows)
        raw_total += actual_count
        actual_hash = sha256_file(path)
        expected_hash = row.get("sha256", "")
        hash_ok = actual_hash == expected_hash
        if not hash_ok:
            hash_mismatches.append(relative)
        raw_pages.append({
            "file": path.relative_to(PROJECT_ROOT).as_posix(),
            "rows": actual_count,
            "manifest_row_count": int(row.get("row_count") or 0),
            "sha256_matches_manifest": hash_ok,
        })

    result = {
        "checked_at_utc": checked_at,
        "table": "ps",
        "query_scope": (
            "All published parameter-solution rows in NASA Planetary Systems (ps), "
            "which contains solutions for confirmed exoplanets. Team 1 retains all "
            "solutions and default_flag; Team 2 selects default solutions downstream."
        ),
        "live_api": {
            "status": "success",
            "smoke_test_url": smoke_url,
            "smoke_test_rows": len(smoke_rows),
            "count_query_url": count_url,
            "all_ps_solution_rows": live_total,
            "default_flag_1_query_url": default_url,
            "default_solution_rows": live_defaults,
        },
        "local_data": {
            "interim_csv": LOCAL_CSV.relative_to(PROJECT_ROOT).as_posix(),
            "interim_rows": local_total,
            "interim_default_flag_1_rows": local_defaults,
            "latest_manifest_run_utc": latest_run,
            "latest_run_raw_rows": raw_total,
            "latest_run_raw_pages": raw_pages,
        },
        "integrity": {
            "missing_raw_files": missing_raw_files,
            "sha256_mismatches": hash_mismatches,
            "all_latest_raw_hashes_match": not missing_raw_files and not hash_mismatches,
        },
        "comparison": {
            "live_count_equals_local_interim": live_total == local_total,
            "live_count_equals_latest_raw_snapshot": live_total == raw_total,
            "local_default_count_equals_live_default_count": local_defaults == live_defaults,
            "local_interim_equals_latest_raw_snapshot": local_total == raw_total,
            "complete_for_nasa_ps_query": live_total == local_total == raw_total,
        },
        "important_note": (
            "The ps table contains multiple published solutions for some confirmed planets. "
            "The total row count is therefore a solution-row count, not a count of unique planets. "
            "default_flag=1 identifies NASA's default solution; it is retained for downstream "
            "selection and is not used to filter Team 1's raw ingestion."
        ),
    }

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"\nReport saved: {REPORT}")

    checks = result["comparison"]
    if not all(checks.values()) or not result["integrity"]["all_latest_raw_hashes_match"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
