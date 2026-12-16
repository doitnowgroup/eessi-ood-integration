# EESSI GUI Integration into Open OnDemand

The logic behind the EESSI GUI integration into OOD:

<img width="977" height="528" alt="Screenshot from 2026-10-06 19-33-08" src="https://github.com/user-attachments/assets/5da8ca36-56a6-430b-8b71-19a8e468c8ef" />

```
EESSI Catalogue
      │
      ▼
eessi_catalog.py
      │
      ▼
eessi_catalog.json
      │
      ├──────────────► eessi_ood_apps.yml   (what we support)
      │
      └──────────────► OOD Templates        (how apps run)
                              │
                              ▼
                      generate_apps.py
                              │
                              ▼
                       generated_apps/
                              │
                        (via Ansible)
                              ▼
                 /var/www/ood/apps/sys/
                              │
                              ▼
              Open OnDemand Dashboard / AppVerse

```
1. The integration starts with the EESSI software catalogue, which tells us what software, versions and modules are available. 
2. Then eessi_catalog.py script reads that information from EESSI Catalogue and converts it into a simple, normalized local EESSI catalogue (eessi_catalogue.json) that gives us a consistent format that is much easier to use when we generate Open OnDemand applications.
3. Next, eessi_ood_apps.yml acts as the curated policy layer. Here, we define which EESSI applications we actually want to expose in Open OnDemand, for example JupyterLab or ParaView, instead of automatically exposing every application available in EESSI.
4. OOD templates define how each type of application should run. For example, Jupyter uses a web-based template, while other applications such as ParaView use a VNC (Virtual Network Computing) or desktop template.
5. Next, generate_apps.py script takes the local EESSI catalogue, the list of supported applications, and the appropriate OOD templates and generates complete Open OnDemand applications.
6. Then, Ansible takes these generated applications and deploys them into the standard Open OnDemand system application directory, keeping the deployment automated, repeatable and quite fast. After that, the applications will appear in the Open OnDemand Dashboard / AppVerse catalogue, where users can select an EESSI application and launch it.

## Requirements

- Rocky Linux / RHEL 9 (tested), with root access
- Open OnDemand 4.2
- EESSI available through CVMFS (`/cvmfs/software.eessi.io`)
- Ansible, Python 3

## Quick start

```bash
git clone https://github.com/doitnowgroup/eessi-ood-integration.git
cd eessi-ood-integration

# 1. Set your cluster name, host name and versions
vi ansible_scripts/ansible/vars/cluster_variables.yml

# 2. Install Open OnDemand and deploy the EESSI apps
#    (the playbook also builds the EESSI catalogue in eessi_integration/cache/)
cd ansible_scripts
ansible-playbook install_ondemand.yml
```

> **Note:** this repository is aimed at test and development installs.
> `auth/create_temporary_htpasswd.sh` creates local Basic-auth users for testing only.
> Use OIDC, LDAP or Keycloak for production. See [SECURITY.md](SECURITY.md).

Repository structure:
```
~/eessi-ood-integration/
│
├── eessi_integration/
│   │
│   ├── eessi_catalog.py
│   ├── generate_apps.py
│   ├── config/
│   │   └── eessi_ood_apps.yml
│   ├── cache/
│   │   └── eessi_catalog.json
│   │
│   └── templates/
│       │
│       ├── common/
│       │   └── eessi_runtime.sh.j2
│       │
│       ├── jupyter/
│       │   ├── manifest.yml.j2
│       │   ├── form.yml.j2
│       │   ├── submit.yml.erb
│       │   ├── view.html.erb
│       │   └── template/
│       │       ├── before.sh.erb.j2
│       │       ├── script.sh.erb.j2
│       │       └── after.sh
│       │
│       └── ...
│
├── generated_apps/
│   │
│   ├── eessi_jupyter/
│   │   ├── manifest.yml
│   │   ├── form.yml
│   │   ├── submit.yml.erb
│   │   ├── view.html.erb
│   │   └── template/
│   │       ├── before.sh.erb
│   │       ├── script.sh.erb
│   │       └── after.sh
│   │
│   └── ...
│
├── ansible_scripts/
│   ├── install_ondemand.yml
│   ├── inventory.ini
│   └── ansible/
│       ├── vars/
│       │   └── cluster_variables.yml
│       ├── tasks/
│       │   ├── check_eessi.yml
│       │   ├── install_eessi_apps.yml
│       │   └── ...
│       └── files/
│           └── ...
│
├── README.md
└── .gitignore
```

To create local EESSI catalog, run these commands:

```
cd ~/eessi-ood-integration
python3 eessi_integration/eessi_catalog.py \
  --eessi-version 2025.06 \
  --output eessi_integration/cache/eessi_catalog.json
```

To generate OOD applications, run these commands:

```
cd ~/eessi-ood-integration
python3 eessi_integration/generate_apps.py \
  --catalog eessi_integration/cache/eessi_catalog.json \
  --config eessi_integration/config/eessi_ood_apps.yml \
  --templates eessi_integration/templates \
  --output generated_apps
```

To deploy OOD applications, run these commands:

```
cd ~/eessi-ood-integration
ansible-playbook \
  -i ansible_scripts/inventory.ini \
  ansible_scripts/install_ondemand.yml
```

To restart the user's PUN, run this command (replace <username> with the user name):

```
/opt/ood/nginx_stage/sbin/nginx_stage \
  nginx_clean \
  -u <username>
```

## Security & Network Isolation Notes

- **No Root Services or Open Daemon Ports:** EESSI module discovery uses static JSON metadata (`eessi_api_metadata_software.json` refreshed via an unprivileged `apache` cron job) and EESSI's pre-built CVMFS Lmod cache.
- **Single-User Web Applications (MLflow, TensorBoard, Bokeh):** Unlike JupyterLab and RStudio Server (which enforce per-session tokens/passwords), upstream MLflow and TensorBoard do not provide built-in per-session authentication behind Open OnDemand's `/node/<host>/<port>/` reverse proxy.
  - On **single-node `systemd` deployments**, set `OOD_APP_BIND_HOST="127.0.0.1"` in `/etc/default/eessi-ood` so only the local Apache reverse proxy can reach the port.
  - On **multi-node Slurm clusters**, leave `OOD_APP_BIND_HOST` unset (so the app binds to the compute node interface `${host}`) and configure host firewall rules (`iptables`/`nftables`/`firewalld`) on compute nodes to restrict ephemeral web-app ports exclusively to the Open OnDemand web node(s).

## License

This project is licensed under the [MIT License](LICENSE).
Copyright (c) 2026 Do IT Now. The same licence as Open OnDemand.

### Third-party components

Some files come from other projects and keep their original licences:

- Jupyter and RStudio interactive app templates (`LICENSE.txt` in those folders):
  MIT License, Copyright (c) 2016-2018 Ohio Supercomputer Center.
- `ansible_scripts/ansible/files/vscode/`: GNU GPL v3, from OSC's
  [bc_osc_codeserver](https://github.com/OSC/bc_osc_codeserver).
