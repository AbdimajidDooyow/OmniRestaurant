#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
state_dir=${OMNI_STATE_DIR:-$HOME/.local/share/omnirestaurant}
exec docker compose --project-directory "$repo" \
  --file "$repo/compose.production.yaml" --env-file "$state_dir/production.env" "$@"
