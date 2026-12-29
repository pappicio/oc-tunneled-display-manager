#!/bin/sh
# Removes only what this plugin has put on the printer: its macros SCREEN_. The screen that is on stays on, no screen is deleted.
set -u
PLUGIN_DIR="$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)"
# shellcheck source=/dev/null
. "$PLUGIN_DIR/scripts/env.sh"
printer off || say "The printer was not reached: its macros SCREEN_ stay, and still work."
exit 0
