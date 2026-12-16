#!/usr/bin/env bash
# Pick and check the FruitBasket SDK version for CI. Read-only: it never pushes or writes outside the given checkout.
#
#   fruitbasket.sh latest            print "<tag> <commit>" of the latest stable published FruitBasket release
#   fruitbasket.sh tag <tag>         print the commit of <tag>, or exit 2 if the tag does not exist
#   fruitbasket.sh name <commit>     print the release tag at <commit>, or "untagged"
#   fruitbasket.sh use <dir> <tag>   check out <tag> in the FruitBasket clone at <dir>
#   fruitbasket.sh check-pin <dir>   fail if the commit checked out at <dir> is older than the latest stable release
#
# Env: GITHUB_API_URL (default https://api.github.com), FRUITBASKET_REPO (default hadobedo/FruitBasket),
# FRUITBASKET_URL (git URL, default https://github.com/$FRUITBASKET_REPO.git), GH_TOKEN (optional, read-only is enough).
set -euo pipefail

repo=${FRUITBASKET_REPO:-hadobedo/FruitBasket}
url=${FRUITBASKET_URL:-https://github.com/$repo.git}
api=${GITHUB_API_URL:-https://api.github.com}

die() { echo "::error title=FruitBasket SDK::$*" >&2; exit 1; }

latest() {
  local auth=() json tag sha
  [ -n "${GH_TOKEN:-}" ] && auth=(-H "Authorization: Bearer $GH_TOKEN")
  json=$(curl -fsSL --retry 3 "${auth[@]}" -H 'Accept: application/vnd.github+json' "$api/repos/$repo/releases/latest") \
    || die "could not read the latest release of $repo"
  # releases/latest already skips drafts and prereleases; check anyway so a bad answer never picks a test build.
  tag=$(python3 -c '
import json, re, sys
r = json.load(sys.stdin)
ok = not r.get("draft") and not r.get("prerelease") and re.fullmatch(r"v\d+\.\d+\.\d+", r.get("tag_name", ""))
print(r["tag_name"] if ok else "")' <<<"$json")
  [ -n "$tag" ] || die "latest release of $repo is not a stable vX.Y.Z release"
  sha=$(tag_commit "$tag") || die "latest release $tag of $repo has no tag in $url"
  echo "$tag $sha"
}

tag_commit() {
  local refs sha
  refs=$(git ls-remote "$url" "refs/tags/$1" "refs/tags/$1^{}") || die "could not reach $url"
  # Prefer the peeled commit of an annotated tag.
  sha=$(awk -v t="refs/tags/$1^{}" '$2 == t { print $1 }' <<<"$refs")
  [ -n "$sha" ] || sha=$(awk -v t="refs/tags/$1" '$2 == t { print $1 }' <<<"$refs")
  [ -n "$sha" ] || return 2
  echo "$sha"
}

name() {
  local refs
  refs=$(git ls-remote --tags "$url") || die "could not reach $url"
  # Prefer a vX.Y.Z tag; peeled (^{}) lines give the commit of an annotated tag.
  awk -v s="$1" '$1 == s { t = $2; sub("^refs/tags/", "", t); sub("\\^\\{\\}$", "", t); print t }' <<<"$refs" \
    | sort -uV | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | tail -1 | grep . || echo untagged
}

use() {
  local dir=$1 tag=$2 sha
  sha=$(tag_commit "$tag") || die "FruitBasket $tag does not exist"
  git -C "$dir" fetch --quiet --depth 1 "$url" "+refs/tags/$tag:refs/tags/$tag"
  git -C "$dir" checkout --quiet --detach "$sha"
  [ "$(git -C "$dir" rev-parse HEAD)" = "$sha" ] || die "checkout of $tag in $dir is not $sha"
  echo "$tag $sha"
}

check_pin() {
  local dir=$1 out tag sha pin
  out=$(latest) || exit 1
  read -r tag sha <<<"$out"
  pin=$(git -C "$dir" rev-parse HEAD)
  git -C "$dir" fetch --quiet "$url" "+refs/tags/$tag:refs/tags/$tag"
  if [ "$(git -C "$dir" rev-parse --is-shallow-repository)" = true ]; then
    git -C "$dir" fetch --quiet --unshallow "$url"
  fi
  if git -C "$dir" merge-base --is-ancestor "$sha" "$pin"; then
    echo "pinned FruitBasket $pin includes the latest stable release $tag ($sha)"
  else
    die "pinned FruitBasket $(name "$pin") ($pin) is older than the latest stable release $tag ($sha). Update the pin to $tag or newer, then tag again."
  fi
}

case ${1:-} in
  latest) latest ;;
  tag) [ $# = 2 ] || die "usage: $0 tag <tag>"; tag_commit "$2" ;;
  name) [ $# = 2 ] || die "usage: $0 name <commit>"; name "$2" ;;
  use) [ $# = 3 ] || die "usage: $0 use <dir> <tag>"; use "$2" "$3" ;;
  check-pin) [ $# = 2 ] || die "usage: $0 check-pin <dir>"; check_pin "$2" ;;
  *) sed -n '2,11p' "$0" >&2; exit 64 ;;
esac
