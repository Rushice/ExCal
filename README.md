# ExCal

> A command-line expense calculator.

## Features
- Add expenses with amount, category, description, and date
- View expenses for a month or a whole year in a formatted table
- Filter expenses by category or date range, and sort them
- Delete expenses by ID
- Track your salary for each month
- Summarise expenses against salary for a month or a whole year, broken down by budget bracket and category
- Set spending goals for needs and wants, with the rest going to savings
- Track subscriptions, which are added to each new month from their start date
- Put money aside in a piggy bank for a big purchase, and keep a running balance across months
- All your data in one SQLite database file
- Interactive mode for running several commands in a row
- An optional web app for viewing your months, summaries, subscriptions and piggy bank in a browser

## Installation

### Prebuilt binaries (recommended)

These have no other requirements. Download the zip for your platform from the [latest release](https://github.com/Rushice/ExCal/releases/latest):

| Platform | File |
|----------|------|
| Linux | `excal-linux.zip` |
| macOS | `excal-macos.zip` |
| Windows | `excal-windows.exe.zip` |

Extract it and keep `config.toml` in the same folder as the binary.

**Linux / macOS** — make it executable and run:
```bash
chmod +x excal-linux    # or excal-macos
./excal-linux
```

**Windows** — run it from a terminal:
```
.\excal-windows.exe
```

### Run from source

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.14 or higher, which uv can install for you.

```bash
git clone https://github.com/Rushice/ExCal.git
cd ExCal
./run.sh                  # or: uv run src/main.py
```

## Usage

The examples below use `excal`. Replace it with your binary's name, or with `./run.sh` when running from source.

| Command | What it does |
|---------|--------------|
| `excal` | Start interactive mode |
| `excal add 45.50 Food "Lunch"` | Add an expense dated today |
| `excal add 45.50 Food "Lunch" -d 2026-03-15` | Add an expense on another date |
| `excal view` | View this month's expenses |
| `excal view -y 2026 -m 3` | View another month |
| `excal view -y 2026` | View a whole year |
| `excal view -c Food -c Travel` | View only some categories |
| `excal view --from 2026-01-15 --to 2026-03-31` | View a date range (leave out `--to` for everything since) |
| `excal view -s amount -r` | Sort by amount, largest first |
| `excal delete 5` | Delete expense 5, whatever month it is in |
| `excal salary` | View this month's salary |
| `excal salary -a 4000` | Set this month's salary |
| `excal summary` | Compare this month's expenses with your salary and goals, by budget bracket and category |
| `excal summary -y 2026` | Summarise a whole year |
| `excal categories` | List your categories |
| `excal subscriptions` | List your subscriptions |
| `excal subscriptions add 98 Others "Gym" 2026-07-05` | Add a subscription with its start date |
| `excal subscriptions update 1 105 Others "Gym" 2026-07-05` | Replace the details of subscription 1 |
| `excal subscriptions delete 1` | Delete subscription 1 |
| `excal piggybank deposit 500` | Deposit into the piggy bank this month |
| `excal piggybank deposit -100 -m 3` | Take a mistaken deposit back out of March |
| `excal piggybank deposits set 400 -m 3` | Overwrite March's deposits |
| `excal add 2500 Travel "Flights" --from-piggybank` | Pay for an expense from the piggy bank |
| `excal piggybank` | View the piggy bank balance |
| `excal piggybank set 2000` | Overwrite the piggy bank balance |

Run `excal -h` to list the commands, or add `-h` to a command to see its options, for example `excal add -h`.

Categories ignore upper and lower case, and the start of a name is enough if it fits only one category, such as `trans` for `Transport`. If you mistype one, nothing is saved and ExCal suggests the closest match.

You can combine the `view` filters and sorting, for example `excal view -y 2026 -c Food -s amount -r`. Sort by `date`, `amount`, `category` or `description`. A date range can't be combined with `-y` or `-m`. The total under the table adds up every row shown. If any rows are piggy bank purchases, a Budgeted line underneath shows the part that counts against your budget, the same figure as the summary's Total Expenses. If the months shown have piggy bank deposits, a Piggy-banked line shows their total; it is left out when you filter by category or date range, since deposits have neither.

A month is only tracked once something is saved in it. Views and summaries skip months that have no saved data, subscriptions included, and warn you about them, whether you ask for one month, a whole year or a date range. Whole-year summaries also warn you about months that have expenses or deposits but no salary, since those make your goals look worse than they are.

In the summary breakdown, your remaining budget counts as savings. The comparison with your goals needs a salary; without one, only each share of your expenses is shown. Expenses whose category is no longer in `config.toml` are grouped under "Not in config".

Piggy bank deposits come out of your salary first, so your goals and percentages are based on your salary minus deposits, and the remaining budget is your salary minus deposits and expenses. If deposits use up the whole salary, only each share of your expenses is shown. Piggy bank purchases are left out of Total Expenses and the breakdown; purchases are left out of the month's budget because earlier deposits already paid for them. After the breakdown, a Piggy bank section shows what you deposited and spent from the piggy bank in the period, and the current balance. It is left out if the period has neither and the balance is $0.00.

Every expense and subscription has its own permanent ID, shown by `view` and `subscriptions`. An ID stays the same when others are deleted and is never used again, so `delete` needs only the ID, not the month.

A month takes its subscriptions from your current list when you first add an expense, set a salary or change deposits in it. After that, changes to your subscriptions no longer affect that month.

### Piggy bank

The piggy bank holds money you set aside for a big future purchase, such as a trip or an expensive item. It has a single running balance that isn't tied to any month.

- A **deposit** is money you put into the piggy bank in a month, such as `excal piggybank deposit 500`. Each month keeps a running total of its deposits rather than a line for each one, so deposits aren't listed as expenses. Each deposit adds to the month's total and the balance. Use `-y` and `-m` for another month.
- To correct a mistake, deposit a negative amount, such as `excal piggybank deposit -100`, or overwrite the month's total with `excal piggybank deposits set 400`, which moves the balance by the difference. A month's total can't go below $0.00, but the balance can.
- A **piggy bank purchase** is an expense paid from the piggy bank, such as `excal add 2500 Travel "Flights" --from-piggybank`. It keeps its real category, so `view -c Travel` still finds it, and `view` marks it "(paid from piggy bank)". It takes its amount out of the balance and is left out of the month's budget in the summary. ExCal refuses it, saving nothing, if it is more than the balance. Only `add` has `--from-piggybank`; subscriptions can't be paid from the piggy bank.
- Deleting a piggy bank purchase puts its amount back. Deleting any other expense leaves the balance alone.
- `excal piggybank` shows the balance, which is $0.00 until you deposit or set it.
- `excal piggybank set 2000` overwrites the balance, for money you set aside before using ExCal or to correct it. It shows the old and new balance.

The balance is kept on its own rather than added up from your deposits; use `piggybank set` to correct it. A deposit or piggy bank purchase and its change to the balance are saved together or not at all.

### Interactive mode

Run `excal` with no command to start it, then type any of the commands above without `excal`:

```
excal> add 45.50 Food "Lunch"
excal> view -s amount -r
excal> exit
```

- `help` lists the commands, and `help add` shows the options for one.
- `exit`, `quit` or Ctrl+D leaves. Ctrl+C discards the line you are typing.
- The up arrow brings back earlier commands.
- Put text with spaces or an apostrophe in double quotes, such as `"Mom's lunch"`.

### Web app

The web app shows your months, summaries, subscriptions and piggy bank in a browser, from the same database as the command line. It is only for viewing: use the commands above to change anything. The prebuilt binaries don't include it, so [run ExCal from source](#run-from-source) and add the `web` extra:

```bash
uv sync --extra web
uv run --extra web src/serve.py
```

Then open <http://localhost:8000> on the same computer. Press Ctrl+C in the terminal to stop the server.

- It opens on the current month, with its expenses, totals, salary and deposits. Use the arrows or the month box to see another month.
- **Filter and sort** does what `view -c`, `-s` and `-r` do. The choices are kept in the address, so you can bookmark them.
- A month that isn't saved shows the subscriptions that will be added to it. Looking at a month never saves it.
- **Summary** shows what `excal summary` does, for a month or a whole year. Each month's page links to its summary, and a month's summary links to its year. Looking at a summary never saves a month either.
- **Subscriptions** lists every subscription with its start date, as `subscriptions` does.
- **Piggy bank** shows the balance, as `piggybank` does, and what you have deposited this month.
- Every page shows what is saved at that moment, so reload it to see changes made from the command line.

There is no login, so the server only accepts connections from the computer it runs on. This can't be changed.

## Configuration

`config.toml` sets your database file and categories:

```toml
database = "excal.db"

[categories]
needs = ["Food", "Transport", "Bills", "Healthcare", "Education"]
wants = ["Treats", "Shopping", "Entertainment", "Travel", "Others"]
savings = ["Investments"]

# Goals as a percentage of your salary. Savings gets the rest.
[goals]
needs = 50
wants = 30
```

- `database` is the file that holds all your data. It is required, and relative to the folder containing `config.toml` unless you give a full path.
- `port` is optional, and is where the web app listens. It is a whole number from 1 to 65535, and 8000 if you leave it out. Put it above `[categories]`, such as `port = 9000`, and restart the web app after changing it.
- Categories are grouped into `needs`, `wants` and `savings`. Other group names are not accepted.
- Each category needs a name and can only be listed once, across all groups. Case is ignored, so `Food` and `food` count as the same category.
- `goals` are optional and default to 50% for needs and 30% for wants. Savings always gets the rest, so it can't be set directly.
- ExCal looks for `config.toml` next to the binary (or in the project folder when running from source), then in the current folder.

To give one machine its own settings, copy `config.toml` to `config.local.toml` in the same folder and edit the copy. In each folder it checks, ExCal uses `config.local.toml` instead of `config.toml` if it exists. The two are never merged, so `config.local.toml` needs every setting you want, and a relative `database` in it is relative to its own folder. Git ignores `config.local.toml`, so your changes to it don't get in the way of `git pull`.

If something in the config file is wrong, ExCal stops with an error saying what to fix, and your data is not touched:

```
Error: Category 'food' is listed more than once in /path/to/config.toml
```

## Your data

Expenses, salaries, deposits, subscriptions and the piggy bank balance are all kept in the SQLite database set by `database`. If the file doesn't exist, ExCal creates it, with its folder, and prints `Creating database` with its path. If you see that message when you already have data, check the path in your config.

Several programs can use the database at once, such as two ExCal windows. Each sees what the others have saved, and a view or summary never mixes data from before and after a save. If another program is saving, ExCal waits up to 5 seconds, then shows an error saying that the database is busy and nothing was saved.

ExCal refuses a file that isn't a SQLite database, a database that belongs to another program, and one from a newer version of ExCal. It shows an error naming the file and leaves it unchanged.

While ExCal is running, SQLite may keep extra files beside the database, ending in `-wal` and `-shm`. They are part of your data, so copy the database only when ExCal isn't running. If a save fails, ExCal shows an error and your data stays as it was.

Older versions kept your data in JSON files in the folder set by `dataFolder`. ExCal no longer reads them, so existing data has to be entered again. It never changes or deletes them, so you can keep them to copy from and delete them yourself.

## Development

Run the tests with:
```bash
uv run pytest
```

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feat/my-feature`
3. Commit your changes: `git commit -m 'Add my feature'`
4. Push and open a Pull Request

## License

[MIT](LICENSE) © Isaac Choo
