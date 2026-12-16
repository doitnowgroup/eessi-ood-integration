
import json
import re
from pathlib import Path

CATALOGUE_DIR = (
    Path(__file__).resolve().parents[1]
    / "cache" / "catalogues"
)

RELEASE_PATTERN = re.compile(r"^\d{4}\.\d{2}$")


def load_catalogue(release):
    if not RELEASE_PATTERN.fullmatch(release):
        raise ValueError("Invalid EESSI release")

    path = CATALOGUE_DIR / f"{release}.json"

    if not path.is_file():
        raise FileNotFoundError(
            f"Catalogue not available: {release}"
        )

    with path.open(encoding="utf-8") as file:
        return json.load(file)


def search_software(release, query=""):
    catalogue = load_catalogue(release)
    software = catalogue.get("software", {})

    query = query.strip().lower()

    results = []

    for name, details in software.items():
        if query and query not in name.lower():
            continue

        results.append({
            "name": name,
            "versions": details.get("versions", []),
        })

    return sorted(
        results,
        key=lambda item: item["name"].lower()
    )

