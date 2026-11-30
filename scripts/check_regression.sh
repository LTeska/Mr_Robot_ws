#!/usr/bin/env bash
# DOC-006 offline regression only. No package installation or simulator launch.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
shared="$HOME/.venvs/mr_robot_develop/bin/python"
mechanical="$HOME/.venvs/mr_robot_mechanical/bin/python"
art="$HOME/.venvs/mr_robot_art/bin/python"
for interpreter in "$shared" "$mechanical" "$art"; do
    if [[ ! -x "$interpreter" ]]; then
        printf 'FAIL: approved interpreter missing: %s\n' "$interpreter" >&2
        exit 1
    fi
done
if [[ $# -gt 1 || ( $# -eq 1 && "$1" != --robotics ) ]]; then
    printf 'Usage: %s [--robotics]\n' "$0" >&2
    exit 2
fi
exec "$shared" -I scripts/run_regression.py --shared "$shared" --mechanical "$mechanical" --art "$art" "$@"
