# Team 1 — Final Run Instructions

Run every command from the inner project directory `Exoplanet_Discoveries/` (the folder containing `src/`, `data/`, and `logs/`).

## A. Regenerate XML inventory (if GitHub discovery must be refreshed)

```powershell
python src/ingestion/build_xml_inventory.py
```

Then refresh XML snapshots and parse the downloaded XML:

```powershell
python src/ingestion/xml_loader.py
python src/ingestion/xml_parser.py
```

The XML inventory script discovers `.xml` files under the Open Exoplanet Catalogue repository's `systems/` directory and records the GitHub commit and UTC retrieval time. The loader uses the generated inventory.

## B. Download all NASA Planetary Systems solution rows

```powershell
python src/ingestion/nasa_api.py
```

The NASA `ps` table contains published parameter solutions for confirmed exoplanets. A planet can have multiple rows because multiple publications can report different solutions. Team 1 downloads all rows and preserves `default_flag`; it does not filter to `default_flag=1`, because the project division assigns NASA default-row selection to Team 2's cleaning stage.

The revised script recognizes NASA UWS opaque job IDs such as `tap_233tx9xo` and explicitly starts the job with `PHASE=RUN`.

The revised script:
- checks live `COUNT(*)` for `ps` and the count of `default_flag=1`;
- submits the large CSV query as a NASA TAP asynchronous job;
- waits for the job to complete;
- validates returned columns and compares both live counts with downloaded rows;
- saves the untouched response under a new timestamped raw snapshot;
- records the raw response URL, UTC retrieval time, file name, SHA256, row count, and notes in the manifest;
- appends a retrieval-log entry;
- writes the interim CSV only after count validation succeeds;
- leaves the existing interim CSV unchanged if the download or count checks fail.

## C. Verify NASA completeness and raw-file integrity

```powershell
python src/ingestion/verify_nasa_completeness.py
```

A successful run creates `logs/nasa_completeness_check.json` and exits with code 0. It compares:
- live `ps` solution-row count vs. local interim rows;
- live `ps` solution-row count vs. raw rows from the newest NASA run;
- live `default_flag=1` count vs. local default-flag rows;
- manifest SHA256 values vs. the newest raw snapshot files.

The total number of `ps` rows is a parameter-solution row count, not the number of unique planets. Keep `default_flag` for Team 2's downstream default-solution selection.

## D. Build the shared-schema projection

```powershell
python src/ingestion/nasa_shared_schema.py
```

This writes `data/interim/nasa_planets_shared.csv` from the latest NASA interim data and the newest NASA manifest run. It does not modify raw snapshots.

## Important

- Do not delete or edit files under `data/raw/`.
- Do not manually edit the manifest or inventory.
- Do not treat an old 5,000-row snapshot as complete.
- The final offline pipeline and Team 2/Team 3 deliverables remain owned by those teams in the project division.
