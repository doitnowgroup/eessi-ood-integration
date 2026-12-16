#!/usr/bin/env python3

"""
Generate Open OnDemand applications from EESSI catalogues.

Features
--------
- Supports multiple EESSI releases in one OOD deployment.
- Applications without ``eessi_version`` use the default release.
- Applications can select another release with:

      eessi_version: "2023.06"

- Additional catalogues are loaded automatically from:

      eessi_catalog_<VERSION>.json

- Jinja2 templates (*.j2) are rendered automatically.
- Static files such as PNG/SVG icons are copied automatically.
- Template file permissions are preserved.
- Existing generated app directories are replaced cleanly.
- Optional exact module pinning is supported.

Example
-------

Current application:

    gmsh:
      enabled: true
      software: "gmsh"
      name: "Gmsh - EESSI"
      template: "gmsh"
      executable: "gmsh"

Legacy application:

    paraver:
      enabled: true
      software: "Paraver"
      name: "Paraver - EESSI"
      template: "paraver"
      executable: "wxparaver"
      eessi_version: "2023.06"
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined


# ======================================================================
# Generic file loading
# ======================================================================


def load_json(path: Path) -> Any:
    """Load JSON from path."""

    if not path.is_file():
        raise FileNotFoundError(
            "File does not exist: {}".format(path)
        )

    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_yaml(path: Path) -> Any:
    """Load YAML from path."""

    if not path.is_file():
        raise FileNotFoundError(
            "File does not exist: {}".format(path)
        )

    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


# ======================================================================
# Application configuration
# ======================================================================


def get_apps_from_config(
    config: Any,
) -> Dict[str, Dict[str, Any]]:
    """
    Extract application definitions from the YAML configuration.

    Supported layouts:

      apps:
        gmsh:
          ...

    or:

      applications:
        gmsh:
          ...

    or a direct mapping:

      gmsh:
        software: gmsh
        ...

      paraver:
        software: Paraver
        ...
    """

    if not isinstance(config, dict):
        raise ValueError(
            "Application configuration must be a YAML mapping."
        )

    if "apps" in config:
        apps = config["apps"]

        if not isinstance(apps, dict):
            raise ValueError(
                "'apps' must be a YAML mapping."
            )

        return apps

    if "applications" in config:
        apps = config["applications"]

        if not isinstance(apps, dict):
            raise ValueError(
                "'applications' must be a YAML mapping."
            )

        return apps

    # Direct-map format.
    apps = {}

    for app_id, value in config.items():
        if not isinstance(value, dict):
            continue

        # Only consider mappings that look like application definitions.
        if "software" in value or "template" in value:
            apps[app_id] = value

    if not apps:
        raise ValueError(
            "No application definitions found in configuration."
        )

    return apps


# ======================================================================
# Catalogue handling
# ======================================================================


def get_catalog_path_for_version(
    version: str,
    default_version: str,
    default_catalog_path: Path,
) -> Path:
    """
    Return the catalogue path corresponding to an EESSI release.

    The path passed with --catalog represents the default release.

    Other releases use:

        eessi_catalog_<VERSION>.json

    Example:

        eessi_catalog.json
        eessi_catalog_2023.06.json
    """

    if version == default_version:
        return default_catalog_path

    return (
        default_catalog_path.parent
        / "eessi_catalog_{}.json".format(version)
    )


def get_catalog_for_version(
    version: str,
    default_version: str,
    default_catalog_path: Path,
    catalog_cache: Dict[str, Any],
) -> Any:
    """
    Load the catalogue for one EESSI release.

    Loaded catalogues are cached so each JSON file is read only once.
    """

    if version in catalog_cache:
        return catalog_cache[version]

    catalog_path = get_catalog_path_for_version(
        version=version,
        default_version=default_version,
        default_catalog_path=default_catalog_path,
    )

    if not catalog_path.is_file():
        raise FileNotFoundError(
            "No catalogue found for EESSI {}: {}".format(
                version,
                catalog_path,
            )
        )

    catalog = load_json(catalog_path)

    catalog_cache[version] = catalog

    print(
        "Loaded EESSI {} catalogue: {}".format(
            version,
            catalog_path,
        )
    )

    return catalog


# ======================================================================
# Catalogue parsing
# ======================================================================


def version_from_module(module_name: str) -> str:
    """
    Extract a display version from an Lmod module name.

    Example:

        gmsh/4.15.0-foss-2025a

    becomes:

        4.15.0-foss-2025a
    """

    if "/" in module_name:
        return module_name.split("/", 1)[1]

    return module_name


def normalize_version_item(
    item: Any,
) -> Optional[Dict[str, str]]:
    """
    Convert one catalogue entry into:

        {
            "version": "...",
            "module": "..."
        }
    """

    if isinstance(item, str):
        return {
            "version": version_from_module(item),
            "module": item,
        }

    if not isinstance(item, dict):
        return None

    module_name = (
        item.get("module")
        or item.get("module_name")
        or item.get("full_name")
        or item.get("full_module")
    )

    version = item.get("version")

    if module_name:
        module_name = str(module_name)

        if version is None:
            version = version_from_module(module_name)

        return {
            "version": str(version),
            "module": module_name,
        }

    return None


def deduplicate_versions(
    versions: List[Dict[str, str]],
) -> List[Dict[str, str]]:
    """Remove duplicate module entries while preserving order."""

    result = []
    seen = set()  # type: Set[str]

    for item in versions:
        module_name = item["module"]

        if module_name in seen:
            continue

        seen.add(module_name)
        result.append(item)

    return result


def normalize_versions(
    entry: Any,
) -> List[Dict[str, str]]:
    """
    Normalize several possible catalogue structures.

    Result:

        [
            {
                "version": "...",
                "module": "..."
            }
        ]
    """

    versions = []  # type: List[Dict[str, str]]

    if entry is None:
        return versions

    # Example:
    #
    # [
    #   "gmsh/4.15.0-foss-2025a"
    # ]
    #
    # or:
    #
    # [
    #   {
    #     "version": "4.15.0",
    #     "module": "gmsh/4.15.0-foss-2025a"
    #   }
    # ]
    if isinstance(entry, list):

        for item in entry:
            normalized = normalize_version_item(item)

            if normalized:
                versions.append(normalized)

        return deduplicate_versions(versions)

    # Single string module.
    if isinstance(entry, str):

        normalized = normalize_version_item(entry)

        if normalized:
            versions.append(normalized)

        return versions

    if not isinstance(entry, dict):
        return versions

    # Common nested structures.
    for field in (
        "versions",
        "modules",
        "releases",
        "builds",
    ):
        if field in entry:
            return normalize_versions(entry[field])

    # Single object:
    #
    # {
    #   "version": "...",
    #   "module": "..."
    # }
    normalized = normalize_version_item(entry)

    if normalized:
        return [normalized]

    # Mapping:
    #
    # {
    #   "4.15.0": "gmsh/4.15.0-foss-2025a"
    # }
    for key, value in entry.items():

        if isinstance(value, str) and "/" in value:

            versions.append(
                {
                    "version": str(key),
                    "module": value,
                }
            )

        elif isinstance(value, dict):

            normalized = normalize_version_item(value)

            if normalized:
                versions.append(normalized)

    return deduplicate_versions(versions)


def lookup_in_mapping(
    mapping: Dict[str, Any],
    software: str,
) -> Optional[Any]:
    """Case-insensitive software lookup in a dictionary."""

    if software in mapping:
        return mapping[software]

    wanted = software.casefold()

    for key, value in mapping.items():

        if str(key).casefold() == wanted:
            return value

    return None


def lookup_in_list(
    items: List[Any],
    software: str,
) -> Optional[Any]:
    """
    Search a list of software catalogue records.
    """

    wanted = software.casefold()

    for item in items:

        if not isinstance(item, dict):
            continue

        name = (
            item.get("name")
            or item.get("software")
            or item.get("package")
            or item.get("app")
        )

        if name is None:
            continue

        if str(name).casefold() == wanted:
            return item

    return None


def find_software_entry(
    catalog: Any,
    software: str,
) -> Optional[Any]:
    """
    Find a software entry in common catalogue JSON structures.

    Examples supported:

        {
          "gmsh": [...]
        }

        {
          "software": {
            "gmsh": [...]
          }
        }

        {
          "packages": [...]
        }
    """

    containers = []  # type: List[Any]

    if isinstance(catalog, dict):

        containers.append(catalog)

        for field in (
            "software",
            "applications",
            "packages",
            "catalog",
            "entries",
        ):
            if field in catalog:
                containers.append(catalog[field])

    elif isinstance(catalog, list):

        containers.append(catalog)

    for container in containers:

        if isinstance(container, dict):

            result = lookup_in_mapping(
                container,
                software,
            )

            if result is not None:
                return result

        elif isinstance(container, list):

            result = lookup_in_list(
                container,
                software,
            )

            if result is not None:
                return result

    return None


def get_versions_for_software(
    catalog: Any,
    software: str,
) -> List[Dict[str, str]]:
    """Return normalized versions for one software package."""

    entry = find_software_entry(
        catalog,
        software,
    )

    if entry is None:
        return []

    return normalize_versions(entry)


# ======================================================================
# Jinja environment
# ======================================================================


def make_jinja_environment(
    templates_root: Path,
) -> Environment:
    """Create Jinja environment used by all application templates."""

    return Environment(
        loader=FileSystemLoader(
            str(templates_root)
        ),
        undefined=StrictUndefined,
        autoescape=False,
        keep_trailing_newline=True,
        trim_blocks=False,
        lstrip_blocks=False,
    )


# ======================================================================
# Template generation
# ======================================================================


def render_jinja_file(
    source: Path,
    destination: Path,
    environment: Environment,
    templates_root: Path,
    context: Dict[str, Any],
) -> None:
    """Render one Jinja (*.j2) template."""

    relative_source = source.relative_to(
        templates_root
    )

    template = environment.get_template(
        relative_source.as_posix()
    )

    rendered = template.render(**context)

    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    destination.write_text(
        rendered,
        encoding="utf-8",
    )

    # Preserve source permissions.
    shutil.copymode(
        source,
        destination,
    )


def copy_static_file(
    source: Path,
    destination: Path,
) -> None:
    """
    Copy one static application asset.

    Examples:
      icon.png
      icon.svg
      submit.yml.erb
      CSS
      JS
      images
    """

    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    shutil.copy2(
        source,
        destination,
    )


def generate_template_tree(
    template_dir: Path,
    output_dir: Path,
    environment: Environment,
    templates_root: Path,
    context: Dict[str, Any],
) -> None:
    """
    Recursively generate one application template.

    *.j2 files are rendered and the ".j2" extension is removed.

    Example:

        manifest.yml.j2
            -> manifest.yml

        template/script.sh.erb.j2
            -> template/script.sh.erb

    Other files are copied unchanged.
    """

    for source in sorted(
        template_dir.rglob("*")
    ):

        if source.is_dir():
            continue

        relative = source.relative_to(
            template_dir
        )

        if source.name.endswith(".j2"):

            destination_name = (
                source.name[:-3]
            )

            destination = (
                output_dir
                / relative.parent
                / destination_name
            )

            render_jinja_file(
                source=source,
                destination=destination,
                environment=environment,
                templates_root=templates_root,
                context=context,
            )

        else:

            destination = (
                output_dir
                / relative
            )

            copy_static_file(
                source,
                destination,
            )


# ======================================================================
# Application generation
# ======================================================================


def generate_application(
    app_id: str,
    app_config: Dict[str, Any],
    catalog: Any,
    eessi_version: str,
    templates_root: Path,
    output_root: Path,
    environment: Environment,
) -> bool:
    """
    Generate one Open OnDemand application.

    Returns:
        True  -> generated successfully
        False -> generation failed
    """

    app = dict(app_config)

    software = app.get("software")

    if not software:

        print(
            "ERROR: Application '{}' has no "
            "'software' setting.".format(
                app_id
            ),
            file=sys.stderr,
        )

        return False

    template_name = app.get(
        "template",
        app_id,
    )

    template_dir = (
        templates_root
        / str(template_name)
    )

    if not template_dir.is_dir():

        print(
            "ERROR: Template directory does not exist "
            "for '{}': {}".format(
                app_id,
                template_dir,
            ),
            file=sys.stderr,
        )

        return False

    # ----------------------------------------------------------
    # Find software versions in selected EESSI catalogue
    # ----------------------------------------------------------

    versions = get_versions_for_software(
        catalog=catalog,
        software=str(software),
    )

    if not versions:

        print(
            "WARNING: {} is not available in "
            "EESSI {} catalogue.".format(
                software,
                eessi_version,
            ),
            file=sys.stderr,
        )

        return False

    # ----------------------------------------------------------
    # Optional exact module pinning
    # ----------------------------------------------------------
    #
    # Example:
    #
    # module: "Paraver/4.11.4-GCC-12.3.0"
    #

    requested_module = app.get("module")

    if requested_module:

        versions = [
            item
            for item in versions
            if item["module"]
            == requested_module
        ]

        if not versions:

            print(
                "ERROR: Requested module '{}' for '{}' "
                "was not found in EESSI {}.".format(
                    requested_module,
                    app_id,
                    eessi_version,
                ),
                file=sys.stderr,
            )

            return False

    # ----------------------------------------------------------
    # Make resolved release available to Jinja
    # ----------------------------------------------------------

    app["eessi_version"] = (
        eessi_version
    )

    # ----------------------------------------------------------
    # Output directory
    # ----------------------------------------------------------

    app_output_name = (
        app.get("output_name")
        or "eessi_{}".format(app_id)
    )

    output_dir = (
        output_root
        / str(app_output_name)
    )

    # Remove old generated app completely.
    #
    # This prevents stale files such as:
    #
    #   view.html.erb
    #   obsolete icons
    #   old scripts
    #
    # from surviving regeneration.

    if output_dir.exists():

        shutil.rmtree(
            output_dir
        )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    # ----------------------------------------------------------
    # Template context
    # ----------------------------------------------------------

    context = {
        "app": app,
        "app_id": app_id,
        "software": software,
        "versions": versions,
        "eessi_version": eessi_version,
    }

    # ----------------------------------------------------------
    # Generate
    # ----------------------------------------------------------

    generate_template_tree(
        template_dir=template_dir,
        output_dir=output_dir,
        environment=environment,
        templates_root=templates_root,
        context=context,
    )

    print(
        "Generated {}: {}, EESSI {}, {} version(s)".format(
            app_output_name,
            software,
            eessi_version,
            len(versions),
        )
    )

    return True


# ======================================================================
# Command-line interface
# ======================================================================


def parse_args() -> argparse.Namespace:

    parser = argparse.ArgumentParser(
        description=(
            "Generate Open OnDemand applications "
            "from EESSI software catalogues."
        )
    )

    parser.add_argument(
        "--catalog",
        required=True,
        help=(
            "Catalogue JSON for the default EESSI "
            "release. Additional releases are loaded "
            "from eessi_catalog_<VERSION>.json."
        ),
    )

    parser.add_argument(
        "--config",
        required=True,
        help=(
            "Application configuration YAML."
        ),
    )

    parser.add_argument(
        "--templates",
        required=True,
        help=(
            "Root directory containing application "
            "templates."
        ),
    )

    parser.add_argument(
        "--output",
        required=True,
        help=(
            "Directory where generated OOD "
            "applications are written."
        ),
    )

    parser.add_argument(
        "--default-eessi-version",
        default="2025.06",
        help=(
            "Default EESSI release for applications "
            "without eessi_version "
            "(default: 2025.06)."
        ),
    )

    return parser.parse_args()


# ======================================================================
# Main
# ======================================================================


def main() -> int:

    args = parse_args()

    default_catalog_path = Path(
        args.catalog
    ).resolve()

    config_path = Path(
        args.config
    ).resolve()

    templates_root = Path(
        args.templates
    ).resolve()

    output_root = Path(
        args.output
    ).resolve()

    default_eessi_version = str(
        args.default_eessi_version
    )

    # ----------------------------------------------------------
    # Validate input paths
    # ----------------------------------------------------------

    if not default_catalog_path.is_file():

        print(
            "ERROR: Default catalogue does not exist: "
            "{}".format(
                default_catalog_path
            ),
            file=sys.stderr,
        )

        return 1

    if not config_path.is_file():

        print(
            "ERROR: Configuration does not exist: "
            "{}".format(
                config_path
            ),
            file=sys.stderr,
        )

        return 1

    if not templates_root.is_dir():

        print(
            "ERROR: Templates directory does not exist: "
            "{}".format(
                templates_root
            ),
            file=sys.stderr,
        )

        return 1

    output_root.mkdir(
        parents=True,
        exist_ok=True,
    )

    # ----------------------------------------------------------
    # Load application configuration
    # ----------------------------------------------------------

    try:

        config = load_yaml(
            config_path
        )

        apps = get_apps_from_config(
            config
        )

    except Exception as exc:

        print(
            "ERROR: Failed to load application "
            "configuration: {}".format(
                exc
            ),
            file=sys.stderr,
        )

        return 1

    # ----------------------------------------------------------
    # Load default EESSI catalogue
    # ----------------------------------------------------------

    try:

        default_catalog = load_json(
            default_catalog_path
        )

    except Exception as exc:

        print(
            "ERROR: Failed to load default EESSI "
            "catalogue: {}".format(
                exc
            ),
            file=sys.stderr,
        )

        return 1

    catalog_cache = {
        default_eessi_version:
            default_catalog
    }  # type: Dict[str, Any]

    # ----------------------------------------------------------
    # Create Jinja environment
    # ----------------------------------------------------------

    environment = (
        make_jinja_environment(
            templates_root
        )
    )

    # ----------------------------------------------------------
    # Generate enabled applications
    # ----------------------------------------------------------

    failures = []  # type: List[str]
    generated_count = 0

    for app_id, app_config in apps.items():

        if not isinstance(
            app_config,
            dict,
        ):

            print(
                "WARNING: Ignoring invalid "
                "configuration for '{}'.".format(
                    app_id
                ),
                file=sys.stderr,
            )

            continue

        # ------------------------------------------------------
        # Enabled?
        # ------------------------------------------------------

        if not app_config.get(
            "enabled",
            True,
        ):

            print(
                "Skipping disabled application: "
                "{}".format(
                    app_id
                )
            )

            continue

        # ------------------------------------------------------
        # Resolve EESSI release
        # ------------------------------------------------------

        eessi_version = str(
            app_config.get(
                "eessi_version",
                default_eessi_version,
            )
        )

        # ------------------------------------------------------
        # Optional custom catalogue
        # ------------------------------------------------------
        #
        # Example:
        #
        # paraver:
        #   catalog: /some/path/catalog.json
        #

        custom_catalog = (
            app_config.get("catalog")
        )

        try:

            if custom_catalog:

                custom_catalog_path = Path(
                    str(custom_catalog)
                ).expanduser()

                if not custom_catalog_path.is_absolute():

                    custom_catalog_path = (
                        config_path.parent
                        / custom_catalog_path
                    )

                custom_catalog_path = (
                    custom_catalog_path.resolve()
                )

                catalog = load_json(
                    custom_catalog_path
                )

            else:

                catalog = (
                    get_catalog_for_version(
                        version=eessi_version,
                        default_version=(
                            default_eessi_version
                        ),
                        default_catalog_path=(
                            default_catalog_path
                        ),
                        catalog_cache=(
                            catalog_cache
                        ),
                    )
                )

        except Exception as exc:

            print(
                "ERROR: Unable to load catalogue "
                "for '{}' "
                "(EESSI {}): {}".format(
                    app_id,
                    eessi_version,
                    exc,
                ),
                file=sys.stderr,
            )

            failures.append(
                app_id
            )

            continue

        # ------------------------------------------------------
        # Generate application
        # ------------------------------------------------------

        try:

            success = generate_application(
                app_id=app_id,
                app_config=app_config,
                catalog=catalog,
                eessi_version=eessi_version,
                templates_root=templates_root,
                output_root=output_root,
                environment=environment,
            )

        except Exception as exc:

            print(
                "ERROR: Failed generating '{}': "
                "{}".format(
                    app_id,
                    exc,
                ),
                file=sys.stderr,
            )

            failures.append(
                app_id
            )

            continue

        if success:

            generated_count += 1

        else:

            failures.append(
                app_id
            )

    # ----------------------------------------------------------
    # Summary
    # ----------------------------------------------------------

    print()

    print(
        "Generation complete: "
        "{} application(s) generated.".format(
            generated_count
        )
    )

    if failures:

        print(
            "The following enabled applications "
            "could not be generated:",
            file=sys.stderr,
        )

        for app_id in failures:

            print(
                "  - {}".format(app_id),
                file=sys.stderr,
            )

        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
