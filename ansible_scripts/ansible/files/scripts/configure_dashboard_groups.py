#!/usr/bin/env python3

from pathlib import Path
import re
import sys

import yaml


APPS_ROOT = Path("/var/www/ood/apps/sys")

CORE_GROUP = "Core Open OnDemand"
EESSI_GROUP = "EESSI"

CORE_COLOR = "#2563eb"
EESSI_COLOR = "#0f766e"


def load_manifest(path):
    try:
        data = yaml.safe_load(path.read_text()) or {}
    except Exception as exc:
        print(f"WARNING: unable to read {path}: {exc}")
        return None

    if not isinstance(data, dict):
        print(f"WARNING: invalid manifest structure: {path}")
        return None

    return data


def ensure_dict(data, key):
    value = data.get(key)

    if not isinstance(value, dict):
        value = {}
        data[key] = value

    return value


def clean_eessi_title(name):
    if not name:
        return ""

    return re.sub(
        r"\s*-\s*EESSI\s*$",
        "",
        str(name),
        flags=re.IGNORECASE,
    )


def configure_manifest(manifest):
    app_id = manifest.parent.name

    # Do not modify the Dashboard application's own manifest.
    if app_id == "dashboard":
        return False

    original = manifest.read_text()

    data = load_manifest(manifest)

    if data is None:
        return False

    metadata = ensure_dict(data, "metadata")
    tile = ensure_dict(data, "tile")

    is_eessi = (
        data.get("subcategory") == "EESSI"
        or metadata.get("dashboard_group") == EESSI_GROUP
    )

    if is_eessi:
        metadata["dashboard_group"] = EESSI_GROUP

        # Cleaner caption underneath the application name.
        data["caption"] = "EESSI"

        # Consistent EESSI tile styling.
        tile["border_color"] = EESSI_COLOR
        tile["sub_caption"] = "EESSI"

        # Avoid repeating "- EESSI" inside the tile because the
        # application already sits under the EESSI section.
        clean_title = clean_eessi_title(data.get("name"))

        if clean_title:
            tile["title"] = clean_title

        group = EESSI_GROUP

    else:
        metadata["dashboard_group"] = CORE_GROUP

        # Replace the default "System Installed App" caption.
        data["caption"] = "Open OnDemand"

        # Consistent native OOD styling.
        tile["border_color"] = CORE_COLOR
        tile["sub_caption"] = "Open OnDemand"

        group = CORE_GROUP

    rendered = yaml.safe_dump(
        data,
        sort_keys=False,
        allow_unicode=True,
    )

    if rendered == original:
        print(f"UNCHANGED [{group}]: {app_id}")
        return False

    manifest.write_text(rendered)

    print(f"UPDATED   [{group}]: {app_id}")
    return True


def main():
    if not APPS_ROOT.is_dir():
        print(f"ERROR: application directory does not exist: {APPS_ROOT}")
        return 1

    manifests = sorted(APPS_ROOT.glob("*/manifest.yml"))

    if not manifests:
        print(f"ERROR: no manifests found below {APPS_ROOT}")
        return 1

    changed = 0

    for manifest in manifests:
        if configure_manifest(manifest):
            changed += 1

    print()
    print(f"CHANGED={changed}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
