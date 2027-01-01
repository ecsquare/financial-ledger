# Contributing

Thanks for helping out. Bug reports, ideas and pull requests are all welcome.

## Never share real financial data

The app stores everything in `ledger.db`. Git ignores it, along with CSV exports. Don't
force-add either one, and use made-up entries in issues, screenshots and tests.

## Branches

| Branch | Purpose | Branch from | Merges into |
|---|---|---|---|
| `master` | Released code. Every release is tagged here. | | |
| `develop` | Finished work waiting for the next release. | `master` | `master` |
| `feature/<name>` | A new feature or improvement. | `develop` | `develop` |
| `fix/<name>` | A bug fix. | `develop` | `develop` |
| `docs/<name>` | Documentation only. | `develop` | `develop` |
| `hotfix/<name>` | An urgent fix to a released version. | `master` | `master`, then `develop` |

Don't push directly to `master` or `develop`. Open a pull request.

## Making a change

1. For anything large, open an issue first so we can agree on the approach.
2. Fork the repository and clone your fork:

   ```sh
   git clone git@github.com:<your-username>/financial-ledger.git
   cd financial-ledger
   git remote add upstream https://github.com/ecsquare/financial-ledger.git
   ```

3. Create a branch from the latest `develop`:

   ```sh
   git fetch upstream
   git switch -c feature/my-change upstream/develop
   ```

4. Make the change, then run the tests:

   ```sh
   python3 -m unittest -v
   ```

   They use temporary databases, so your own ledger is not touched.

5. Push your branch and open a pull request **into `develop`**.

## Where things are

| Path | Contents |
|---|---|
| `ledger/calc.py` | Day-based calculations: balances, totals and time series |
| `ledger/currency.py` | Default currency, supported currencies, and reading and formatting amounts |
| `ledger/data.py` | Database, repeats, CSV and reset |
| `ledger/app.py` | The window |
| `tests/` | One test file for each of `calc.py`, `currency.py` and `data.py` |

Keep calculations in `calc.py` and storage in `data.py`, so they can be tested without a window.
Totals and balances must only count entries dated up to today.

## Code guidelines

- Use only the Python standard library. Discuss any new dependency in an issue first.
- Use `Decimal` for all money, never floats. Only the database holds whole thousandths; convert with
  `to_db` and `from_db` in `currency.py`.
- Pass values to SQL with `?` placeholders, never by building strings.
- If you change how data is saved or calculated, add a test in `tests/`.
- If you change the database tables, existing `ledger.db` files must keep working.
- For user-visible changes, add a line under "Unreleased" in `CHANGELOG.md`.

## Commits

Keep each commit to one change, and start with a short imperative summary, for example
`Fix balance when deleting an entry`.

## Reporting a bug

Open an issue with the steps to reproduce it, what you expected, what happened, and your
operating system and Python version.

Maintainers: see [RELEASING.md](RELEASING.md) for how to publish a version.
