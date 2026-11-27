# Production deployment on Ubuntu 24.04 LTS in WSL2

The production stack serves the Vite build through Nginx. Nginx terminates TLS and forwards `/api/` and `/admin/` to Gunicorn. PostgreSQL 16 and Gunicorn have no published ports. Compose runs migrations and `collectstatic` before starting the backend. The Django runtime database role has row and sequence access. Database ownership and schema changes stay with the initialization service.

## Prerequisites

- Use Ubuntu 24.04 LTS in WSL2, Docker Desktop's Linux engine with WSL integration enabled for the distro, and Docker Compose v2.24.4 or later. Run the Bash commands from the repository root in Ubuntu.
- `docker info` must succeed in Ubuntu. OpenSSL is required for secret generation and the local certificate. The production images include Python and Node build tooling.
- The default endpoints are [the staff workspace](https://localhost:18443/), [API documentation](https://localhost:18443/api/v1/docs/), [Django Admin](https://localhost:18443/admin/) and [health](https://localhost:18443/api/v1/health/). The HTTP port `18080` redirects to HTTPS.

## Install a fresh stack

Run this block once for a fresh production database. If the production volume already exists, retain its original `POSTGRES_DB`, `POSTGRES_USER` and `POSTGRES_PASSWORD` when preparing the new environment file. Keep the corresponding WSL state directory with its database credentials and CA for future restarts.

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
  printf '%s\n' 'OmniDemo2026!' > "$OMNI_STATE_DIR/demo-password"
)

bash deployment/production.sh config --quiet
bash deployment/production.sh build --pull backend nginx
bash deployment/production.sh up -d --wait --wait-timeout 120
```

The example enables automatic startup of PostgreSQL, Nginx and Gunicorn when the Docker engine comes up. Windows startup still depends on Docker Desktop. The Docker named volume `omnirestaurant-production_production_postgres` persists the database. The `static_data` volume contains the generated Django Admin and Swagger assets.

Build from a checkout on the WSL filesystem when practical. Docker can also build from the existing checkout under `/mnt/c`, where scanning an installed Windows virtual environment or `node_modules` can take longer.

### Fictional dataset and logins

Run the seed after startup. The command creates the OmniRestaurant demo and its five staff accounts once. Repeated runs preserve operational records and account passwords.

```bash
OMNI_DEMO_PASSWORD="$(cat "$OMNI_STATE_DIR/demo-password")" \
  bash deployment/production.sh run --rm --no-deps -T -e OMNI_DEMO_PASSWORD \
  init python manage.py seed_demo
```

Sign in as `demo.host`, `demo.waiter`, `demo.kitchen`, `demo.cashier` or `demo.manager` using `OmniDemo2026!` in this loopback demo. The password is stored in `$OMNI_STATE_DIR/demo-password` for seeding. To change an existing account password, run `bash deployment/production.sh run --rm --no-deps init python manage.py changepassword demo.manager`, substituting the intended username.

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

Confirm the certificate dialog and reopen [the workspace](https://localhost:18443/). The CA is constrained to localhost and `127.0.0.1`. Keep `ca.key` and `server.key` in the private WSL directory. Renew the local server certificate with `bash deployment/local-tls.sh`, then run `bash deployment/production.sh up -d --wait --force-recreate --no-deps nginx` to remount the certificate files.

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

## November 27, 2026 cutover

The previous production deployment used a Cloudflare quick tunnel that failed to register. The new loopback deployment uses Nginx TLS and the existing production PostgreSQL volume. The separate development container and volume were preserved. Pre-cutover custom-format dumps for both databases are in `$HOME/.local/share/omnirestaurant/backups/20261127T122013Z`. Both dumps were restored into isolated PostgreSQL 16 databases to verify recovery.

The production environment, local certificate files and demo password file are stored under `$HOME/.local/share/omnirestaurant` in Ubuntu. The previous `.env.production` was archived as `legacy-production.env` in that private directory. Rotating the Django signing secret at cutover invalidated existing login sessions and JWTs. See [TASK.md](../TASK.md#production-verification--november-27-2026) for checks and results.

## References

- [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)
- [Docker Compose in production](https://docs.docker.com/compose/how-tos/production/)
- [Microsoft WSL networking](https://learn.microsoft.com/en-us/windows/wsl/networking)
