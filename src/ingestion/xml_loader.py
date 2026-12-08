
import csv
import hashlib
import json
import time
import io
import xml.etree.ElementTree as ET

from pathlib import Path
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor, as_completed


# ============================================================
# 1. PROJECT CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INVENTORY_FILE = PROJECT_ROOT / "data" / "interim" / "xml_inventory.json"

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "xml" / "snapshots"

MANIFEST_FILE = PROJECT_ROOT / "data" / "raw" / "MANIFEST.csv"

ERROR_LOG = PROJECT_ROOT / "logs" / "xml_download_errors.csv"

REPOSITORY = "OpenExoplanetCatalogue/open_exoplanet_catalogue"
BRANCH = "master"

BASE_URL = (
    f"https://raw.githubusercontent.com/"
    f"{REPOSITORY}/{BRANCH}/"
)

MAX_WORKERS = 8
MAX_RETRIES = 5
TIMEOUT = 60

MANIFEST_FIELDS = [
    "source",
    "source_url",
    "retrieved_at_utc",
    "file_name",
    "sha256",
    "row_count",
    "notes"
]


# ============================================================
# 2. HELPER FUNCTIONS
# ============================================================

def get_sha256(content):

    return hashlib.sha256(content).hexdigest()


def count_planets(content):

    count = 0

    for event, element in ET.iterparse(
        io.BytesIO(content),
        events=("end",)
    ):

        if element.tag == "planet":
            count += 1

        element.clear()

    return count


def get_snapshot_directory(inventory):

    timestamp = inventory["retrieved_at_utc"]

    date_object = datetime.fromisoformat(
        timestamp.replace("Z", "+00:00")
    )

    snapshot_name = date_object.strftime(
        "%Y%m%dT%H%M%SZ"
    )

    return RAW_DIR / snapshot_name


# ============================================================
# 3. LOAD XML INVENTORY
# ============================================================

def load_inventory():

    if not INVENTORY_FILE.exists():

        raise FileNotFoundError(
            f"Inventory not found: {INVENTORY_FILE}"
        )

    with open(INVENTORY_FILE, "r", encoding="utf-8") as file:

        inventory = json.load(file)

    xml_files = inventory.get("files", [])

    if len(xml_files) != inventory.get("total_xml_files"):

        raise ValueError(
            "Inventory file count does not match its file list."
        )

    if inventory.get("total_xml_files", 0) == 0:

        raise ValueError("No XML files found in inventory.")

    return inventory


# ============================================================
# 4. DOWNLOAD AND VERIFY ONE XML FILE
# ============================================================

def download_one(relative_path, snapshot_dir, retrieved_at):

    source_url = BASE_URL + quote(
        relative_path,
        safe="/"
    )

    destination = snapshot_dir / Path(relative_path)

    destination.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Reuse an existing valid snapshot when resuming.

    if destination.exists():

        try:

            content = destination.read_bytes()

            planet_count = count_planets(content)

            return {
                "ok": True,
                "file_name": destination.relative_to(PROJECT_ROOT / "data" / "raw").as_posix(),
                "source_url": source_url,
                "retrieved_at_utc": retrieved_at,
                "sha256": get_sha256(content),
                "row_count": planet_count,
                "notes": "Existing snapshot reused and verified."
            }

        except Exception:
            pass

    # Download with retry and exponential backoff.

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            request = Request(
                source_url,
                headers={
                    "User-Agent": "Exoplanet-Discoveries-Team1"
                }
            )

            with urlopen(request, timeout=TIMEOUT) as response:

                content = response.read()

            # Verify XML before accepting the download.

            planet_count = count_planets(content)

            file_hash = get_sha256(content)

            # Atomic write: avoid incomplete final files.

            temporary_file = destination.with_suffix(
                destination.suffix + ".part"
            )

            temporary_file.write_bytes(content)

            temporary_file.replace(destination)

            return {
                "ok": True,
                "file_name": destination.relative_to(PROJECT_ROOT / "data" / "raw").as_posix(),
                "source_url": source_url,
                "retrieved_at_utc": retrieved_at,
                "sha256": file_hash,
                "row_count": planet_count,
                "notes": "Downloaded and XML-verified."
            }

        except (HTTPError, URLError, TimeoutError, OSError, ET.ParseError) as error:

            if attempt == MAX_RETRIES:

                return {
                    "ok": False,
                    "file_name": destination.relative_to(PROJECT_ROOT / "data" / "raw").as_posix(),
                    "source_url": source_url,
                    "retrieved_at_utc": retrieved_at,
                    "sha256": "",
                    "row_count": 0,
                    "notes": f"Download/verification failed: {error}"
                }

            time.sleep(min(2 ** attempt, 30))

        except Exception as error:

            return {
                "ok": False,
                "file_name": destination.relative_to(PROJECT_ROOT / "data" / "raw").as_posix(),
                "source_url": source_url,
                "retrieved_at_utc": retrieved_at,
                "sha256": "",
                "row_count": 0,
                "notes": f"Unexpected error: {error}"
            }


