#!/usr/bin/env bash
# Ingest product ideas from a drop file (optional) and publish the
# standalone products site to SamarthSRao/products
# (https://samarthsrao.github.io/products/). Completely separate from the
# reading sites; this script does not link to them or change their pages.
# Idempotent: ingesting the same drop twice does not rewrite entries, and
# the commit is skipped if only the "Updated" stamp changed.
#
# Usage:
#   bash tools/publish_products.sh --backfill
#   bash tools/publish_products.sh path/to/issues/2026-12-01-2042.md
#   bash tools/publish_products.sh            # rebuild and publish the store as-is
set -euo pipefail
SITE="$(cd "$(dirname "$0")/.." && pwd)"
cd "$SITE"
PY=(python3 tools/products_site.py)

case "${1-}" in
  --backfill)
    "${PY[@]}" backfill --issues "${ISSUES_DIR:-/workspace/learning/issues}"
    ;;
  "")
    ;;
  *)
    DROP="$1"
    if [ ! -f "$DROP" ]; then
      if [ -f "/workspace/learning/issues/$(basename "$DROP")" ]; then
        DROP="/workspace/learning/issues/$(basename "$DROP")"
      else
        echo "drop not found: $1" >&2
        exit 1
      fi
    fi
    "${PY[@]}" ingest "$DROP"
    ;;
esac

"${PY[@]}" build --out "$SITE"
# README Update (71): left dock with links to all sites (tools/site_chrome.py lives in the learning workspace; idempotent)
CHROME="${SITE_CHROME:-/workspace/learning/tools/site_chrome.py}"
if [ -f "$CHROME" ]; then python3 "$CHROME" --site "$SITE" --name products; fi

if ! gh auth status >/dev/null 2>&1; then
  echo "gh not authenticated; built locally only at $SITE"
  exit 0
fi
if [ ! -d .git ]; then
  git init -q -b main
  gh repo view SamarthSRao/products >/dev/null 2>&1 || \
    gh repo create SamarthSRao/products --public -d "Product ideas — a persistent catalogue of products to build"
  git remote add origin https://github.com/SamarthSRao/products.git 2>/dev/null || git remote set-url origin https://github.com/SamarthSRao/products.git
  gh auth setup-git
fi
touch .nojekyll
# Keep generated HTML, the store, the bar, and the tools. Do not force-add junk.
git add -A
if git diff --cached --quiet -I 'Updated '; then
  echo "no changes"
  exit 0
fi
git -c user.name="SamarthSRao" -c user.email="70063011+SamarthSRao@users.noreply.github.com" \
  commit -qm "Update $(date '+%F %H:%M') IST"
git push -q -u origin main
gh api -X POST repos/SamarthSRao/products/pages \
  -f 'source[branch]=main' -f 'source[path]=/' >/dev/null 2>&1 || true
echo "published https://samarthsrao.github.io/products/"
