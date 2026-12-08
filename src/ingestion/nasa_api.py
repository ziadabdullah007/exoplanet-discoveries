"""
Team 1 - NASA Exoplanet Archive ingestion.

The NASA Planetary Systems (ps) table contains published parameter solutions
for confirmed exoplanets. More than one row may exist for a planet because
different publications report different solutions. Team 1 downloads all rows
and preserves default_flag; Team 2 can select the default solution later.

Large result sets are downloaded with NASA TAP asynchronous jobs (UWS), rather
than relying on a fragile client-side keyset cursor or the 5,000-row sync cap.

Run from the project root:
    python src/ingestion/nasa_api.py
"""

import csv
import hashlib
import io
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TAP_ROOT = "https://exoplanetarchive.ipac.caltech.edu/TAP"
TAP_SYNC = f"{TAP_ROOT}/sync"
TAP_ASYNC = f"{TAP_ROOT}/async"

RAW_ROOT = PROJECT_ROOT / "data" / "raw" / "nasa" / "snapshots"
INTERIM_FILE = PROJECT_ROOT / "data" / "interim" / "nasa_planets_raw.csv"
MANIFEST_FILE = PROJECT_ROOT / "data" / "raw" / "MANIFEST.csv"
ERROR_LOG = PROJECT_ROOT / "logs" / "nasa_api_errors.csv"
RETRIEVAL_LOG = PROJECT_ROOT / "logs" / "nasa_api_retrieval.csv"

TABLE = "ps"
MAXREC = 1_000_000
TIMEOUT_SECONDS = 120
MAX_RETRIES = 5
POLL_INTERVAL_SECONDS = 3
MAX_JOB_WAIT_SECONDS = 1800
USER_AGENT = "Exoplanet-Discoveries-Team1/1.1 (academic data-wrangling project)"

COLUMNS = [
    "pl_name",
    "hostname",
    "disc_year",
    "discoverymethod",
    "pl_bmassj",
    "pl_radj",
    "pl_orbper",
    "sy_dist",
    "default_flag",
    "pl_refname",
    "pl_rade",
    "pl_insol",
    "pl_eqt",
]

MANIFEST_FIELDS = [
    "source", "source_url", "retrieved_at_utc",
    "file_name", "sha256", "row_count", "notes",
]


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_bytes(content):
    return hashlib.sha256(content).hexdigest()


def http_request(url, data=None, method=None, timeout=TIMEOUT_SECONDS):
    request = Request(
        url,
        data=data,
        method=method,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
        },
    )
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.geturl(), response.read()
        except HTTPError as error:
            retryable = error.code in (408, 429, 500, 502, 503, 504)
            if not retryable or attempt == MAX_RETRIES:
                raise
            wait = min(2 ** attempt, 60)
            print(f"[RETRY] HTTP {error.code}; waiting {wait}s "
                  f"(attempt {attempt}/{MAX_RETRIES})")
            time.sleep(wait)
        except (URLError, TimeoutError, OSError) as error:
            if attempt == MAX_RETRIES:
                raise
            wait = min(2 ** attempt, 60)
            print(f"[RETRY] {error}; waiting {wait}s "
                  f"(attempt {attempt}/{MAX_RETRIES})")
            time.sleep(wait)
    raise RuntimeError("NASA request exhausted retries.")


def parse_csv_bytes(content):
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    headers = reader.fieldnames or []
    if not headers:
        raise ValueError("NASA returned CSV without a header.")
    missing = [column for column in COLUMNS if column not in headers]
    if missing:
        raise ValueError("NASA response is missing columns: " + ", ".join(missing))
    return headers, list(reader)


def run_sync_count(query, alias):
    params = urlencode({"query": query, "format": "csv"})
    url = f"{TAP_SYNC}?{params}"
    _, content = http_request(url)
    text = content.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    if len(rows) != 1 or alias not in rows[0]:
        raise RuntimeError(f"NASA count query did not return {alias}.")
    return int(float(rows[0][alias])), url


def get_expected_counts():
    # ps contains the published solutions for confirmed planets.
    # default_flag=1 is the archive's designated default solution; retain the
    # flag in every downloaded row instead of filtering it out in Team 1.
    total, total_url = run_sync_count(
        "SELECT COUNT(*) AS total_records FROM ps",
        "total_records",
    )
    defaults, defaults_url = run_sync_count(
        "SELECT COUNT(*) AS default_records FROM ps WHERE default_flag = 1",
        "default_records",
    )
    return total, defaults, [total_url, defaults_url]


def build_query():
    selected = ", ".join(COLUMNS)
    return f"SELECT {selected} FROM {TABLE} ORDER BY pl_name, pl_refname"


