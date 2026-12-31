#!/bin/sh
# Syncs this BariStore fork with upstream barismd/BariStore using the
# conflict-free Cellular Refresh overlay, runs tests, and rebuilds
# baristore-cellular.tar.gz.
#
# Usage:
#   ./scripts/sync_cellular.sh [upstream-ref] [fork-repo]
# Example:
#   ./scripts/sync_cellular.sh main poemduem/BariStore

set -eu

UPSTREAM_REF="${1:-main}"
FORK_REPO="${2:-}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ -n "$(git status --porcelain)" ]; then
  echo "Working tree has uncommitted changes. Commit or stash them first." >&2
  exit 1
fi

git remote add upstream https://github.com/barismd/BariStore.git 2>/dev/null || \
  git remote set-url upstream https://github.com/barismd/BariStore.git

echo "Fetching upstream ($UPSTREAM_REF)..."
git fetch --no-tags upstream "$UPSTREAM_REF"

BEFORE_VER="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' baristore/__init__.py)"
UPSTREAM_VER="$(git show FETCH_HEAD:baristore/__init__.py | sed -n 's/^VERSION = "\(.*\)"/\1/p')"
UPSTREAM_SHORT="$(git rev-parse --short FETCH_HEAD)"

if git merge-base --is-ancestor FETCH_HEAD HEAD; then
  echo "Already up to date with upstream ($UPSTREAM_SHORT)."
else
  echo "Merging upstream $UPSTREAM_VER ($UPSTREAM_SHORT)..."
  git merge --no-commit --no-ff -s ort -X theirs FETCH_HEAD || true

  for path in $(git diff --name-only --diff-filter=U); do
    case "$path" in
      .github/workflows/*)
        git rm -f "$path"
        ;;
      *)
        git checkout FETCH_HEAD -- "$path" 2>/dev/null || git rm -f "$path"
        ;;
    esac
  done

  git checkout FETCH_HEAD -- \
    baristore/__init__.py \
    baristore/app.py \
    baristore/state.py \
    baristore/page/core.js \
    baristore/page/options.js \
    baristore/page/index.html \
    baristore/lang/

  git checkout HEAD -- \
    baristore/cellular.py \
    baristore/page/cellular.js \
    scripts/apply_cellular_hooks.py \
    scripts/sync_cellular.sh \
    tests/test_cellular.py \
    .github/workflows/sync-cellular.yml

  python3 scripts/apply_cellular_hooks.py "$BEFORE_VER" "$UPSTREAM_VER" "$FORK_REPO"

  git add -A
  git commit -m "Sync upstream BariStore ${UPSTREAM_VER} (${UPSTREAM_SHORT}) with Cellular Refresh"
fi

echo "Running verification..."
python3 -I tests/test_cellular.py
python3 -I tests/test_lang.py Catalogs
python3 -I tests/test_lang.py Website
if python3 -c "import cryptography" 2>/dev/null; then
  for t in tests/test_*.py; do python3 -I "$t"; done
else
  python3 -m py_compile baristore/__init__.py baristore/state.py baristore/cellular.py baristore/app.py
fi

echo "Packaging baristore-cellular.tar.gz..."
COPYFILE_DISABLE=1 tar --exclude='__pycache__' --exclude='*.pyc' -czf baristore-cellular.tar.gz baristore
ls -lh baristore-cellular.tar.gz
echo "Done."
