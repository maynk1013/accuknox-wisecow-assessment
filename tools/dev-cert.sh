#!/usr/bin/env bash
set -euo pipefail
output="${1:?usage: bash tools/dev-cert.sh OUTPUT_DIR}"
umask 077
mkdir -p "$output"
openssl req -x509 -newkey rsa:2048 -sha256 -days 2 -nodes \
  -keyout "$output/tls.key" -out "$output/tls.crt" \
  -subj /CN=localhost -addext 'subjectAltName=DNS:localhost,IP:127.0.0.1'
