<div align="center">

# Financial Ledger

**Track your income and spending in a desktop app that keeps everything on your own computer.**

[![Check](https://github.com/ecsquare/financial-ledger/actions/workflows/check.yml/badge.svg?branch=develop)](https://github.com/ecsquare/financial-ledger/actions/workflows/check.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-7B1E3A)](LICENSE)

[Features](#features) · [Get started](#get-started) · [Shortcuts](#keyboard-shortcuts) · [Your data](#your-data) · [Contributing](#contributing)

<img src="docs/images/demo.gif" alt="Showing the hidden amounts, adding a grocery expense, then opening the spending chart and the recurring entries" width="850">

</div>

There is no account, no cloud and nothing to install beyond Python. All names and amounts
in the pictures are made up.

## Features

### See where you stand

<img src="docs/images/transactions.png" alt="December's transactions with a running balance, and totals for money in, money out, left over and today's balance" width="850">

- **Totals at a glance:** money in, money out, what's left over, and your balance today.
- **Always as of today:** entries with a later date are listed in grey and only count once their day comes.
- **Your currency:** Tunisian dinar by default, exact to the millime. Choose another one in the
  settings menu (the gear) before your first entry. After that it's fixed, so different currencies never mix.
- **Running balance:** every row shows your balance after that entry.
- **Month by month:** step through months with the arrows, or choose **All time**.
- **Search:** filter by description, category, payment method or note. The totals and charts follow.

### Add and edit quickly

- **One short form:** choose Expense or Income, type an amount and press Enter. The amount takes numbers
  only, and a comma works as the decimal point.
- **Your own categories:** pick one of 21, or type a new one and it is offered next time.
- **Easy corrections:** click a row to edit or delete it. Deleting asks you to confirm first.

### Understand your spending

<img src="docs/images/spending.png" alt="Bar chart of spending by category, with the amount and percentage for each" width="850">

The **Spending** tab ranks your categories from largest to smallest, with the amount and share
of each.

### Compare what you make and what you spend

<img src="docs/images/over-time.png" alt="Line chart of money in and money out by month, with the details for August showing that more was spent than earned" width="850">

The **Over time** tab draws one line for money in and one for money out. The space between them is
green when you had money left over and red when you overspent. It covers up to 12 months, ending with
the month you're viewing. Choose **All time** to see every month. Point at a month for its exact amounts
and what was left over. Search works here too, for example to follow your grocery spending.

### Automate monthly entries

<img src="docs/images/recurring.png" alt="Recurring salary, rent, music streaming and electricity entries, with the next date for each" width="850">

- **Set it once:** tick **Repeat every month** when you save something like rent or salary.
- **Catches up by itself:** entries that came due while the app was closed are added when you open it.
- **Handles short months:** an entry on the 31st moves to the last day of a shorter month.
- **Stop at any time:** entries already added stay in your ledger.

### Keep it private

<img src="docs/images/private.png" alt="The app as it opens, with totals shown as dots and the transaction list covered" width="850">

Amounts and entries are hidden each time the app opens. Click the eye to show them, and again
to hide them when someone walks by.

### Take your data with you

**Export CSV** in the settings menu saves the entries you're viewing to a file that opens in Excel, Numbers or
Google Sheets.

### Start over

**Reset ledger…** in the settings menu clears the ledger so you can begin again from zero:

1. Choose where to save a CSV of every entry. If you cancel, nothing is erased.
2. Confirm how many entries and monthly repeats will be erased.
3. The app keeps a full backup, `ledger-backup-<date>-<time>.db`, then clears everything.

After a reset you can also choose another currency.

To undo a reset, close the app, move the current `ledger.db` somewhere safe and rename the
backup to `ledger.db`. To remove your old data for good, delete both the backup and the CSV.

## Get started

You need **Python 3 with Tk 9**. The app is developed on Python 3.14 on macOS. Check your Tk version:

```sh
python3 -c "import tkinter; print(tkinter.TkVersion)"
```

Then download and start the app:

```sh
git clone https://github.com/ecsquare/financial-ledger.git
cd financial-ledger
python3 -m ledger
```

On macOS you can also double-click `Financial Ledger.command`.

## Keyboard shortcuts

| Action | macOS | Windows / Linux |
|---|---|---|
| Save the entry | `Enter` | `Enter` |
| Cancel editing | `Esc` | `Esc` |
| New entry | `⌘N` | `Ctrl+N` |
| Search | `⌘F` | `Ctrl+F` |
| Hide or show amounts | `⌘L` | `Ctrl+L` |
| Delete the selected rows | `Delete` | `Delete` or `Backspace` |

## Your data

Everything is saved in `ledger.db`, in the project folder. The app makes no network connections.

- **Older ledgers:** files from before three-decimal amounts are converted when you open them. A copy is
  saved first as `ledger-before-millimes-<date>-<time>.db`.
- **Back up:** close the app and copy `ledger.db` somewhere safe.
- **Not encrypted:** hiding amounts only covers the screen. Anyone who can open the file can read it.
- **Kept out of git:** `ledger.db` and CSV exports are ignored, so they aren't committed by accident.

## Project files

| File | Purpose |
|---|---|
| `ledger/app.py` | The window |
| `ledger/calc.py` | Day-based calculations: balances, totals and time series |
| `ledger/currency.py` | Currency settings and money formatting |
| `ledger/data.py` | Database, CSV and reset |
| `tests/` | Tests (`python3 -m unittest -v`) |
| `Financial Ledger.command` | macOS launcher |
| `prototypes/ledger.html` | A browser interface that isn't connected to the app at the moment |
| `docs/images/` | Pictures used on this page |

## Contributing

Bug reports, ideas and pull requests are welcome. Start with the
[contributing guide](CONTRIBUTING.md). See also the [changelog](CHANGELOG.md) and the
[release guide](RELEASING.md).

## License

[MIT](LICENSE)
