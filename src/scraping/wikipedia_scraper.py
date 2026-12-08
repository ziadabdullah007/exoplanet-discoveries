from __future__ import annotations

import csv
import hashlib
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from urllib.parse import quote, urlparse
from urllib.robotparser import RobotFileParser

import requests

DEFAULT_PAGES: list[str] = [
    "List_of_exoplanets",
    "List_of_potentially_habitable_exoplanets",
    "Lists_of_exoplanets",
]

DEFAULT_USER_AGENT = (
    "ExoplanetResearchPipeline/1.0 "
    "(Educational Data Pipeline; contact: student-research@example.edu)"
)


def compute_sha256(file_path: Path) -> str:
    hasher = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def is_allowed_by_robots(page_url: str, user_agent: str, timeout: int = 15) -> bool:
    parsed = urlparse(page_url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = RobotFileParser()
    parser.set_url(robots_url)
    try:
        resp = requests.get(
            robots_url,
            headers={"User-Agent": user_agent},
            timeout=timeout,
        )
        if resp.status_code >= 400:
            return True
        parser.parse(resp.text.splitlines())
        return parser.can_fetch(user_agent, page_url)
    except requests.RequestException:
        return True


def append_manifest_row(
    manifest_path: Path,
    source_name: str,
    source_url: str,
    retrieved_at_utc: str,
    file_path: Path,
    row_count: int | str,
    notes: str,
) -> None:
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "source",
        "source_url",
        "retrieved_at_utc",
        "file_name",
        "sha256",
        "row_count",
        "notes",
    ]
    file_exists = manifest_path.exists() and manifest_path.stat().st_size > 0
    with manifest_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerow(
            {
                "source": source_name,
                "source_url": source_url,
                "retrieved_at_utc": retrieved_at_utc,
                "file_name": str(file_path.as_posix()),
                "sha256": compute_sha256(file_path),
                "row_count": row_count,
                "notes": notes,
            }
        )


def fetch_wikipedia_pages(
    pages: Iterable[str] | None = None,
    raw_dir: Path = Path("data/raw/wikipedia"),
    manifest_path: Path = Path("data/raw/MANIFEST.csv"),
    user_agent: str = DEFAULT_USER_AGENT,
    delay_seconds: float = 1.2,
    force_refresh: bool = False,
    timeout: int = 20,
) -> list[Path]:
    if delay_seconds < 1.0:
        raise ValueError("delay_seconds must be >= 1.0 second to scrape ethically.")

    page_list = list(pages) if pages is not None else DEFAULT_PAGES
    snapshot_ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    cache_dir = raw_dir / "snapshots" / snapshot_ts
    cache_dir.mkdir(parents=True, exist_ok=True)

    saved_files: list[Path] = []
    headers = {"User-Agent": user_agent}

    for idx, title in enumerate(page_list):
        safe_title = title.strip().replace(" ", "_")
        url = f"https://en.wikipedia.org/wiki/{quote(safe_title)}"
        out_file = cache_dir / f"{safe_title}.html"

        existing_caches = sorted(raw_dir.glob(f"snapshots/*/{safe_title}.html"))
        if not force_refresh and existing_caches:
            cached_file = existing_caches[-1]
            saved_files.append(cached_file)
            continue

        if not is_allowed_by_robots(url, user_agent=user_agent, timeout=timeout):
            print(f"[SKIPPED by robots.txt] {url}")
            continue

        if idx > 0:
            time.sleep(delay_seconds)

        retrieved_at_utc = datetime.now(timezone.utc).isoformat()
        response = requests.get(url, headers=headers, timeout=timeout)
        response.raise_for_status()

        out_file.write_text(response.text, encoding="utf-8")
        saved_files.append(out_file)

        append_manifest_row(
            manifest_path=manifest_path,
            source_name="wikipedia",
            source_url=url,
            retrieved_at_utc=retrieved_at_utc,
            file_path=out_file,
            row_count="html_snapshot",
            notes=f"Ethical cached Wikipedia page ({safe_title})",
        )

    return saved_files


if __name__ == "__main__":
    files = fetch_wikipedia_pages()
    print(f"Cached {len(files)} Wikipedia page(s).")
