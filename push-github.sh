#!/usr/bin/env bash
# Push this repo to GitHub. Needs a Personal Access Token with `repo` scope.
#
#   GITHUB_TOKEN=ghp_xxxxxxxx bash push-github.sh
#
# Optional: REPO_NAME (default backrooms-monster-assets), REPO_PRIVATE (default true)
set -euo pipefail

TOKEN="${GITHUB_TOKEN:?set GITHUB_TOKEN to a Personal Access Token with repo scope}"
OWNER="${GITHUB_OWNER:-dingmz0511-del}"
REPO="${REPO_NAME:-backrooms-monster-assets}"
PRIVATE="${REPO_PRIVATE:-true}"
DESC="${REPO_DESC:-《弗鲁姆比的七夜》后室五怪 3D 资产：带动画 GLB、参考图、质检与生产检查点。game-3d-asset-production skill 项目实例 01。}"

cd "$(dirname "$0")"

echo "==> checking token"
ME=$(curl -sS -H "Authorization: Bearer $TOKEN" https://api.github.com/user | sed -n 's/.*"login": *"\([^"]*\)".*/\1/p' | head -1)
[ -n "$ME" ] || { echo "token 无效"; exit 1; }
echo "    authenticated as $ME"

echo "==> creating repo $OWNER/$REPO (private=$PRIVATE)"
CODE=$(curl -sS -o /tmp/gh_create.json -w '%{http_code}' -X POST \
  -H "Authorization: Bearer $TOKEN" \
  -H "Accept: application/vnd.github+json" \
  https://api.github.com/user/repos \
  -d "{\"name\":\"$REPO\",\"description\":\"$DESC\",\"private\":$PRIVATE,\"has_issues\":false,\"has_wiki\":false}")

if [ "$CODE" = "201" ]; then
  echo "    created"
elif [ "$CODE" = "422" ]; then
  echo "    repo already exists, reusing"
else
  echo "    create failed ($CODE):"; cat /tmp/gh_create.json; exit 1
fi

echo "==> pushing"
git remote remove origin 2>/dev/null || true
git remote add origin "https://${TOKEN}@github.com/${OWNER}/${REPO}.git"
git branch -M main
git push -u origin main

# keep the token out of .git/config
git remote set-url origin "https://github.com/${OWNER}/${REPO}.git"

echo
echo "done -> https://github.com/${OWNER}/${REPO}"
echo "注意：这个仓库是 private 的。要公开就在 Settings 里改。"
