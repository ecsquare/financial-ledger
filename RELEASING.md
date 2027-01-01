# Releasing

For maintainers. A release is `develop` merged into `master` and tagged.

## Version numbers

Versions are `MAJOR.MINOR.PATCH`, and tags add a `v`, as in `v0.1.0`.

| Increase | When |
|---|---|
| MAJOR | Existing ledgers or workflows stop working without manual steps. |
| MINOR | New features. |
| PATCH | Bug fixes only. |

While the version is `0.x`, a MINOR release may also contain breaking changes.

## Publishing a release

You need the [GitHub CLI](https://cli.github.com), logged in with `gh auth login`.

1. Open the app from `develop` and check that you can add, edit, delete and export an entry. Use a
   separate clone so you don't change your own ledger.
2. Check that "Unreleased" in `CHANGELOG.md` lists everything users will notice. It becomes the
   release notes.
3. Run the script with the new version:

   ```sh
   ./release.sh 0.1.0
   ```

The script:

1. Runs the tests, dates the changelog and merges that into `develop` with a pull request.
2. Shows the release notes and asks you to confirm.
3. Merges `develop` into `master` with a pull request and a merge commit. Squashing would make the
   two branches drift apart.
4. Tags `master` and publishes the release on GitHub.

It waits for the checks on each pull request and stops if one fails. Fix the problem and run it
again: finished steps are skipped.

## Hotfixes

1. Branch `hotfix/<name>` from `master`, fix the bug and add a changelog section for the new
   PATCH version.
2. Merge it into `master` with a pull request, then tag and publish it:

   ```sh
   git fetch origin
   git tag -a v0.1.1 -m "v0.1.1" origin/master
   git push origin v0.1.1
   gh release create v0.1.1 --verify-tag --title v0.1.1 --notes "What was fixed"
   ```

3. Open a pull request from `master` into `develop` so the fix isn't lost.

## If a release is broken

Don't move or reuse a published tag. Fix the problem and release a new PATCH version.
