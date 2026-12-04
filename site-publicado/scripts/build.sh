#!/usr/bin/env bash
set -euo pipefail
project_root=$(cd "$(dirname "$0")/.." && pwd)
rm -rf "$project_root/dist"
node "$project_root/scripts/build.mjs"
