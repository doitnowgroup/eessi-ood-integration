#!/usr/bin/env python3

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_CATALOG_URL = (
    "https://www.eessi.io/api_data/data/"
    "eessi_api_metadata_software.json"
)


def fetch_catalog(url):
    request = Request(
        url,
        headers={
            "User-Agent": "eessi-ood-integration/0.1",
            "Accept": "application/json",
        },
    )

    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)

    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(
            f"Unable to retrieve EESSI catalogue from {url}: {exc}"
        ) from exc


def natural_version_key(value):
    parts = re.split(r"(\d+)", str(value))

    return [
        (0, int(part)) if part.isdigit()
        else (1, part.lower())
        for part in parts
    ]


def belongs_to_eessi_version(version_entry, eessi_version):
    """
    Check whether a software build belongs to the requested EESSI stack.

    EESSI metadata normally exposes the EESSI stack through
    required_modules.
    """

    expected = f"EESSI/{eessi_version}"

    required_modules = version_entry.get("required_modules", [])

    for required_module in required_modules:

        if isinstance(required_module, str):
            if required_module == expected:
                return True

        elif isinstance(required_module, dict):

            if required_module.get("full_module_name") == expected:
                return True

            if (
                required_module.get("module_name") == "EESSI"
                and str(required_module.get("module_version"))
                == str(eessi_version)
            ):
                return True

    return False


def normalize_version(version_entry):
    module = version_entry.get("module", {})

    full_module_name = module.get("full_module_name")

    if not full_module_name:
        return None

    return {
        "version": version_entry.get("version"),
        "module": full_module_name,
        "module_name": module.get("module_name"),
        "module_version": module.get("module_version"),
        "required_modules": version_entry.get("required_modules", []),
        "cpu_arch": version_entry.get("cpu_arch", []),
        "gpu_arch": version_entry.get("gpu_arch", {}),
    }


def normalize_catalog(raw_catalog, eessi_version):
    raw_software = raw_catalog.get("software", {})

    if not isinstance(raw_software, dict):
        raise RuntimeError(
            "Unexpected EESSI catalogue format: "
            "'software' is not a mapping."
        )

    normalized = {
        "eessi_version": eessi_version,
        "software": {},
    }

    for software_name, software_entry in raw_software.items():

        versions = []

        for version_entry in software_entry.get("versions", []):

            if not belongs_to_eessi_version(
                version_entry,
                eessi_version,
            ):
                continue

            normalized_version = normalize_version(version_entry)

            if normalized_version is None:
                continue

            versions.append(normalized_version)

        if not versions:
            continue

        versions.sort(
            key=lambda item: natural_version_key(
                item.get("version", "")
            ),
            reverse=True,
        )

        normalized["software"][software_name] = {
            "description": software_entry.get("description", ""),
            "homepage": software_entry.get("homepage", ""),
            "versions": versions,
        }

    return normalized


def write_json_atomic(data, output_path):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary_path = tempfile.mkstemp(
        prefix=output_path.name + ".",
        dir=output_path.parent,
    )

    try:
        with os.fdopen(fd, "w") as handle:
            json.dump(
                data,
                handle,
                indent=2,
                sort_keys=True,
            )
            handle.write("\n")

        os.replace(
            temporary_path,
            output_path,
        )

    except Exception:
        if os.path.exists(temporary_path):
            os.unlink(temporary_path)

        raise


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Build a normalized software catalogue "
            "from EESSI metadata."
        )
    )

    parser.add_argument(
        "--eessi-version",
        required=True,
        help="EESSI stack version, for example 2025.06",
    )

    parser.add_argument(
        "--catalog-url",
        default=DEFAULT_CATALOG_URL,
        help="EESSI software metadata JSON URL",
    )

    parser.add_argument(
        "--output",
        required=True,
        help="Output normalized JSON catalogue",
    )

    args = parser.parse_args()

    try:
        print(
            f"Fetching EESSI catalogue for "
            f"EESSI {args.eessi_version}..."
        )

        raw_catalog = fetch_catalog(
            args.catalog_url
        )

        catalog = normalize_catalog(
            raw_catalog,
            args.eessi_version,
        )

        if not catalog["software"]:
            raise RuntimeError(
                f"No software was found for "
                f"EESSI {args.eessi_version}."
            )

        write_json_atomic(
            catalog,
            args.output,
        )

    except RuntimeError as exc:
        print(
            f"ERROR: {exc}",
            file=sys.stderr,
        )
        return 1

    print(
        f"Found {len(catalog['software'])} software packages."
    )

    for software_name in sorted(catalog["software"]):
        count = len(
            catalog["software"][software_name]["versions"]
        )

        print(
            f"  {software_name}: {count} version(s)"
        )

    print()
    print(
        f"Catalogue written to: {args.output}"
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
