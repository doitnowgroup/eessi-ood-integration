#!/bin/bash
# This script installs vscode for OOD POC.
# In production environment vscode is usually available as modules.
cd /opt

sudo wget https://github.com/coder/code-server/releases/download/v4.133.0/code-server-4.133.0-linux-amd64.tar.gz

sudo tar -xzf code-server-4.133.0-linux-amd64.tar.gz

sudo mv code-server-4.133.0-linux-amd64 code-server-4.133.0

sudo chown -R root:root /opt/code-server-4.133.0
sudo chmod -R a+rX /opt/code-server-4.133.0

sudo ln -s /opt/code-server-4.133.0/bin/code-server /usr/local/bin/code-server

code-server --version
