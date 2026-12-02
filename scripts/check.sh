#!/usr/bin/env bash
# Run static checks, build verification, secret scan, and automated test suite.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
export PYTHONPATH="${REPO_ROOT}/src${PYTHONPATH:+:$PYTHONPATH}"

echo "==> [1/3] Running MYXMEN production build & static integrity checks..."
python3 -m myxmen verify-build

echo "==> [2/3] Running automated unit & integration tests..."
python3 -m unittest discover -s "${REPO_ROOT}/tests" -p "test_*.py" -v

echo "==> [3/3] All static checks and automated tests passed!"
