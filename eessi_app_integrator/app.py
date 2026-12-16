
import json
import os
import re
from pathlib import Path

from flask import (
    Flask,
    abort,
    jsonify,
    render_template,
    request,
)

app = Flask(__name__)

CATALOGUE_DIR = Path(
    os.environ.get(
        "EESSI_CATALOG_DIR",
        "/var/lib/eessi-integrator/catalogues",
    )
)

RELEASE_RE = re.compile(r"^\d{4}\.\d{2}$")


def load_catalogue(release):
    if not RELEASE_RE.fullmatch(release):
        abort(400, "Invalid EESSI release")

    path = CATALOGUE_DIR / f"{release}.json"

    if not path.is_file():
        abort(404, "Catalogue is not available")

    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/releases")
def releases():
    items = sorted(
        path.stem
        for path in CATALOGUE_DIR.glob("*.json")
        if RELEASE_RE.fullmatch(path.stem)
    )
    return jsonify({"releases": items})


@app.get("/api/software")
def software():
    release = request.args.get(
        "release", "2025.06"
    )
    query = request.args.get(
        "q", ""
    ).strip().lower()

    catalogue = load_catalogue(release)

    items = []

    for name, details in catalogue.get(
        "software", {}
    ).items():
        if query not in name.lower():
            continue

        items.append({
            "name": name,
            "versions": details.get(
                "versions", []
            ),
        })

    items.sort(key=lambda x: x["name"].lower())

    return jsonify({
        "release": release,
        "software": items,
    })


@app.get("/api/software/<name>")
def software_details(name):
    release = request.args.get(
        "release", "2025.06"
    )

    catalogue = load_catalogue(release)
    software = catalogue.get("software", {})

    if name not in software:
        abort(404, "Software not found")

    return jsonify({
        "name": name,
        "release": release,
        **software[name],
    })

