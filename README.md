# ExCal

> A command-line expense calculator.

## Features
- Add expenses with amount, category, description, and date
- View all expenses in a formatted table
- Filter expenses by category (soon)
- Filter expenses by date range (soon)
- Delete expenses by ID
- Generate summaries (monthly, yearly, all-time) (soon)
- Category-wise breakdown with percentages (soon)
- Data persistence using JSON
- Interactive mode for easy use
- Command-line mode for quick operations

## Requirements

To run from source:
- Python 3.8 or higher
- [uv](https://docs.astral.sh/uv/getting-started/installation/)

No requirements for prebuilt binaries.

## Installation

### Prebuilt binaries (recommended)

Download the binary for your platform from the [latest release](https://github.com/username/excal/releases/latest):

| Platform | File |
|----------|------|
| Linux | `excal-linux` |
| macOS | `excal-macos` |
| Windows | `excal-windows.exe` |

**Linux / macOS** — make it executable and run:
```bash
chmod +x excal-*
./excal-linux        # or excal-macos
```

**Windows** — just run the `.exe`:
```
excal-windows.exe
```

### Run from source

Requires Python 3.8+ and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
git clone https://github.com/Rushice/excal.git
cd excal
uv run main.py
```

## Usage

run excal to see all command options
```
usage: ExCal [-h] [-i] {add,delete,view} ...

Expense Tracker CLI - Manage your personal expenses

positional arguments:
  {add,delete,view}     Available commands
    add                 Add a new expense
    delete              Delete an expense
    view                View all expenses

options:
  -h, --help            show this help message and exit
  -i, --interactive     Run in interactive mode

Examples:
  ExCal -i                                    # Interactive mode
  ExCal add 45.50 "Food & Dining" "Lunch"     # Add expense
  ExCal view                                  # View all expenses
  ExCal view -c "Food & Dining"               # View by category
  ExCal summary -p month                      # Monthly summary
  ExCal delete 5                              # Delete expense by ID
```

use -h tag to see how the command is used 
```
./ExCal add -h
usage: ExCal add [-h] [-d DATE] amount category description

positional arguments:
  amount
  category
  description

options:
  -h, --help            show this help message and exit
  -d, --date DATE       YYYY-MM-DD, default: today
```

## Configuration

The release contains a config file `config.toml` which you can use to modify your data folder and categories:

```toml
dataFolder = "expense-data"

categories = [
  "Food & Dining",
  "Transportation",
  "Shopping",
  "Entertainment",
  "Bills & Utilities",
  "Healthcare",
  "Education",
  "Travel",
  "Other"
]
```

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feat/my-feature`
3. Commit your changes: `git commit -m 'Add my feature'`
4. Push and open a Pull Request

## License

[MIT](LICENSE) © Isaac Choo
