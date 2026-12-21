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
- Data persistence using JSON
- Interactive mode for running several commands in a row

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
| `excal delete 5` | Delete expense 5 from this month |
| `excal delete 5 -y 2026 -m 3` | Delete expense 5 from another month |
| `excal salary` | View this month's salary |
| `excal salary -a 4000` | Set this month's salary |
| `excal summary` | Compare this month's expenses with your salary and goals, by budget bracket and category |
| `excal summary -y 2026` | Summarise a whole year |
| `excal categories` | List your categories |
| `excal subscriptions` | List your subscriptions |
| `excal subscriptions add 98 Others "Gym" 2026-07-05` | Add a subscription with its start date |
| `excal subscriptions update 0 105 Others "Gym" 2026-07-05` | Replace the details of subscription 0 |
| `excal subscriptions delete 0` | Delete subscription 0 |
| `excal add 500 "Piggy bank" "Japan"` | Deposit into the piggy bank |
| `excal subscriptions add 300 "Piggy bank" "Japan" 2026-07-01` | Deposit into the piggy bank every month |
| `excal add 2500 Travel "Flights" --from-piggybank` | Pay for an expense from the piggy bank |
| `excal piggybank` | View the piggy bank balance |
| `excal piggybank set 2000` | Overwrite the piggy bank balance |

Run `excal -h` to list the commands, or add `-h` to a command to see its options, for example `excal add -h`.

Categories ignore upper and lower case, and the start of a name is enough if it fits only one category, such as `trans` for `Transport`. If you mistype one, nothing is saved and ExCal suggests the closest match.

You can combine the `view` filters and sorting, for example `excal view -y 2026 -c Food -s amount -r`. Sort by `date`, `amount`, `category` or `description`. A date range can't be combined with `-y` or `-m`. The total under the table adds up every row shown. If any rows are piggy bank deposits or purchases, a Budgeted line underneath shows the part that counts against your budget, the same figure as the summary's Total Expenses.

A month is only tracked once something is saved in it. Views and summaries skip months that have no saved data, subscriptions included, and warn you about them, whether you ask for one month, a whole year or a date range. Whole-year summaries also warn you about months that have expenses but no salary, since those make your goals look worse than they are.

In the summary breakdown, your remaining budget counts as savings. The comparison with your goals needs a salary; without one, only each share of your expenses is shown. Expenses whose category is no longer in `config.toml` are grouped under "Not in config".

Piggy bank deposits come out of your salary first, so your goals and percentages are based on your salary minus deposits, and the remaining budget is your salary minus deposits and expenses. If deposits use up the whole salary, only each share of your expenses is shown. Deposits and piggy bank purchases are left out of Total Expenses and the breakdown; purchases are left out of the month's budget because earlier deposits already paid for them. After the breakdown, a Piggy bank section shows what you deposited and spent from the piggy bank in the period, and the current balance. It is left out if the period has neither and the balance is $0.00.

Expense IDs restart every month, so use the ID together with its month when deleting.

A month takes its subscriptions from your current list when you first add or delete an expense or set a salary in it. After that, changes to your subscriptions no longer affect that month.

### Piggy bank

The piggy bank holds money you set aside for a big future purchase, such as a trip or an expensive item. It has a single running balance that isn't tied to any month.

- A **deposit** is an expense in the built-in **Piggy bank** category, such as `excal add 500 "Piggy bank" "Japan"` or `excal add 500 piggy "Japan"`. It is listed in `view` like any other expense and adds its amount to the balance. Use `-d` to date it.
- An **automatic deposit** is a subscription in the Piggy bank category, such as `excal subscriptions add 300 "Piggy bank" "Japan" 2026-07-01`. It reaches the balance when its month is first saved, the same moment subscriptions become fixed in that month: when you first add or delete an expense or set a salary in it. Viewing or summarising a month doesn't save it, so a month you never change never adds its automatic deposit, and views and summaries skip that month. Deleting the automatic deposit as that month's first change leaves the balance as it was, and updating or deleting the subscription doesn't change months already saved or the balance.
- A **piggy bank purchase** is an expense paid from the piggy bank, such as `excal add 2500 Travel "Flights" --from-piggybank`. It keeps its real category, so `view -c Travel` still finds it, and `view` marks it "(paid from piggy bank)". It takes its amount out of the balance and is left out of the month's budget in the summary. ExCal refuses it, saving nothing, if it is more than the balance or if its category is Piggy bank. Only `add` has `--from-piggybank`; subscriptions can't be paid from the piggy bank.
- Deleting a deposit takes its amount back out of the balance, even if that leaves the balance below zero. Deleting a piggy bank purchase puts its amount back. Deleting any other expense leaves the balance alone.
- `excal piggybank` shows the balance, which is $0.00 until you deposit or set it.
- `excal piggybank set 2000` overwrites the balance, for money you set aside before using ExCal or to correct it. It shows the old and new balance.

The balance is stored in `piggybank.json` in your data folder. It is kept on its own rather than added up from your deposits, so editing a month file by hand doesn't change it; use `piggybank set` to correct it.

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

## Configuration

`config.toml` sets your data folder and categories:

```toml
dataFolder = "expense-data"

[categories]
needs = ["Food", "Transport", "Bills", "Healthcare", "Education"]
wants = ["Treats", "Shopping", "Entertainment", "Travel", "Others"]
savings = ["Investments"]

# Goals as a percentage of your salary. Savings gets the rest.
[goals]
needs = 50
wants = 30
```

- `dataFolder` is relative to the folder containing `config.toml`, unless you give a full path.
- Categories are grouped into `needs`, `wants` and `savings`. Other group names are not accepted.
- The `Piggy bank` category is built in, in its own `piggy bank` group with no goal. It can't be listed in `config.toml`.
- Each category needs a name and can only be listed once, across all groups. Case is ignored, so `Food` and `food` count as the same category.
- `goals` are optional and default to 50% for needs and 30% for wants. Savings always gets the rest, so it can't be set directly.
- ExCal looks for `config.toml` next to the binary (or in the project folder when running from source), then in the current folder.

If something in `config.toml` is wrong, ExCal stops with an error saying what to fix, and your data is not touched:

```
Error: Category 'food' is listed more than once in /path/to/config.toml
```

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
