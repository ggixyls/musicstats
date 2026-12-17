#!/bin/bash
# Runs on Ubuntu, not the build machine. Passwords remain in .env.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
tag=${1:?git commit SHA required}
[[ "$tag" =~ ^[0-9a-f]{40,64}$ ]] || { echo "Invalid image tag" >&2; exit 2; }
test -f .env
chmod 600 .env
old=$(sed -n 's/^IMAGE_TAG=//p' .env | tail -n 1)
export IMAGE_TAG="$tag"
compose=(docker compose -f compose.deploy.yml)
"${compose[@]}" config --quiet
if [[ "${SKIP_PULL:-0}" != 1 ]]; then
    "${compose[@]}" pull
fi
if ! "${compose[@]}" up -d --no-build --pull never --wait --wait-timeout 240 ||
   ! curl --fail --silent --show-error --retry 5 --retry-connrefused http://127.0.0.1:8000/health; then
    echo "Deployment failed. Container logs:" >&2
    "${compose[@]}" ps >&2 || true
    "${compose[@]}" logs --tail=40 api prometheus grafana backup >&2 || true
    if [[ "$old" =~ ^[0-9a-f]{40,64}$ && "$old" != "$tag" ]]; then
        echo "Attempting recovery to previous known tag $old" >&2
        IMAGE_TAG="$old" "${compose[@]}" up -d --no-build --pull never --wait || true
    fi
    exit 1
fi
if [[ "$old" =~ ^[0-9a-f]{40,64}$ && "$old" != "$tag" ]]; then
    printf '%s\n' "$old" > .previous-image-tag
fi
temp=$(mktemp .env.XXXXXX)
awk -v tag="$tag" 'BEGIN{found=0} /^IMAGE_TAG=/{if(!found) print "IMAGE_TAG=" tag; found=1; next} {print} END{if(!found) print "IMAGE_TAG=" tag}' .env > "$temp"
mv "$temp" .env
echo "Deployed image tag: $tag"
"${compose[@]}" ps
