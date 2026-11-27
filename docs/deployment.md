# Deployment on Ubuntu 24.04 LTS (WSL2)

Nginx serves the Vite build, terminates TLS, and forwards `/api/` and `/admin/` to Gunicorn. Compose runs migrations and `collectstatic` before starting Gunicorn. The Django runtime role has data and sequence access in PostgreSQL 16. The initialization service connects as the database owner to apply migrations and grant runtime access. Only Nginx publishes ports.

## Prerequisites

- Use Ubuntu 24.04 LTS in WSL2, Docker Desktop's Linux engine with WSL integration enabled for the distro, and Docker Compose v2.24.4 or later. Run the Bash commands from the repository root in Ubuntu. In each new shell, set `OMNI_STATE_DIR` to your configured state directory. The default is `$HOME/.local/share/omnirestaurant`.
- `docker info` must succeed in Ubuntu. OpenSSL is required for secret generation and the local certificate. The production images include Python and Node build tooling.
## Default endpoints

Both ports bind to `127.0.0.1` by default. HTTP port `18080` redirects to HTTPS on `18443`.

| Service | HTTPS endpoint |
| --- | --- |
| Staff workspace | [localhost:18443](https://localhost:18443/) |
| API documentation | [Swagger UI](https://localhost:18443/api/v1/docs/) |
| Admin | [Django Admin](https://localhost:18443/admin/) |
| Database health | [`/api/v1/health/`](https://localhost:18443/api/v1/health/) |

## Install a fresh stack

Run this block once for a fresh production database. The state directory holds `production.env`, the local CA, server certificates, and the fictional demo password. Keep it private and retain it across restarts.

> When reusing a production volume, retain its original `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD`. If the stack is already configured, skip to [Operate the stack](#operate-the-stack).

```bash
export OMNI_STATE_DIR="$HOME/.local/share/omnirestaurant"
bash deployment/local-tls.sh

(
  set -euo pipefail
  set -o noclobber
  umask 077
  {
    printf 'POSTGRES_DB=omni_production\nPOSTGRES_USER=omni_production\n'
    printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 32)"
    printf 'DJANGO_SECRET_KEY=%s\n' "$(openssl rand -hex 48)"
    printf 'OMNI_DB_PASSWORD=%s\n' "$(openssl rand -hex 32)"
    printf 'OMNI_TLS_CERT=%s/tls/server.crt\n' "$OMNI_STATE_DIR"
    printf 'OMNI_TLS_KEY=%s/tls/server.key\n' "$OMNI_STATE_DIR"
  } > "$OMNI_STATE_DIR/production.env"
  printf 'Omni-%s!\n' "$(openssl rand -hex 16)" > "$OMNI_STATE_DIR/demo-password"
)

bash deployment/production.sh config --quiet
bash deployment/production.sh build --pull backend nginx
bash deployment/production.sh up -d --wait --wait-timeout 120
```

Compose configures PostgreSQL, Nginx, and Gunicorn to restart with the Docker engine. Windows startup still depends on Docker Desktop. The Docker named volume `omnirestaurant-production_production_postgres` persists the database. The `static_data` volume contains the generated Django Admin and Swagger assets.

Build from a checkout on the WSL filesystem when practical. Docker can also build from the existing checkout under `/mnt/c`, where scanning an installed Windows virtual environment or `node_modules` can take longer.

### Fictional dataset and logins

Run the seed after startup. The command creates the OmniRestaurant demo and its five staff accounts once. Repeated runs preserve operational records and account passwords.

```bash
OMNI_DEMO_PASSWORD="$(cat "$OMNI_STATE_DIR/demo-password")" \
  bash deployment/production.sh run --rm --no-deps -T -e OMNI_DEMO_PASSWORD \
  init python manage.py seed_demo
```

Use the password stored in `$OMNI_STATE_DIR/demo-password` for the seeded staff accounts. The established loopback demo used the development demo password. [Staff usernames and development password](../README.md#demo-accounts)

To change an existing account password, substitute its username in the command below.

```bash
bash deployment/production.sh run --rm --no-deps init python manage.py changepassword demo.manager
```

### Trust HTTPS locally

From Ubuntu, verify the server using the deployment CA explicitly.

```bash
curl --fail --show-error --cacert "$OMNI_STATE_DIR/tls/ca.crt" \
  https://localhost:18443/api/v1/health/
```

For Chrome or Edge on Windows, copy the public CA certificate from Ubuntu and import it into the current Windows user's **Trusted Root Certification Authorities** store. Use PowerShell under your Windows account.

```powershell
$omniCa = Join-Path $env:TEMP 'OmniRestaurant-local-ca.crt'
wsl.exe -d Ubuntu-24.04 -- bash -lc 'cat "$HOME/.local/share/omnirestaurant/tls/ca.crt"' | Set-Content -Encoding ascii $omniCa
certutil.exe -user -addstore Root $omniCa
```

Confirm the certificate dialog and reopen [the workspace](https://localhost:18443/). The local CA is name-constrained to `localhost` and `127.0.0.1`. Keep `ca.key` and `server.key` in the private WSL directory. Run `bash deployment/local-tls.sh` to renew the local server certificate when it has fewer than 30 days left. After renewal, run `bash deployment/production.sh up -d --wait --force-recreate --no-deps nginx` to remount the certificate files.

The defaults bind both ports to `127.0.0.1`. For an installation with a domain and an externally issued certificate, set `OMNI_PUBLIC_HOST` to the DNS name, point `OMNI_TLS_CERT` and `OMNI_TLS_KEY` at its full chain and key, and set `OMNI_HTTP_PORT`, `OMNI_HTTPS_PORT` and `OMNI_BIND_ADDRESS` to the intended ingress. That installation requires DNS, a firewall and a certificate renewal process. Keep the demo deployment on loopback.

## Operate the stack

```bash
# Start and wait for the database, backend, proxy and one-time init.
bash deployment/production.sh up -d --wait --wait-timeout 120

# Check status and recent logs.
bash deployment/production.sh ps -a
bash deployment/production.sh logs --tail=100 db init backend nginx

# Stop services, preserving containers and volumes.
bash deployment/production.sh stop

# Restart the complete stack and wait for readiness.
bash deployment/production.sh stop
bash deployment/production.sh up -d --wait --wait-timeout 120

# Remove stack containers and networks while preserving volumes.
bash deployment/production.sh down

# Build and start an updated release after taking a backup.
bash deployment/production.sh build --pull backend nginx
bash deployment/production.sh up -d --wait --wait-timeout 120
```

Use `down` without `--volumes` to retain production and static data. The development stack in `compose.yaml` has its own project and volume.

## Back up PostgreSQL

Create a custom-format dump and check its archive catalog. Keep offline copies on a separate drive or backup service for any installation that must recover from host loss. To validate recovery, restore a dump to an empty isolated PostgreSQL 16 database using `pg_restore --exit-on-error --no-owner --no-privileges`. Run initialization against a restored database to apply migrations and rebuild runtime grants.

```bash
export OMNI_STATE_DIR="${OMNI_STATE_DIR:-$HOME/.local/share/omnirestaurant}"
umask 077
mkdir -p "$OMNI_STATE_DIR/backups"
backup=$(mktemp "$OMNI_STATE_DIR/backups/production.XXXXXXXX.dump")
bash deployment/production.sh exec -T db sh -ec \
  'pg_dump --format=custom --username="$POSTGRES_USER" --dbname="$POSTGRES_DB"' > "$backup" &&
  bash deployment/production.sh exec -T db pg_restore --list < "$backup" > /dev/null &&
  printf 'Validated backup archive: %s\n' "$backup"
```

## Verify a deployment

```bash
bash deployment/production.sh exec -T backend python manage.py check --deploy --fail-level WARNING
bash deployment/production.sh run --rm --no-deps -T init python manage.py migrate --check
bash deployment/production.sh run --rm --no-deps -T init \
  python manage.py spectacular --validate --fail-on-warn --file /tmp/omni-schema.yaml
```

The frontend image build runs lint, TypeScript and Vite. The Django regression suite uses a dedicated test database. Run the browser workflow against a separate Compose project and isolated database since it writes fictional service records. Set `OMNI_BROWSER_URL`, `OMNI_BROWSER_CHANNEL` and `OMNI_DEMO_PASSWORD` for that instance before running `npm run test:e2e` from `frontend/`.

## Production security

Django disables debug mode, restricts allowed hosts and cross-origin access, and marks session and CSRF cookies Secure. Production settings enable HSTS. Nginx terminates HTTPS and forwards the scheme to Django. Rotate the Django signing secret when needed and expect existing login sessions and JWTs to require reauthentication.

## References

- [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)
- [Docker Compose in production](https://docs.docker.com/compose/how-tos/production/)
- [Microsoft WSL networking](https://learn.microsoft.com/en-us/windows/wsl/networking)