def start_async_job(query):
    form = urlencode({
        "REQUEST": "doQuery",
        "LANG": "ADQL",
        "FORMAT": "csv",
        "MAXREC": str(MAXREC),
        "QUERY": query,
    }).encode("utf-8")

    final_url, body = http_request(
        TAP_ASYNC,
        data=form,
        method="POST",
    )

    # NASA UWS job identifiers are opaque strings (for example tap_233tx9xo),
    # not necessarily numeric. Prefer the final redirected URL, then fall back
    # to the jobId element in the returned UWS XML.
    from urllib.parse import urlsplit

    final_path = urlsplit(final_url).path.rstrip("/")
    match = re.search(r"(/TAP/async/[^/]+)$", final_path)
    if match:
        job_url = f"https://exoplanetarchive.ipac.caltech.edu{match.group(1)}"
    else:
        body_text = body.decode("utf-8", errors="replace")
        job_id_match = re.search(r"<(?:\\w+:)?jobId>([^<]+)</(?:\\w+:)?jobId>", body_text)
        if job_id_match:
            job_url = f"{TAP_ASYNC}/{job_id_match.group(1).strip()}"
        else:
            url_match = re.search(r"(https?://[^\\s\\\"']+/TAP/async/[^\\s\\\"']+)", body_text)
            if not url_match:
                raise RuntimeError(
                    "NASA TAP did not return a recognizable asynchronous job URL. "
                    f"Final URL: {final_url}; response: {body_text[:1000]}"
                )
            job_url = url_match.group(1).rstrip("/")

    # UWS creates the job first; a separate phase request starts execution.
    run_form = urlencode({"PHASE": "RUN"}).encode("utf-8")
    http_request(f"{job_url}/phase", data=run_form, method="POST")
    return job_url


def wait_for_job(job_url):
    phase_url = f"{job_url}/phase"
    started = time.monotonic()
    last_phase = None

    while time.monotonic() - started < MAX_JOB_WAIT_SECONDS:
        _, payload = http_request(phase_url)
        phase = payload.decode("utf-8", errors="replace").strip().upper()
        if phase != last_phase:
            print(f"[INFO] NASA TAP job status: {phase}")
            last_phase = phase

        if phase == "COMPLETED":
            return
        if phase in {"ERROR", "ABORTED", "UNKNOWN"}:
            try:
                _, error_payload = http_request(f"{job_url}/error")
                details = error_payload.decode("utf-8", errors="replace")
            except Exception:
                details = "No additional error details returned."
            raise RuntimeError(f"NASA TAP asynchronous job {phase}: {details[:2000]}")

        time.sleep(POLL_INTERVAL_SECONDS)

    raise TimeoutError(
        f"NASA TAP job did not complete within {MAX_JOB_WAIT_SECONDS} seconds."
    )


def download_async_result(query):
    job_url = start_async_job(query)
    print(f"[INFO] NASA TAP async job created: {job_url}")
    wait_for_job(job_url)
    result_url = f"{job_url}/results/result"
    _, content = http_request(result_url)
    headers, rows = parse_csv_bytes(content)
    return result_url, content, headers, rows, job_url


def save_raw_page(snapshot_dir, content):
    page_path = snapshot_dir / "page_0001.csv"
    page_path.parent.mkdir(parents=True, exist_ok=True)
    if page_path.exists():
        raise FileExistsError(f"Refusing to overwrite raw snapshot: {page_path}")
    page_path.write_bytes(content)
    return page_path


def update_manifest(new_rows):
    MANIFEST_FILE.parent.mkdir(parents=True, exist_ok=True)
    existing = []
    if MANIFEST_FILE.exists():
        with MANIFEST_FILE.open("r", encoding="utf-8-sig", newline="") as file:
            existing = list(csv.DictReader(file))

    merged = {}
    for row in existing:
        key = (row.get("source", ""), row.get("file_name", ""))
        merged[key] = {field: row.get(field, "") for field in MANIFEST_FIELDS}
    for row in new_rows:
        merged[("nasa", row["file_name"])] = row

    with MANIFEST_FILE.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(merged.values())


