# EESSI App Integrator

Open OnDemand Passenger app for browsing the EESSI software catalogue and
preparing Open OnDemand app integrations. **Work in progress.**

## Install (on the OOD host)

    cd /var/www/ood/apps/sys/eessi_app_integrator   # or ~/ondemand/dev/ for a sandbox app
    python3.11 -m venv .venv
    .venv/bin/pip install -r requirements.txt

The app reads catalogues from `EESSI_CATALOG_DIR`
(default: `/var/lib/eessi-integrator/catalogues/<release>.json`).
Generate them with `eessi_integration/eessi_catalog.py`.
