# Security Policy

## Reporting a vulnerability

Please do **not** open a public GitHub issue for security problems.

Report them privately to **ood@doitnowgroup.com**, or use GitHub's
"Report a vulnerability" button on the Security tab of this repository.

Please include a description of the issue, the steps to reproduce it and the
affected files or versions. We aim to respond within 5 working days.

## Scope and deployment notes

This repository contains deployment code for Open OnDemand test and
development environments. Before using it in production, review:

- `auth/create_temporary_htpasswd.sh`: local Basic-auth users, for testing only.
  Use OIDC, LDAP or Keycloak in production.
- The Ansible playbooks, which assume a dedicated test host.
