#!/bin/sh
# Sourced by the other scripts: where things are on the SBC.
# shellcheck disable=SC2034
PLUGIN_DIR="${OC_PLUGIN_DIR:-$PLUGIN_DIR}"
PYTHON="$(command -v python3 || echo /usr/bin/python3)"
export PYTHONDONTWRITEBYTECODE=1
if ( : < /dev/tty > /dev/tty ) 2>/dev/null; then TTY=1; else TTY=0; fi
# oc-plugin shows the output of the scripts only at the end: what must be seen now goes to the terminal
say() { if [ "$TTY" = 1 ]; then printf '%s\n' "$*" > /dev/tty; [ ! -t 1 ] || return 0; fi; printf '%s\n' "$*"; }
# a command for the printer: what it answers is said too
printer() { SAID="$("$PYTHON" -I "$PLUGIN_DIR/app/display_manager.py" "$1" 2>&1)"; RC=$?; [ -z "$SAID" ] || say "$SAID"; return $RC; }
