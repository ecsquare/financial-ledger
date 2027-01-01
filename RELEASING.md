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

The examples use `0.1.0`. Replace it with your version.

1. Prepare the release on a branch from `develop`:

   ```sh
   git fetch origin
   git switch -c docs/release-0.1.0 origin/develop
   python3 ledger.py --test
   ```

2. Open the app and check that you can add, edit, delete and export an entry. Use a separate
   clone so you don't change your own ledger.
3. In `CHANGELOG.md`, rename "Unreleased" to `0.1.0 - YYYY-MM-DD` and add a new, empty
   "Unreleased" section above it. Merge this into `develop` with a pull request.
4. Open a pull request from `develop` into `master`. When checks pass, choose
   **Create a merge commit**. Don't squash, or the two branches will drift apart.
5. Tag the merge:

   ```sh
   git switch master
   git pull
   git tag -a v0.1.0 -m "v0.1.0"
   git push origin v0.1.0
   ```

6. On GitHub, go to **Releases > Draft a new release**, pick the tag, paste in the changelog
   section and publish.

## Hotfixes

1. Branch `hotfix/<name>` from `master`, fix the bug and add a changelog section for the new
   PATCH version.
2. Merge it into `master` with a pull request, then tag and publish it as in steps 5 and 6.
3. Open a pull request from `master` into `develop` so the fix isn't lost.

## If a release is broken

Don't move or reuse a published tag. Fix the problem and release a new PATCH version.