# ============================================================
# 5. UPDATE SHARED MANIFEST
# ============================================================

def update_manifest(results):

    MANIFEST_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    existing_rows = []

    if MANIFEST_FILE.exists():

        with open(
            MANIFEST_FILE,
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            existing_rows = list(csv.DictReader(file))

    # Preserve existing records from other sources.

    updated = {}

    for row in existing_rows:

        key = (
            row.get("source", ""),
            row.get("file_name", ""),
            row.get("retrieved_at_utc", "")
        )

        updated[key] = {
            field: row.get(field, "")
            for field in MANIFEST_FIELDS
        }

    # Add or update XML records.

    for result in results:

        key = (
            "xml",
            result["file_name"],
            result["retrieved_at_utc"]
        )

        updated[key] = {
            "source": "xml",
            "source_url": result["source_url"],
            "retrieved_at_utc": result["retrieved_at_utc"],
            "file_name": result["file_name"],
            "sha256": result["sha256"],
            "row_count": result["row_count"],
            "notes": result["notes"]
        }

    with open(
        MANIFEST_FILE,
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=MANIFEST_FIELDS
        )

        writer.writeheader()

        writer.writerows(updated.values())

    print(f"\n[INFO] Manifest updated: {MANIFEST_FILE}")


# ============================================================
# 6. SAVE FAILED DOWNLOADS
# ============================================================

def save_errors(results):

    failed = [
        result for result in results
        if not result["ok"]
    ]

    ERROR_LOG.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        ERROR_LOG,
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        fields = [
            "file_name",
            "source_url",
            "error"
        ]

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()

        for result in failed:

            writer.writerow({
                "file_name": result["file_name"],
                "source_url": result["source_url"],
                "error": result["notes"]
            })

    print(f"[INFO] Error log saved: {ERROR_LOG}")

    return len(failed)


# ============================================================
# 7. DOWNLOAD ALL XML FILES
# ============================================================

def download_all_xml():

    print("\n" + "=" * 65)
    print("TEAM 1 - OPEN EXOPLANET CATALOGUE XML LOADER")
    print("=" * 65)

    inventory = load_inventory()

    xml_files = inventory["files"]

    retrieved_at = inventory["retrieved_at_utc"]

    snapshot_dir = get_snapshot_directory(inventory)

    snapshot_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    print(f"\n[INFO] Total XML files: {len(xml_files)}")
    print(f"[INFO] Snapshot directory: {snapshot_dir}")
    print(f"[INFO] Workers: {MAX_WORKERS}")

    results = []

    completed = 0

    with ThreadPoolExecutor(
        max_workers=MAX_WORKERS
    ) as executor:

        futures = {
            executor.submit(
                download_one,
                filename,
                snapshot_dir,
                retrieved_at
            ): filename
            for filename in xml_files
        }

        for future in as_completed(futures):

            result = future.result()

            results.append(result)

            completed += 1

            if completed % 50 == 0 or completed == len(xml_files):

                successful = sum(
                    1 for item in results if item["ok"]
                )

                print(
                    f"[PROGRESS] {completed}/{len(xml_files)} "
                    f"| Successful: {successful} "
                    f"| Failed: {len(results) - successful}"
                )

    results.sort(key=lambda item: item["file_name"])

    update_manifest(results)

    failed_count = save_errors(results)

    successful_count = len(results) - failed_count

    total_planets = sum(
        item["row_count"]
        for item in results
        if item["ok"]
    )

    print("\n" + "=" * 65)
    print("XML DOWNLOAD SUMMARY")
    print("=" * 65)

    print(f"Discovered files : {len(xml_files)}")
    print(f"Successful files : {successful_count}")
    print(f"Failed files     : {failed_count}")
    print(f"Planet records   : {total_planets}")

    print(f"\nSnapshot: {snapshot_dir}")
    print(f"Manifest: {MANIFEST_FILE}")

    if failed_count == 0:

        print("\n[SUCCESS] ALL XML FILES DOWNLOADED AND VERIFIED.")

    else:

        print("\n[WARNING] Some files failed. Run again to retry them.")

    print("=" * 65)

    return failed_count


# ============================================================
# 8. MAIN
# ============================================================

if __name__ == "__main__":

    try:

        failed = download_all_xml()

        if failed > 0:
            raise SystemExit(1)

    except Exception as error:

        print(f"\n[FATAL ERROR] {error}")

        raise SystemExit(1)
