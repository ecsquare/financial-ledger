# Financial Ledger

A personal income and expense tracker that runs on your own computer. Your entries are saved
in a local file, `ledger.db`, and never leave your machine.

## Features

- Record income and expenses, and browse them by month or all time
- Running balance and monthly totals
- Entries that repeat every month, such as rent or salary
- Spending chart by category
- Search and CSV export
- Amounts hidden until you choose to show them

## Run it

You need Python 3 with Tk 9. It is developed on Python 3.14, and there is nothing else to install.
To see your Tk version:

```sh
python3 -c "import tkinter; print(tkinter.TkVersion)"
```

Then start the app:

```sh
git clone https://github.com/ecsquare/financial-ledger.git
cd financial-ledger
python3 ledger.py
```

On macOS you can also double-click `Financial Ledger.command`.

## Your data

`ledger.db` is created next to `ledger.py` the first time you run the app. To back up your
ledger, close the app and copy that file. It is not encrypted, and git ignores it.

## Files

| File | Purpose |
|---|---|
| `ledger.py` | The app: data, window and self-check |
| `Financial Ledger.command` | macOS launcher |
| `ledger.html` | Browser interface, not connected to the app at the moment |

## Project

- [Contributing](CONTRIBUTING.md): branches, workflow and guidelines
- [Releasing](RELEASING.md): how versions are published
- [Changelog](CHANGELOG.md)
- [License](LICENSE): MIT
