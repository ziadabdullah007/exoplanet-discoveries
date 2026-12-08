"""
Create a NASA interim dataset using the shared core schema.

This script reads the already downloaded NASA CSV and the existing manifest.
It does not contact NASA and does not modify raw NASA snapshots or the
original nasa_planets_raw.csv file.
"""
import csv
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
NASA_INPUT = PROJECT_ROOT / "data" / "interim" / "nasa_planets_raw.csv"
MANIFEST = PROJECT_ROOT / "data" / "raw" / "MANIFEST.csv"
OUTPUT = PROJECT_ROOT / "data" / "interim" / "nasa_planets_shared.csv"

SHARED_FIELDS = [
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
]

NASA_FIELDS = [
    "pl_name", "hostname", "disc_year", "discoverymethod",
    "pl_bmassj", "pl_radj", "pl_orbper", "sy_dist",
    "default_flag", "pl_refname", "pl_rade", "pl_insol", "pl_eqt",
]

def main():
    with NASA_INPUT.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        missing = [name for name in NASA_FIELDS if name not in (reader.fieldnames or [])]
        if missing:
            raise ValueError("NASA input is missing fields: " + ", ".join(missing))

    with MANIFEST.open("r", encoding="utf-8-sig", newline="") as f:
        manifest = list(csv.DictReader(f))
    nasa_pages = [r for r in manifest if r.get("source") == "nasa"]
    if not nasa_pages:
        raise ValueError("No NASA records found in MANIFEST.csv")
    # Use metadata from the newest NASA run, not an older snapshot.
    latest_run = max(r.get("retrieved_at_utc", "") for r in nasa_pages)
    latest_pages = [r for r in nasa_pages if r.get("retrieved_at_utc", "") == latest_run]
    source_url = latest_pages[0].get("source_url", "")
    retrieved_at = latest_run

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fields = SHARED_FIELDS + NASA_FIELDS
    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for index, row in enumerate(rows, start=1):
            writer.writerow({
                "planet_name": row.get("pl_name", ""),
                "normalized_planet_name": "",
                "host_star": row.get("hostname", ""),
                "discovery_year": row.get("disc_year", ""),
                "discovery_method": row.get("discoverymethod", ""),
                "mass_jupiter": row.get("pl_bmassj", ""),
                "radius_jupiter": row.get("pl_radj", ""),
                "orbital_period_days": row.get("pl_orbper", ""),
                # NASA sy_dist is in parsecs; XML shared distance_ly is light-years.
                # Leave this shared field blank rather than mixing units.
                "distance_ly": "",
                "source": "nasa",
                "source_record_id": f"nasa::row_{index:06d}",
                "source_file_or_url": source_url,
                "retrieved_at_utc": retrieved_at,
                **{name: row.get(name, "") for name in NASA_FIELDS},
            })
    print(f"NASA rows mapped: {len(rows)}")
    print(f"Output: {OUTPUT}")
    print("Original NASA interim CSV and raw snapshots were not modified.")

if __name__ == "__main__":
    main()