def append_retrieval_log(rows):
    if not rows:
        return
    RETRIEVAL_LOG.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "run_retrieved_at_utc", "timestamp_utc", "page",
        "source_url", "file_name", "row_count", "sha256",
        "status", "notes",
    ]
    write_header = not RETRIEVAL_LOG.exists() or RETRIEVAL_LOG.stat().st_size == 0
    with RETRIEVAL_LOG.open("a", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        if write_header:
            writer.writeheader()
        writer.writerows(rows)


def append_errors(rows):
    ERROR_LOG.parent.mkdir(parents=True, exist_ok=True)
    # Keep the established error-log schema compatible with existing rows.
    fields = ["timestamp_utc", "page", "query", "error"]
    write_header = not ERROR_LOG.exists() or ERROR_LOG.stat().st_size == 0
    with ERROR_LOG.open("a", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        if write_header:
            writer.writeheader()
        for row in rows:
            writer.writerow({
                "timestamp_utc": row.get("timestamp_utc", ""),
                "page": "full-query",
                "query": row.get("query", ""),
                "error": row.get("error", ""),
            })


def write_combined_csv(headers, rows):
    INTERIM_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = INTERIM_FILE.with_suffix(".csv.tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(INTERIM_FILE)


def download_nasa_data():
    print("=" * 72)
    print("TEAM 1 - NASA EXOPLANET ARCHIVE INGESTION")
    print("=" * 72)
    retrieved_at = utc_now()
    snapshot_dir = RAW_ROOT / retrieved_at.replace(":", "").replace("-", "")
    snapshot_dir.mkdir(parents=True, exist_ok=False)

    errors = []
    query = build_query()

    try:
        print("[INFO] Checking NASA live row counts...")
        expected_total, expected_defaults, count_urls = get_expected_counts()
        print(f"[INFO] NASA ps solution rows: {expected_total}")
        print(f"[INFO] NASA default_flag=1 rows: {expected_defaults}")
        print("[INFO] Submitting full confirmed-planet solution query through TAP async...")
        result_url, content, headers, rows, job_url = download_async_result(query)

        if len(rows) != expected_total:
            raise RuntimeError(
                f"NASA returned {len(rows)} rows, but live COUNT(*) returned "
                f"{expected_total}. Interim CSV was not replaced."
            )

        local_default_count = sum(
            1 for row in rows if str(row.get("default_flag", "")).strip() in {"1", "1.0"}
        )
        if local_default_count != expected_defaults:
            raise RuntimeError(
                f"Downloaded default_flag=1 rows ({local_default_count}) do not "
                f"match NASA count ({expected_defaults}). Interim CSV was not replaced."
            )

        if not rows:
            raise RuntimeError("NASA returned zero records; refusing to publish an empty dataset.")

        raw_path = save_raw_page(snapshot_dir, content)
        relative_name = raw_path.relative_to(PROJECT_ROOT / "data" / "raw").as_posix()
        page_hash = sha256_bytes(content)
        manifest_row = {
            "source": "nasa",
            "source_url": TAP_ASYNC,
            "retrieved_at_utc": retrieved_at,
            "file_name": relative_name,
            "sha256": page_hash,
            "row_count": len(rows),
            "notes": (
                "Complete raw CSV result from NASA TAP asynchronous query on ps; "
                "all published solutions for confirmed planets retained; "
                "default_flag preserved for downstream default-solution selection. "
                f"ADQL: {query}. Result URL: {result_url}. Job: {job_url}"
            ),
        }
        retrieval_row = {
            "run_retrieved_at_utc": retrieved_at,
            "timestamp_utc": utc_now(),
            "page": 1,
            "source_url": TAP_ASYNC,
            "file_name": relative_name,
            "row_count": len(rows),
            "sha256": page_hash,
            "status": "success",
            "notes": (
                f"Async job {job_url}; result URL={result_url}; ADQL={query}; "
                f"expected ps rows={expected_total}; default_flag=1 rows={expected_defaults}; "
                f"count queries={'; '.join(count_urls)}"
            ),
        }

        # Only publish the interim CSV after live counts and flag counts match.
        write_combined_csv(headers, rows)
        update_manifest([manifest_row])
        append_retrieval_log([retrieval_row])

        print("\n" + "=" * 72)
        print("NASA INGESTION SUMMARY")
        print("=" * 72)
        print(f"NASA ps solution rows : {len(rows)}")
        print(f"NASA default rows     : {local_default_count}")
        print(f"Failed stages         : 0")
        print(f"Raw snapshot          : {raw_path}")
        print(f"Interim CSV           : {INTERIM_FILE}")
        print(f"Manifest              : {MANIFEST_FILE}")
        print("[SUCCESS] NASA INGESTION COMPLETED AND LIVE COUNTS MATCH.")
        return 0

    except Exception as error:
        errors.append({
            "timestamp_utc": utc_now(),
            "stage": "NASA TAP ingestion",
            "query": query,
            "error": str(error),
        })
        append_errors(errors)
        print(f"[ERROR] NASA ingestion failed: {error}")
        print("[WARNING] Existing interim CSV was left unchanged.")
        return 1


if __name__ == "__main__":
    raise SystemExit(download_nasa_data())
