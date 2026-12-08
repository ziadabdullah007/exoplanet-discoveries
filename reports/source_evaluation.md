# Source Evaluation
## Project 19 — Exoplanet Discoveries Dataset

This document evaluates the three project sources using the criteria in the grading-aligned team plan: reliability, readability, cleanliness, and expected longevity.

### 1. Open Exoplanet Catalogue (XML)

- **Reliability:** Public scientific catalogue containing structured planetary-system records. It is useful for source-level planet and host-star information; records should remain traceable to their original XML files.
- **Readability:** XML is machine-readable and represents nested systems, stars, and planets.
- **Cleanliness:** The structure is consistent enough for automated parsing, but optional measurements may be missing and some fields can vary between records.
- **Expected longevity:** The source is maintained in a public GitHub repository. Continued availability depends on repository maintenance.
- **Ingestion evidence in the supplied snapshot:** 4,081 XML files in the inventory and dated snapshot; 5,414 planet records parsed; 0 recorded parse errors.
- **Provenance:** Each downloaded file is stored in a dated raw snapshot and recorded in `data/raw/MANIFEST.csv` with source URL, UTC retrieval time, relative file path, SHA256, row count, and notes.

### 2. NASA Exoplanet Archive (TAP/API)

- **Reliability:** NASA Exoplanet Archive is a NASA-hosted scientific archive. Its TAP interface provides programmatic access to the Planetary Systems (`ps`) table.
- **Readability:** TAP supports ADQL queries and structured CSV output.
- **Cleanliness:** The `ps` table contains multiple published parameter solutions for some confirmed planets. Therefore, one planet name can occur in multiple rows. The `default_flag` field identifies the archive's default solution and must be preserved for downstream selection; Team 1 does not discard non-default solutions.
- **Expected longevity:** The NASA Exoplanet Archive is an established scientific data service. Future availability and table contents are not guaranteed.
- **Ingestion scope:** Retrieve all requested columns from `ps`, preserving all returned solution rows and `default_flag`. The NASA documentation describes `default_flag=1` as the default solution and provides a count query for confirmed planets from `ps`.
- **Pagination/download method:** `src/ingestion/nasa_api.py` uses the TAP asynchronous job interface for the large result set, checks the live `COUNT(*)` before publishing the interim CSV, and records retries/timeouts/errors.
- **Completeness evidence:** Run `python src/ingestion/verify_nasa_completeness.py` after ingestion. It compares the live `ps` row count and live default-solution count against the newest local snapshot and interim CSV. Do not claim completeness until this report passes.
- **Official documentation:** https://exoplanetarchive.ipac.caltech.edu/docs/TAP/usingTAP.html

### 3. Wikipedia (Team 2 source)

- **Reliability:** Secondary reference source. Statements should be cross-checked against scientific catalogues.
- **Readability:** Human-readable pages with tables, citations, and footnotes.
- **Cleanliness:** HTML tables require parsing; footnotes, formatting, and naming differences require careful handling.
- **Expected longevity:** Public website with frequently changing content.
- **Ingestion evidence:** Owned by Team 2; this Team 1 copy does not claim that the Wikipedia scraper has been completed.

## Overall Evaluation

The XML and NASA sources provide structured scientific catalogue data. Wikipedia is an additional secondary source for comparison. All raw source responses must remain unchanged; parsing, cleaning, normalization, and transformations belong in separate outputs.

## Team 1 status note

The original project snapshot contained 5,000 NASA rows, which was not complete for the unfiltered `ps` query. The revised NASA ingestion script now uses the TAP asynchronous job workflow and verifies the live total and default-solution counts before replacing `nasa_planets_raw.csv`. The updated code has passed Python syntax compilation in the preparation environment. A live run from an internet-enabled computer is still required to create the complete current snapshot and a passing `nasa_completeness_check.json`.
