#!/usr/bin/env bash
set -euo pipefail
umask 077

state_dir=${OMNI_STATE_DIR:-$HOME/.local/share/omnirestaurant}
tls_dir=$state_dir/tls
install -d -m 700 "$state_dir" "$tls_dir"

if [[ ! -f "$tls_dir/ca.crt" && ! -f "$tls_dir/ca.key" ]]; then
  openssl req -x509 -newkey rsa:3072 -noenc -sha256 -days 1825 \
    -subj '/CN=OmniRestaurant Local CA' \
    -addext 'basicConstraints=critical,CA:TRUE,pathlen:0' \
    -addext 'keyUsage=critical,keyCertSign,cRLSign' \
    -addext 'nameConstraints=critical,permitted;DNS:localhost,permitted;IP:127.0.0.1/255.255.255.255' \
    -keyout "$tls_dir/ca.key" -out "$tls_dir/ca.crt"
fi

if [[ ! -s "$tls_dir/ca.crt" || ! -s "$tls_dir/ca.key" ]]; then
  printf 'Restore both local CA files in %s before issuing a certificate.\n' "$tls_dir" >&2
  exit 1
fi

if [[ -s "$tls_dir/server.key" && -s "$tls_dir/server.crt" ]] \
  && openssl x509 -checkend 2592000 -noout -in "$tls_dir/server.crt" >/dev/null; then
  printf 'The local certificate is valid for at least 30 more days. CA: %s/ca.crt\n' "$tls_dir"
  exit
fi

work_dir=$(mktemp -d "$tls_dir/.issue.XXXXXX")
trap 'rm -rf -- "$work_dir"' EXIT
openssl req -new -newkey rsa:2048 -noenc -sha256 -subj '/CN=localhost' \
  -keyout "$work_dir/server.key" -out "$work_dir/server.csr"
openssl x509 -req -sha256 -days 365 -in "$work_dir/server.csr" \
  -CA "$tls_dir/ca.crt" -CAkey "$tls_dir/ca.key" -set_serial "0x$(openssl rand -hex 16)" \
  -out "$work_dir/server.crt" -extfile /dev/stdin <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,IP:127.0.0.1
EOF
openssl verify -purpose sslserver -verify_hostname localhost \
  -CAfile "$tls_dir/ca.crt" "$work_dir/server.crt"
mv -- "$work_dir/server.key" "$work_dir/server.crt" "$tls_dir/"
printf 'TLS certificate prepared. CA: %s/ca.crt\n' "$tls_dir"
