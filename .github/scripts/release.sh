#!/usr/bin/env bash
# Param:
#   $1             commit whose tests passed
#   GITHUB_OUTPUT  file that receives publish=true and version=X.Y.Z, or publish=false
# Exit codes: 0 the answer is written, 1 the commit is tagged stable but has no tag vX.Y.Z
set -euo pipefail

commit="${1:?the commit whose tests passed is missing}"

stable="$(git tag --list stable)"
if [[ -n "$stable" ]]; then
  stable="$(git rev-parse --verify 'refs/tags/stable^{commit}')"
fi
if [[ "$stable" != "$commit" ]]; then
  echo "$commit is no release, nothing to publish."
  echo "publish=false" >>"$GITHUB_OUTPUT"
  exit 0
fi

versions="$(git tag --sort=-version:refname --points-at "$commit" | sed -nE 's/^v([0-9]+\.[0-9]+\.[0-9]+)$/\1/p')"
if [[ -z "$versions" ]]; then
  echo "$commit is tagged stable but has no version tag vX.Y.Z: refusing to publish." >&2
  exit 1
fi
version="${versions%%$'\n'*}"
echo "Publishing $version."
printf 'publish=true\nversion=%s\n' "$version" >>"$GITHUB_OUTPUT"
