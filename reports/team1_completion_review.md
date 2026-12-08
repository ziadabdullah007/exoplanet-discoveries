# Team 1 Completion Review — Revised NASA Ingestion

Review basis: the supplied Project 19 grading-aligned team plan and this Team 1 project copy. Scope: Team 1 Member 1 (XML), Member 2 (NASA), and shared Team 1 requirements only.

## Official responsibilities

### Member 1 — Open Exoplanet Catalogue (XML)
- Download XML files from the public GitHub source by code.
- Preserve untouched dated raw snapshots.
- Parse nested systems → stars → planets and flatten to one row per planet.
- Record parse errors and source metadata.

### Member 2 — NASA Exoplanet Archive (TAP/API)
- Query the NASA TAP endpoint and request the agreed columns.
- Handle large result sets and service limits.
- Implement timeouts, retries, and error logging.
- Preserve raw responses.
- Retain NASA `default_flag` for downstream selection.

### Shared Team 1
- Record source URL, UTC retrieval time, file name, SHA256, row count, and notes in `data/raw/MANIFEST.csv`.
- Keep raw source responses untouched.
- Keep parsing and derived outputs outside `data/raw/`.
- Provide source evaluation notes covering reliability, readability, cleanliness, and expected longevity.

## XML evidence in this project copy

| Check | Existing evidence |
|---|---:|
| XML files in inventory | 4,081 |
| XML files in dated snapshot | 4,081 |
| Planet records in XML interim CSV | 5,414 |
| XML parse-error rows | 0 |
| XML download-error rows | 0 |

The XML loader and parser are present at the exact required paths:
- `src/ingestion/xml_loader.py`
- `src/ingestion/xml_parser.py`

The inventory generator is provided at `src/ingestion/build_xml_inventory.py`.

## NASA correction included in this project copy

The previous implementation attempted client-side keyset pagination using `pl_name` and `pl_refname`. The supplied run stopped after 5,000 rows and then received an empty second page. That did not prove completeness.

The revised `src/ingestion/nasa_api.py` now:
1. Queries NASA live counts for all rows in `ps` and rows where `default_flag=1`.
2. Uses the NASA TAP asynchronous job workflow for the full result set instead of the fragile keyset cursor.
3. Preserves all requested columns, including `default_flag`.
4. Retains all published solutions in `ps`; it does not filter to default rows because Team 2 owns the downstream default-solution selection.
5. Compares downloaded row counts against the live NASA counts before publishing the interim CSV.
6. Saves the untouched response in a new timestamped raw snapshot and records URL, UTC time, SHA256, row count, and notes in the manifest.
7. Leaves the previous interim CSV unchanged if download or count validation fails.

NASA's official TAP guide describes `ps` as the Planetary Systems table, documents `default_flag=1` as the default solution, and recommends a TAP client for large Planetary Systems downloads:
https://exoplanetarchive.ipac.caltech.edu/docs/TAP/usingTAP.html

## Final verification required on an internet-enabled computer

Run from the inner `Exoplanet_Discoveries` folder:

```powershell
python src/ingestion/nasa_api.py
python src/ingestion/verify_nasa_completeness.py
python src/ingestion/nasa_shared_schema.py
```

The verification script checks:
- live `COUNT(*) FROM ps` against the interim CSV and newest raw snapshot;
- live `default_flag=1` count against local default-flag rows;
- raw file presence and SHA256 against the newest NASA manifest entries.

A successful live run produces `logs/nasa_completeness_check.json`. The delivered ZIP includes the corrected code and previous raw evidence, but cannot contain a newly fetched NASA result from this preparation environment because external DNS access was unavailable here. Do not claim the live completeness check has passed until the user runs the commands and the verifier exits with code 0.

## Ownership boundary

Wikipedia scraping, profiling/cleaning, transformations, integration, validation, visualization, and final publishing are owned by Teams 2 and 3 in the official team division. They are not silently added to Team 1's task list.
