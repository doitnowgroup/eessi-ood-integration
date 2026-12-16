#!/bin/bash
# This script will create necessary file for configuring module browser app and a test module
sudo apt install lmod
sudo mkdir -p /opt/modulefiles/test
sudo tee /opt/modulefiles/test/1.0.lua >/dev/null <<'EOF'
help([[
Test module for Open OnDemand Module Browser
]])

whatis("Name: test")
whatis("Version: 1.0")
whatis("Description: Open OnDemand test module")

setenv("TEST_MODULE", "hello")
EOF

export MODULEPATH=/opt/modulefiles:/usr/share/lmod/lmod/modulefiles
sudo tee /etc/profile.d/modulepath.sh >/dev/null <<'EOF'
export MODULEPATH=/opt/modulefiles:/usr/share/lmod/lmod/modulefiles
EOF
sudo chmod 644 /etc/profile.d/modulepath.sh

tmp="$(mktemp)"
"$LMOD_DIR/spider" -o spider-json "$MODULEPATH" > "$tmp"
mkdir -p /ondemand/mod_file_dir
mv "$tmp" /ondemand/mod_file_dir/${CLUSTER_NAME:-ood_eessi_test}.json
chmod 644 /ondemand/mod_file_dir/${CLUSTER_NAME:-ood_eessi_test}.json

