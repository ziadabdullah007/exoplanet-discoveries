"""
Build data/interim/xml_inventory.json directly from the Open Exoplanet Catalogue
GitHub repository. The loader can then consume the generated inventory.

Usage:
    python src/ingestion/build_xml_inventory.py
    python src/ingestion/build_xml_inventory.py --branch master
"""
import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY = "OpenExoplanetCatalogue/open_exoplanet_catalogue"
DEFAULT_BRANCH = "master"
OUTPUT = PROJECT_ROOT / "data" / "interim" / "xml_inventory.json"
API_ROOT = "https://api.github.com"


def get_json(url, retries=4, timeout=45):
    request = Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "Exoplanet-Discoveries-Team1/1.0",
    })
    for attempt in range(1, retries + 1):
        try:
            with urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code not in (403, 408, 429, 500, 502, 503, 504) or attempt == retries:
                raise
        except (URLError, TimeoutError, OSError):
            if attempt == retries:
                raise
        time.sleep(min(2 ** attempt, 30))
    raise RuntimeError("GitHub API retries exhausted")


def list_xml_files(branch):
    # Git Trees is a single efficient request. GitHub may mark very large trees
    # as truncated; in that case, fall back to recursive Contents API traversal.
    tree_url = f"{API_ROOT}/repos/{REPOSITORY}/git/trees/{quote(branch, safe='')}?recursive=1"
    tree = get_json(tree_url)
    files = [
        item["path"] for item in tree.get("tree", [])
        if item.get("type") == "blob"
        and item.get("path", "").lower().endswith(".xml")
        and item.get("path", "").startswith("systems/")
    ]
    if not tree.get("truncated", False):
        return sorted(set(files)), tree.get("sha"), False

    collected = []
    def walk(path=""):
        suffix = f"/{quote(path, safe='/')}" if path else ""
        url = f"{API_ROOT}/repos/{REPOSITORY}/contents{suffix}?ref={quote(branch, safe='')}"
        entries = get_json(url)
        if not isinstance(entries, list):
            raise RuntimeError(f"Unexpected GitHub Contents response for {path or '/'}")
        for item in entries:
            if item.get("type") == "dir":
                walk(item["path"])
            elif item.get("type") == "file" and item.get("path", "").lower().endswith(".xml"):
                collected.append(item["path"])
    walk("systems")
    return sorted(set(collected)), tree.get("sha"), True


def main():
    parser = argparse.ArgumentParser(description="Generate the OEC XML file inventory from GitHub.")
    parser.add_argument("--branch", default=DEFAULT_BRANCH)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    files, commit_sha, used_fallback = list_xml_files(args.branch)
    if not files:
        raise RuntimeError("GitHub returned zero XML files; refusing to overwrite the inventory.")

    retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
    inventory = {
        "repository": f"https://github.com/{REPOSITORY}",
        "branch": args.branch,
        "commit_sha": commit_sha,
        "retrieved_at_utc": retrieved,
        "inventory_source": "GitHub REST API (Git Trees; Contents API fallback if tree is truncated)",
        "tree_truncated": used_fallback,
        "total_xml_files": len(files),
        "files": files,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".tmp")
    temporary.write_text(json.dumps(inventory, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")
    temporary.replace(args.output)
    print(f"Inventory written: {args.output}")
    print(f"XML files found: {len(files)}")
    print(f"Git commit: {commit_sha or 'not returned'}")
    print(f"Retrieved UTC: {retrieved}")


if __name__ == "__main__":
    main()
