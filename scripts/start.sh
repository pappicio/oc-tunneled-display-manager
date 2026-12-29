#!/bin/sh
# OC Tunneled Display Manager - loader of the service (Python, standard library)
set -eu
PLUGIN_DIR="$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)"
# shellcheck source=/dev/null
. "$PLUGIN_DIR/scripts/env.sh"
exec "$PYTHON" -I "$PLUGIN_DIR/app/display_manager.py"
