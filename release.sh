#!/usr/bin/env bash
# Publish a release: changelog -> develop -> master -> tag -> GitHub release.
# Usage: ./release.sh 0.1.0
# Safe to run again if it stops halfway: finished steps are skipped.
set -euo pipefail

die() { echo "Error: $*" >&2; exit 1; }
step() { printf '\n==> %s\n' "$*"; }

version=${1:-}
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "give a version, such as: ./release.sh 0.1.0"
tag="v$version"
branch="docs/release-$version"

cd "$(dirname "$0")"
command -v gh >/dev/null || die "install the GitHub CLI first: https://cli.github.com"
gh auth status >/dev/null 2>&1 || die "log in to GitHub first: gh auth login -h github.com"
git fetch -q --tags origin
! gh release view "$tag" >/dev/null 2>&1 || die "$tag is already released"

# Work in a temporary copy, so your branch, unsaved changes and ledger aren't touched.
tmp=$(mktemp -d)
work="$tmp/repo"
trap 'git worktree remove --force "$work" 2>/dev/null || true; rmdir "$tmp" 2>/dev/null || true' EXIT
git worktree add -q --detach "$work" origin/develop

has_version() { git show "$1:CHANGELOG.md" | grep -qF "## $version - "; }

# merge_pr <from> <into> <title> <body>: reuse or open the pull request, wait for its checks, merge it
merge_pr() {
  local pr sha
  sha=$(git rev-parse "origin/$1")
  pr=$(gh pr list --head "$1" --base "$2" --state open --json number --jq '.[0].number // empty')
  if [[ -z $pr ]]; then
    gh pr create --head "$1" --base "$2" --title "$3" --body "$4"
    pr=$(gh pr list --head "$1" --base "$2" --state open --json number --jq '.[0].number // empty')
  fi
  [[ -n $pr ]] || die "couldn't find the pull request from $1 into $2"
  echo "Waiting for the checks on pull request #$pr"
  for _ in {1..24}; do  # GitHub needs a moment to start them
    [[ $(gh pr checks "$pr" 2>&1 || true) == *"no checks reported"* ]] || break
    sleep "${RELEASE_WAIT:-5}"
  done
  gh pr checks "$pr" --watch --fail-fast || die "the checks on pull request #$pr didn't pass"
  gh pr merge "$pr" --merge --match-head-commit "$sha"  # a merge commit: squashing would split the branches
  git fetch -q origin
}

if ! git rev-parse -q --verify "refs/tags/$tag" >/dev/null; then
  step "1/4 Test develop and date the changelog"
  (cd "$work" && python3 -m unittest)
  if has_version origin/develop; then
    echo "The changelog already has $version"
  else
    if ! git rev-parse -q --verify "refs/remotes/origin/$branch" >/dev/null || ! has_version "origin/$branch"; then
      python3 - "$work/CHANGELOG.md" "$version" <<'PY'
import datetime, re, sys
path, version = sys.argv[1:]
text = open(path, encoding="utf-8").read()
found = re.search(r"^## Unreleased\n(.*?)(?=^## |\Z)", text, re.M | re.S)
if not found or not found[1].strip():
    sys.exit("Error: nothing is listed under Unreleased in CHANGELOG.md")
new = f"## Unreleased\n\n## {version} - {datetime.date.today()}\n"
open(path, "w", encoding="utf-8").write(text.replace("## Unreleased\n", new, 1))
PY
      git -C "$work" commit -qam "Prepare release $version"
      git -C "$work" push -q origin "HEAD:refs/heads/$branch"
      git fetch -q origin
    fi
    merge_pr "$branch" develop "Prepare release $version" "Dates the changelog for $version."
  fi

  notes=$(git show origin/develop:CHANGELOG.md | awk -v v="## $version - " 'index($0, v) == 1 {on = 1; next} /^## / {on = 0} on')

  step "2/4 Merge develop into master"
  if git merge-base --is-ancestor origin/develop origin/master; then
    echo "master already has everything in develop"
  else
    printf 'This publishes %s with these notes:\n%s\n\n' "$version" "$notes"
    read -r -p "Have you tried the app, and do you want to publish it? Type $version to continue: " answer
    [[ $answer == "$version" ]] || die "stopped before changing master. Run this again when you're ready"
    merge_pr develop master "Release $version" "$notes"
  fi

  step "3/4 Tag master"
  has_version origin/master || die "master's changelog doesn't have $version"
  git tag -a "$tag" -m "$tag" origin/master
fi
git push -q origin "refs/tags/$tag"

step "4/4 Publish the GitHub release"
git show "$tag:CHANGELOG.md" | awk -v v="## $version - " 'index($0, v) == 1 {on = 1; next} /^## / {on = 0} on' |
  gh release create "$tag" --verify-tag --title "$tag" --notes-file -
echo "Released $tag"
