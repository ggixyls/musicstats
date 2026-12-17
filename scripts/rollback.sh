#!/bin/bash
# Requires the previous image to be retained locally or accessible in GHCR.
set -euo pipefail
cd "$(dirname "$0")/.."
tag=${1:-$(cat .previous-image-tag)}
echo "Rolling back to $tag"
SKIP_PULL=1 bash scripts/deploy.sh "$tag"
