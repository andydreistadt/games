#!/usr/bin/env bash
# Puts one game's folder, or the site's own pages, on the branch that GitHub serves.
#   publish.sh game <name> <folder> [--preview]   replaces <name>/ (or preview/<name>/)
#   publish.sh site <folder>                      replaces the site's pages, and no game
# REMOTE is where to push. It uses whatever access git already has.
#
# The branch is always a single commit, so old builds don't pile up. Each try starts from what's
# served now, changes its own part, and pushes only if nobody else has pushed since. If someone
# has, it starts again, so two games publishing at once both end up on the site.
set -euo pipefail

: "${REMOTE:?Set REMOTE to the repo to push to}"
BRANCH=gh-pages
TRIES="${TRIES:-5}"
# Everyone can read this repo's commits, so they never carry a private address.
export GIT_AUTHOR_NAME=andydreistadt GIT_COMMITTER_NAME=andydreistadt
export GIT_AUTHOR_EMAIL=2603339+andydreistadt@users.noreply.github.com
export GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"

fail() {
  echo "$1" >&2
  exit 1
}

what="${1:-}"
case "$what" in
  game)
    name="${2:-}"
    from="${3:-}"
    [[ "$name" =~ ^[a-z0-9-]+$ && "$name" != preview ]] || fail "'$name' can't be a game's folder"
    for file in game.json play/index.html; do
      [[ -s "$from/$file" ]] || fail "$from has no $file, so nothing was published"
    done
    place="$name"
    [[ "${4:-}" != --preview ]] || place="preview/$name"
    message="Publish $place"
    ;;
  site)
    from="${2:-}"
    for file in index.html game.html games.json; do
      [[ -s "$from/$file" ]] || fail "$from has no $file, so nothing was published"
    done
    message="Publish the site's pages"
    ;;
  *) fail "Say what to publish: game or site" ;;
esac
from="$(cd "$from" && pwd)"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

put_game() {
  [[ -f game.html ]] || fail "The site's own pages aren't published yet, and go first"
  rm -rf "${place:?}"
  mkdir -p "$place"
  cp -R "$from/." "$place/"
  cp game.html "$place/index.html"
  # Once a version is live, its preview has done its job.
  [[ "$place" == preview/* ]] || rm -rf "preview/$name"
}

put_site() {
  # The files at the top are all the site's. A folder is a game's unless the site has one too.
  find . -maxdepth 1 -type f -delete
  cp -R "$from/." .
  # Without this, GitHub would run every file through its page builder.
  touch .nojekyll
  local page
  for page in */index.html preview/*/index.html; do
    if [[ -f "$page" && -f "$(dirname "$page")/play/index.html" ]]; then cp game.html "$page"; fi
  done
}

for ((try = 1; try <= TRIES; try++)); do
  rm -rf "$work/site"
  git init -q "$work/site"
  cd "$work/site"
  git config core.autocrlf false
  served=""
  if git ls-remote --exit-code "$REMOTE" "refs/heads/$BRANCH" > /dev/null; then
    git fetch -q --depth 1 "$REMOTE" "$BRANCH"
    served="$(git rev-parse FETCH_HEAD)"
    git checkout -q --detach "$served"
  elif [[ $? -ne 2 ]]; then
    fail "Couldn't reach the site's repo"
  fi
  "put_$what"
  git add -A
  commit="$(git commit-tree "$(git write-tree)" -m "$message")"
  # Only goes through if the branch is still what we started from.
  if git push -q "--force-with-lease=refs/heads/$BRANCH:$served" "$REMOTE" "$commit:refs/heads/$BRANCH"; then
    size="$(du -sm --exclude=.git . | cut -f1)"
    echo "$message: done, on try $try. The site is $size MB."
    [[ "$size" -lt 800 ]] || echo "::warning::The site is $size MB. GitHub allows 1000."
    exit 0
  fi
  echo "Something else was published first. Trying again."
  cd "$work"
  sleep "$((RANDOM % (try * 2) + 1))"
done
fail "Gave up after $TRIES tries. What's on the site hasn't changed."
