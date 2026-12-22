#!/bin/sh
# Syncs this BariStore fork with upstream barismd/BariStore while preserving
# Cellular Refresh, runs available tests, and rebuilds baristore-cellular.tar.gz.
#
# Usage:
#   ./scripts/sync_cellular.sh [upstream-ref] [fork-repo]
# Example:
#   ./scripts/sync_cellular.sh main myuser/BariStore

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
  set +e
  git merge --no-commit --no-ff FETCH_HEAD
  MERGE_EXIT=$?
  set -e

  if [ "$MERGE_EXIT" -ne 0 ]; then
    CONFLICTS="$(git diff --name-only --diff-filter=U)"
    if [ "$CONFLICTS" = "baristore/__init__.py" ]; then
      git checkout --theirs baristore/__init__.py
      git add baristore/__init__.py
      MERGE_EXIT=0
    else
      echo "Merge conflicts require manual resolution in:" >&2
      echo "$CONFLICTS" >&2
      exit 1
    fi
  fi

  python3 - "$BEFORE_VER" "$UPSTREAM_VER" "$FORK_REPO" <<'PY'
import re, sys

before, upstream, repo = sys.argv[1], sys.argv[2], sys.argv[3]

def ver_key(v):
    m = re.match(r"(\d+)\.(\d+)\.(\d+)(?:-[a-z]+\.?(\d+))?$", v.strip())
    if not m:
        return (0, 0, 0, (0, 0))
    a, b, c, pre = m.groups()
    return (int(a), int(b), int(c), (0, int(pre)) if pre else (1, 0))

target = upstream or before
if ver_key(target) <= ver_key(before):
    m = re.match(r"(\d+)\.(\d+)\.(\d+)", before)
    if m:
        a, b, c = map(int, m.groups())
        target = f"{a}.{b}.{c + 1}"

path = "baristore/__init__.py"
with open(path, encoding="utf-8") as f:
    src = f.read()
src = re.sub(r'^VERSION = "[^"]+"', f'VERSION = "{target}"', src, count=1, flags=re.M)
if repo:
    src = re.sub(r'^REPOSITORY = "[^"]+"', f'REPOSITORY = "{repo}"', src, count=1, flags=re.M)
with open(path, "w", encoding="utf-8") as f:
    f.write(src)
print(f"Updated VERSION={target}" + (f", REPOSITORY={repo}" if repo else ""))
PY

  git add baristore/__init__.py
  git commit -m "Sync upstream BariStore ${UPSTREAM_VER} (${UPSTREAM_SHORT}) with Cellular Refresh"
fi

echo "Running verification..."
python3 -I tests/test_cellular.py
python3 -I tests/test_lang.py Catalogs
if python3 -c "import cryptography" 2>/dev/null; then
  for t in tests/test_*.py; do python3 -I "$t"; done
else
  python3 -m py_compile baristore/__init__.py baristore/state.py baristore/cellular.py baristore/app.py
fi

echo "Packaging baristore-cellular.tar.gz..."
COPYFILE_DISABLE=1 tar --exclude='__pycache__' --exclude='*.pyc' -czf baristore-cellular.tar.gz baristore
ls -lh baristore-cellular.tar.gz
echo "Done."
