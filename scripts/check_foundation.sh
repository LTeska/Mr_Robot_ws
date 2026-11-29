#!/usr/bin/env bash
# Run from anywhere using the explicitly selected isolated Python interpreter.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python_bin="${PYTHON:-python3}"
(cd docs && sha256sum --check --quiet MANIFEST.sha256)
"$python_bin" docs/interfaces/validate_contracts.py
"$python_bin" -m pytest -q
"$python_bin" -m ruff check src/mr_robot_interfaces tests
