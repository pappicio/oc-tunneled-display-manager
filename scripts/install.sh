#!/bin/sh
# OC Tunneled Display Manager - run by oc-plugin on the SBC.   install.sh [--update]
set -eu
PLUGIN_DIR="$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)"
# shellcheck source=/dev/null
. "$PLUGIN_DIR/scripts/env.sh"
[ ! -d /usr/data/opencreator ] || { say "ERROR: this is the printer, and this plugin is for the SBC."; exit 1; }
[ "$(id -u)" != 0 ] || { say "ERROR: log in as the normal user (for example pi), not as root."; exit 1; }
"$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 9))' || { say "ERROR: Python 3.9 or newer is needed."; exit 1; }
# one Display Manager is enough: stop if the printer has its own
sh "$PLUGIN_DIR/scripts/oc-side.sh" only display-manager "Display Manager" 0 "${1:-}"

say "[1/3] The printer and the SBC: API Server, Mode Monitor"
sh "$PLUGIN_DIR/scripts/oc-peer.sh" sbc "${1:-}" || true
# The macros SCREEN_ of the SBC come with the Mode Monitor, those of the printer with its API Server
say "[2/3] The macros SCREEN_ in the Klipper of the printer"
if printer on; then
    say "[3/3] The screens, downloaded by the printer if they are missing (with 256 MB of memory it asks for HelixScreen)"
    [ "$TTY" = 0 ] || "$PYTHON" -I "$PLUGIN_DIR/app/display_manager.py" get > /dev/tty 2>&1 || true
    [ "$TTY" = 1 ] || printer get || true
else
    say "WARNING: not done now. The service tries again by itself as soon as the printer can."
fi
say "Done. Switch with the macros SCREEN_HAPPY, SCREEN_GRUMPY, SCREEN_HELIX or with the buttons of the dashboards."
