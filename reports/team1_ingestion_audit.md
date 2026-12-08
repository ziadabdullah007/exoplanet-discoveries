# Team 1 — Ingestion Audit and Finalization Notes

## Existing snapshot evidence

The project copy initially contained:
- 4,081 XML inventory entries and 4,081 dated XML snapshot files;
- 5,414 XML planet records;
- 5,000 NASA rows in `nasa_planets_raw.csv`;
- a NASA raw snapshot with 5,000 rows plus a second header-only page;
- a manifest with 4,083 entries (4,081 XML + 2 NASA pages).

The initial manifest audit found no missing referenced raw files and no SHA256 mismatches. This established integrity of the saved files, not completeness of the NASA query.

## NASA issue found

The original keyset pagination stopped after the first 5,000 rows. The second page returned zero rows. Since the live NASA `ps` table count was 40,428 during the user's local verification, the 5,000-row local dataset was incomplete for the unfiltered `ps` query.

The count 40,428 is a count of published parameter-solution rows, not unique planets. NASA's `ps` table may contain multiple published solutions for the same confirmed planet. `default_flag=1` identifies the archive's default solution. Team 1 must retain the flag and the solution rows; Team 2 performs the downstream default-row selection.

## Code changes in this revision

- Replaced fragile keyset pagination in `src/ingestion/nasa_api.py` with NASA TAP asynchronous job retrieval for the full `ps` result.
- Added pre-download live count checks for all `ps` rows and `default_flag=1` rows.
- Added row-count and default-flag-count gates before replacing the interim CSV.
- Kept raw response bytes immutable and recorded SHA256 and row count in `data/raw/MANIFEST.csv`.
- Preserved the existing NASA error-log schema and appended retrieval history.
- Updated `verify_nasa_completeness.py` to compare only the newest NASA run, rather than incorrectly summing raw pages across every historical snapshot.
- Updated `nasa_shared_schema.py` to use metadata from the newest NASA run.
- Updated the Team 1 source evaluation and runbook.

## Validation performed while preparing this ZIP

- Python syntax compilation of revised ingestion and verification scripts.
- Existing XML inventory and source files retained.
- Existing raw snapshots were not edited or deleted.
- The preparation environment could not resolve external DNS; therefore, the revised asynchronous NASA download could not be live-executed here.

## Required user-side live run

From the inner project folder:

```powershell
python src/ingestion/nasa_api.py
python src/ingestion/verify_nasa_completeness.py
python src/ingestion/nasa_shared_schema.py
```

The NASA work is complete only when the first command reports that downloaded `ps` rows and `default_flag=1` rows match the live counts, and the verifier exits with code 0. Until then, the old 5,000-row interim file remains a preserved previous snapshot, not a verified complete dataset.


## Follow-up UWS compatibility fix
The NASA endpoint returned an opaque UWS job ID such as `tap_233tx9xo` rather than a numeric ID. The job URL parser now accepts opaque path IDs and can recover the ID from the UWS XML `<jobId>` element. A mocked regression test using the observed URL passed, including the explicit `PHASE=RUN` request. A live NASA download is still required.
