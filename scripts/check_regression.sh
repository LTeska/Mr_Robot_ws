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
seen=" "
args=("$@")
while (($#)); do
    option="$1"
    shift
    if [[ ( "$option" != --robotics && "$option" != --tools && "$option" != --art02 && "$option" != --mechanical-policy-inputs ) || "$seen" == *" $option "* ]]; then
        printf 'Usage: %s [--robotics --tools --mechanical-policy-inputs DIR] [--tools] [--art02]\n' "$0" >&2
        exit 2
    fi
    seen+="$option "
    if [[ "$option" == --mechanical-policy-inputs ]]; then
        if (($# == 0)) || [[ "$1" == --* || -z "$1" ]]; then
            printf 'FAIL: --mechanical-policy-inputs requires a directory\n' >&2
            exit 2
        fi
        shift
    fi
done
exec "$shared" -I scripts/run_regression.py --shared "$shared" --mechanical "$mechanical" --art "$art" "${args[@]}"
