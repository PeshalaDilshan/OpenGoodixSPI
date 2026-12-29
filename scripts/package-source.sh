#!/usr/bin/env bash
set -euo pipefail

usage() {
    echo "Usage: $0 <version-tag> (for example: v0.3.1)" >&2
    exit 2
}

[[ $# -eq 1 ]] || usage
tag="$1"

if ! git rev-parse --verify --quiet "refs/tags/${tag}^{commit}" >/dev/null; then
    echo "Error: tag '${tag}' does not exist locally." >&2
    exit 1
fi

if [[ -n "$(git status --porcelain)" ]]; then
    echo "Error: working tree must be clean before packaging." >&2
    exit 1
fi

project="OpenGoodixSPI"
archive_base="${project}-${tag}"
mkdir -p dist
archive="dist/${archive_base}.tar.gz"

# Explicit allowlist: vendor binaries and archived research are not shipped.
git archive \
    --format=tar.gz \
    --prefix="${archive_base}/" \
    "${tag}" \
    README.md CHANGELOG.md LICENSE CONTRIBUTING.md CODE_OF_CONDUCT.md \
    SECURITY.md SUPPORT.md CITATION.cff .editorconfig .gitignore Makefile \
    driver docs tests tools scripts .github \
    > "${archive}"

if tar -tzf "${archive}" | grep -Eiq 'FingerPrint_driver_1\.1\.124\.12|(^|/)([^/]+\.(dll|exe|cat|sys|bin))$'; then
    rm -f "${archive}"
    echo "Error: archive contains a vendor binary or firmware artifact." >&2
    exit 1
fi

(
    cd dist
    sha256sum "${archive_base}.tar.gz" > "${archive_base}.tar.gz.sha256"
)

echo "Created ${archive}"
echo "Created dist/${archive_base}.tar.gz.sha256"
