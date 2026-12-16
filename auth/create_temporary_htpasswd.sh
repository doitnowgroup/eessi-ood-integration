#!/bin/bash
# TESTING ONLY: creates local Basic-auth users for Open OnDemand.
# For production, use OIDC/LDAP/Keycloak instead of htpasswd.
# Usage: ./create_temporary_htpasswd.sh user1 [user2 ...]
# Passwords are generated randomly and printed once.
set -euo pipefail

HTPASSWD_FILE=/etc/httpd/auth/.htpasswd
[[ $# -ge 1 ]] || { echo "Usage: $0 user1 [user2 ...]"; exit 1; }

mkdir -p "$(dirname "$HTPASSWD_FILE")"
touch "$HTPASSWD_FILE"
chmod 640 "$HTPASSWD_FILE"
chown root:apache "$HTPASSWD_FILE" 2>/dev/null || true

for user in "$@"; do
  pass="$(openssl rand -base64 18)"
  htpasswd -bB "$HTPASSWD_FILE" "$user" "$pass"   # -B = bcrypt
  echo "Created $user  password: $pass"
done
