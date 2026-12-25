"""
The exact output of each command, run through main as the command line would.

Each transcript is a session starting with no data. Lines starting with "$ " are
commands, and the lines after them are everything the command prints. Today is 2024-03-15.
"""

import shlex
import sqlite3
from contextlib import closing

import pytest

import config
import main
from errors import ExCalError

pytestmark = pytest.mark.usefixtures("fixed_now")

TRANSCRIPTS = {
    "expenses": """\
$ view
Creating database <app>/excal.db
Warning: No saved data for 2024-03. Skipped because nothing is tracked there.

No expenses recorded yet.
$ add 12.5 foo "Lunch out"

✓ Added $12.50 to Food on 2024-03-15
$ add 1200 Bills Rent -d 2024-03-01

✓ Added $1,200.00 to Bills on 2024-03-01
$ add 5 Fod x
Error: Category Fod does not exist. Did you mean Food?
$ add 0 Food x
Error: Amount must be at least 0.01
$ view

ID    Date         Category             Amount     Description
--------------------------------------------------------------------------------
1     2024-03-15   Food                 $12.50      Lunch out
2     2024-03-01   Bills                $1,200.00   Rent
--------------------------------------------------------------------------------
Total Expenses: $1,212.50
$ view -s amount -r

ID    Date         Category             Amount     Description
--------------------------------------------------------------------------------
2     2024-03-01   Bills                $1,200.00   Rent
1     2024-03-15   Food                 $12.50      Lunch out
--------------------------------------------------------------------------------
Total Expenses: $1,212.50
$ view -c Food

ID    Date         Category             Amount     Description
--------------------------------------------------------------------------------
1     2024-03-15   Food                 $12.50      Lunch out
--------------------------------------------------------------------------------
Total Expenses: $12.50
$ view -c Travel

No matching expenses.
$ view -c Nope
Error: Category Nope does not exist. Use 'categories' to list them
$ delete 9
Error: No expense with ID 9
$ delete 1
✓ Expense deleted successfully!
$ view

ID    Date         Category             Amount     Description
--------------------------------------------------------------------------------
2     2024-03-01   Bills                $1,200.00   Rent
--------------------------------------------------------------------------------
Total Expenses: $1,200.00
""",
    "editing": """\
$ add 12.5 Food "Lunch out"
Creating database <app>/excal.db

✓ Added $12.50 to Food on 2024-03-15
$ edit 1 -a 1300
✓ Expense updated:
1     2024-03-15   Food                 $1,300.00   Lunch out
$ edit 1 --amount 13 --category trav --description Train --date 2024-04-02
✓ Expense updated:
1     2024-04-02   Travel               $13.00      Train
$ edit 1 -c Bills -d 10
✓ Expense updated:
1     2024-03-10   Bills                $13.00      Train
$ edit 1
Error: Nothing to change. Give a new amount, category, description or date
$ edit 9 -a 5
Error: No expense with ID 9
$ edit 1 -a 0
Error: Amount must be at least 0.01
$ edit 1 -c Fod
Error: Category Fod does not exist. Did you mean Food?
$ edit 1 -d 2024-02-30
Error: Invalid date '2024-02-30'. Use YYYY-MM-DD, MM-DD or DD
$ piggybank set 100
✓ Piggy bank balance set from $0.00 to $100.00
$ add 80 Travel Flights --from-piggybank

✓ Added $80.00 to Travel on 2024-03-15, paid from the piggy bank
$ edit 2 -a 100.01
Error: Can't pay $20.01 more from the piggy bank: there is only $20.00 in the piggy bank
$ edit 2 -a 95
✓ Expense updated:
2     2024-03-15   Travel               $95.00      Flights (paid from piggy bank)
$ piggybank
Piggy bank balance: $5.00
$ view

ID    Date         Category             Amount     Description
--------------------------------------------------------------------------------
1     2024-03-10   Bills                $13.00      Train
2     2024-03-15   Travel               $95.00      Flights (paid from piggy bank)
--------------------------------------------------------------------------------
Total Expenses: $108.00
Budgeted: $13.00
""",
    "warnings": """\
$ add 10 Food jan -d 2024-01-02
Creating database <app>/excal.db

✓ Added $10.00 to Food on 2024-01-02
$ add 20 Food jun -d 2024-06-02

✓ Added $20.00 to Food on 2024-06-02
$ view -m 2
Warning: No saved data for 2024-02. Skipped because nothing is tracked there.

No expenses recorded yet.
$ view -m 4
Warning: No saved data for 2024-04. Skipped because it is in the future.

No expenses recorded yet.
$ view -y 2024
Warning: No saved data for 2024-02 to 2024-03. Skipped because nothing is tracked there.

ID    Date         Category             Amount     Description
--------------------------------------------------------------------------------
1     2024-01-02   Food                 $10.00      jan
2     2024-06-02   Food                 $20.00      jun
--------------------------------------------------------------------------------
Total Expenses: $30.00
$ view --from 2024-01-01 --to 2024-07-31
Warning: No saved data for 2024-02 to 2024-03. Skipped because nothing is tracked there.
Warning: No saved data for 2024-04 to 2024-05, 2024-07. Skipped because it is in the future.

ID    Date         Category             Amount     Description
--------------------------------------------------------------------------------
1     2024-01-02   Food                 $10.00      jan
2     2024-06-02   Food                 $20.00      jun
--------------------------------------------------------------------------------
Total Expenses: $30.00
$ view --from 2024-02-01 -c Fun
Warning: No saved data for 2024-02 to 2024-03. Skipped because nothing is tracked there.

No matching expenses.
$ summary -m 2
Warning: No saved data for 2024-02. Skipped because nothing is tracked there.

No expenses recorded for 2024-02.
$ summary -y 2024
Warning: No saved data for 2024-02 to 2024-03. Skipped because nothing is tracked there.

Summary for 2024:
Total Expenses: $30.00
Salary: $0.00
Remaining Budget: -$30.00

Category                         Amount  % of expenses
------------------------------------------------------
Needs                            $30.00         100.0%
  Food                           $30.00         100.0%
Wants                             $0.00           0.0%
Savings                           $0.00           0.0%
$ salary -a 1000 -m 1
✓ Salary set from $0.00 to $1,000.00 for 2024-01
$ summary -y 2024
Warning: No saved data for 2024-02 to 2024-03. Skipped because nothing is tracked there.
Warning: No salary set for 2024-06. Goals and remaining budget will look worse than they are.

Summary for 2024:
Total Expenses: $30.00
Salary: $1,000.00
Remaining Budget: $970.00

Category                         Amount    % of salary    Goal  Compared with goal
----------------------------------------------------------------------------------
Needs                            $30.00           3.0%     50%  $470.00 left
  Food                           $30.00           3.0%
Wants                             $0.00           0.0%     30%  $300.00 left
Savings                         $970.00          97.0%     20%  $770.00 above
  Remaining budget              $970.00          97.0%
""",
    "warnings are shown before a later error": """\
$ add 10 Food jan -d 2024-01-02
Creating database <app>/excal.db

✓ Added $10.00 to Food on 2024-01-02
$ salary -a 1000 -m 3
✓ Salary set from $0.00 to $1,000.00 for 2024-03
$ view -y 2024 -c Nope
Warning: No saved data for 2024-02. Skipped because nothing is tracked there.
Error: Category Nope does not exist. Use 'categories' to list them
$ drop piggy_bank balance_cents
$ summary -y 2024
Warning: No saved data for 2024-02. Skipped because nothing is tracked there.
Warning: No salary set for 2024-01. Goals and remaining budget will look worse than they are.
Error: Could not use the database <app>/excal.db: no such column: balance_cents
$ drop expenses amount_cents
$ view -y 2024
Warning: No saved data for 2024-02. Skipped because nothing is tracked there.
Error: Could not use the database <app>/excal.db: no such column: amount_cents
$ view --from 2024-01-01
Warning: No saved data for 2024-02. Skipped because nothing is tracked there.
Error: Could not use the database <app>/excal.db: no such column: amount_cents
$ summary -y 2024
Warning: No saved data for 2024-02. Skipped because nothing is tracked there.
Error: Could not use the database <app>/excal.db: no such column: amount_cents
""",
    "summary against goals": """\
$ salary
Creating database <app>/excal.db

Salary for 2024-03: $0.00
$ salary -a 4000
✓ Salary set from $0.00 to $4,000.00 for 2024-03
$ salary

Salary for 2024-03: $4,000.00
$ piggybank set 3000
✓ Piggy bank balance set from $0.00 to $3,000.00
$ piggybank deposit 500
✓ Deposited $500.00 into the piggy bank for 2024-03. Deposited this month: $500.00
$ add 1500 Bills Rent

✓ Added $1,500.00 to Bills on 2024-03-15
$ add 300.25 Food Groceries

✓ Added $300.25 to Food on 2024-03-15
$ add 1200 Fun Console

✓ Added $1,200.00 to Fun on 2024-03-15
$ add 100 Stocks ETF

✓ Added $100.00 to Stocks on 2024-03-15
$ add 2500 Travel Flights --from-piggybank

✓ Added $2,500.00 to Travel on 2024-03-15, paid from the piggy bank
$ add 9999 Travel Hotel --from-piggybank
Error: Can't pay $9,999.00 from the piggy bank: there is only $1,000.00 in the piggy bank
$ view

ID    Date         Category             Amount     Description
--------------------------------------------------------------------------------
1     2024-03-15   Bills                $1,500.00   Rent
2     2024-03-15   Food                 $300.25     Groceries
3     2024-03-15   Fun                  $1,200.00   Console
4     2024-03-15   Stocks               $100.00     ETF
5     2024-03-15   Travel               $2,500.00   Flights (paid from piggy bank)
--------------------------------------------------------------------------------
Total Expenses: $5,600.25
Budgeted: $3,100.25
Piggy-banked: $500.00
$ summary

Summary for 2024-03:
Total Expenses: $3,100.25
Salary: $4,000.00
Remaining Budget: $399.75

Category                         Amount    % of salary    Goal  Compared with goal
----------------------------------------------------------------------------------
Needs                         $1,800.25          51.4%     50%  $50.25 over
  Bills                       $1,500.00          42.9%
  Food                          $300.25           8.6%
Wants                         $1,200.00          34.3%     30%  $150.00 over
  Fun                         $1,200.00          34.3%
Savings                         $499.75          14.3%     20%  $200.25 short
  Stocks                        $100.00           2.9%
  Remaining budget              $399.75          11.4%

Piggy bank:
Deposited: $500.00
Spent: $2,500.00
Balance: $1,000.00
$ summary -y 2024 -m 3

Summary for 2024-03:
Total Expenses: $3,100.25
Salary: $4,000.00
Remaining Budget: $399.75

Category                         Amount    % of salary    Goal  Compared with goal
----------------------------------------------------------------------------------
Needs                         $1,800.25          51.4%     50%  $50.25 over
  Bills                       $1,500.00          42.9%
  Food                          $300.25           8.6%
Wants                         $1,200.00          34.3%     30%  $150.00 over
  Fun                         $1,200.00          34.3%
Savings                         $499.75          14.3%     20%  $200.25 short
  Stocks                        $100.00           2.9%
  Remaining budget              $399.75          11.4%

Piggy bank:
Deposited: $500.00
Spent: $2,500.00
Balance: $1,000.00
""",
    "summary without a salary": """\
$ add 30 Food a
Creating database <app>/excal.db

✓ Added $30.00 to Food on 2024-03-15
$ add 10 Fun b

✓ Added $10.00 to Fun on 2024-03-15
$ summary

Summary for 2024-03:
Total Expenses: $40.00
Salary: $0.00
Remaining Budget: -$40.00

Category                         Amount  % of expenses
------------------------------------------------------
Needs                            $30.00          75.0%
  Food                           $30.00          75.0%
Wants                            $10.00          25.0%
  Fun                            $10.00          25.0%
Savings                           $0.00           0.0%
$ summary -y 2023
Warning: No saved data for 2023-01 to 2023-12. Skipped because nothing is tracked there.

No expenses recorded for 2023.
""",
    "piggy bank": """\
$ piggybank
Creating database <app>/excal.db
Piggy bank balance: $0.00
$ piggybank set 2000
✓ Piggy bank balance set from $0.00 to $2,000.00
$ piggybank set -1
Error: Amount must be 0 or more
$ piggybank deposit 500
✓ Deposited $500.00 into the piggy bank for 2024-03. Deposited this month: $500.00
$ piggybank deposit -100 -m 3
✓ Took $100.00 out of the piggy bank for 2024-03. Deposited this month: $400.00
$ piggybank deposit -1000
Error: Can't take $1,000.00 out of 2024-03's deposits: only $400.00 was deposited
$ piggybank deposits set 300
✓ Deposits set from $400.00 to $300.00 for 2024-03
$ piggybank show
Piggy bank balance: $2,300.00
$ view

No expenses recorded yet.
Piggy-banked: $300.00
$ summary

Summary for 2024-03:
Total Expenses: $0.00
Salary: $0.00
Remaining Budget: -$300.00

Category                         Amount  % of expenses
------------------------------------------------------
Needs                             $0.00           0.0%
Wants                             $0.00           0.0%
Savings                           $0.00           0.0%

Piggy bank:
Deposited: $300.00
Spent: $0.00
Balance: $2,300.00
""",
    "subscriptions": """\
$ subscriptions
Creating database <app>/excal.db
No subscriptions yet.
$ subscriptions add 98 Bills Gym 2024-01-31
✓ Added subscription Gym: $98.00 in Bills, starting 2024-01-31
$ subscriptions add 1200.5 fun Music 2023-05-01
✓ Added subscription Music: $1,200.50 in Fun, starting 2023-05-01
$ subscriptions list
Subscriptions:
1     2024-01-31   Bills                $98.00      Gym
2     2023-05-01   Fun                  $1,200.50   Music
$ subscriptions update 1 50 Food Meals 2024-02-01
✓ Updated subscription Meals: $50.00 in Food, starting 2024-02-01
$ subscriptions update 5 50 Food Meals 2024-02-01
Error: Subscription with ID 5 does not exist.
$ subscriptions delete 2
✓ Deleted subscription Music: $1,200.50 in Fun, starting 2023-05-01
$ subscriptions delete 2
Error: Subscription with ID 2 does not exist.
$ subscriptions
Subscriptions:
1     2024-02-01   Food                 $50.00      Meals
""",
    "categories": """\
$ categories
Creating database <app>/excal.db
Categories:
- Food (needs)
- Bills (needs)
- Fun (wants)
- Travel (wants)
- Stocks (savings)
""",
}


@pytest.fixture
def replay(tmp_path, database, monkeypatch, capsys):
    """Run the commands of a transcript and return the transcript they really produce."""
    (tmp_path / "config.toml").write_text(
        "database = 'excal.db'\n[categories]\nneeds = ['Food', 'Bills']\n"
        "wants = ['Fun', 'Travel']\nsavings = ['Stocks']\n"
    )
    monkeypatch.setattr(config, "app_folder", lambda: tmp_path)

    def run(transcript):
        produced = ""
        for line in transcript.splitlines():
            if not line.startswith("$ "):
                continue
            words = shlex.split(line[2:])
            produced += line + "\n"
            if words[0] == "drop":  # Not a command: breaks the database
                with closing(sqlite3.connect(database)) as connection:
                    connection.execute(f"ALTER TABLE {words[1]} DROP COLUMN {words[2]}")
                continue
            try:
                main.main(words)
                error = ""
            except ExCalError as e:
                error = f"Error: {e}\n"
            captured = capsys.readouterr()
            assert captured.err == ""
            produced += (captured.out + error).replace(str(tmp_path), "<app>")
        return produced

    return run


@pytest.mark.parametrize("name", TRANSCRIPTS)
def test_output_is_exactly(replay, name):
    assert replay(TRANSCRIPTS[name]) == TRANSCRIPTS[name]


@pytest.mark.parametrize(
    "command",
    [
        "add 5 Food x",
        "edit 1 -a 5",
        "delete 1",
        "salary -a 5",
        "piggybank set 5",
        "piggybank deposit 5",
        "piggybank deposits set 5",
        "subscriptions add 5 Food x 2024-01-01",
        "subscriptions update 1 5 Food x 2024-01-01",
        "subscriptions delete 1",
    ],
)
def test_a_failed_save_never_prints_success(replay, break_saves, command):
    replay("$ add 1 Food kept\n$ subscriptions add 1 Food kept 2024-01-01\n")
    break_saves()
    output = replay(f"$ {command}")
    assert "disk full" in output
    assert "✓" not in output


def test_a_new_database_gets_its_folder_and_is_announced_once(replay, tmp_path):
    folder = tmp_path / "new" / "folder"
    config_path = tmp_path / "config.toml"
    config_path.write_text(config_path.read_text().replace("excal.db", "new/folder/my.db"))
    message = "Creating database <app>/new/folder/my.db"
    assert message in replay("$ add 5 Food x")
    assert "Creating" not in replay("$ view")
    assert [path.name for path in folder.iterdir()] == ["my.db"]


def test_an_upgrade_is_announced_once_with_the_path_of_the_copy(replay, version_1_database):
    assert "Creating" not in (output := replay("$ piggybank"))
    assert output == (
        "$ piggybank\n"
        "Upgraded the database <app>/excal.db. "
        "A copy from before the upgrade is at <app>/excal-v1-2024-03-15.db\n"
        "Piggy bank balance: $75.50\n"
    )
    assert "Upgraded" not in replay("$ piggybank")


def test_a_database_that_cannot_be_created_gives_a_clear_error(replay, tmp_path):
    config_path = tmp_path / "config.toml"
    config_path.write_text(config_path.read_text().replace("excal.db", "config.toml/my.db"))
    assert "Error: Could not create the folder for the database <app>/config.toml/my.db" in (
        replay("$ view")
    )


@pytest.mark.parametrize("command", ["add 5 Food x", "view", "delete 99", "view -c Nope"])
def test_the_database_is_closed_after_every_command(replay, tmp_path, command):
    replay(f"$ {command}")
    # SQLite removes the files it keeps beside the database when it is closed
    assert sorted(path.name for path in tmp_path.iterdir()) == ["config.toml", "excal.db"]


@pytest.mark.parametrize("option", ["-m 3", "-y 2024"])
def test_delete_refuses_a_month_or_year(replay, capsys, option):
    replay("$ add 5 Food kept")
    with pytest.raises(SystemExit) as error:
        main.main(["delete", "1", *option.split()])
    assert error.value.code == 2
    assert f"unrecognized arguments: {option}" in capsys.readouterr().err
    assert "kept" in replay("$ view")


def test_edit_cannot_change_what_paid_for_an_expense(replay, capsys):
    replay("$ add 5 Food kept")
    with pytest.raises(SystemExit) as error:
        main.main(["edit", "1", "-a", "6", "--from-piggybank"])
    assert error.value.code == 2
    assert "unrecognized arguments: --from-piggybank" in capsys.readouterr().err
    assert "$5.00" in replay("$ view")


@pytest.mark.parametrize("command", ["add 1e300 Food x", "piggybank set 1e17", "add 5 Food '\udcff'"])
def test_values_the_database_cannot_hold_are_refused(replay, command):
    output = replay(f"$ {command}")
    assert "Error: " in output
    assert "✓" not in output
    assert "No saved data for 2024-03" in replay("$ view")


def test_views_work_while_another_program_is_saving(replay, database):
    replay("$ add 5 Food lunch")
    with closing(sqlite3.connect(database, isolation_level=None)) as other:
        other.execute("BEGIN EXCLUSIVE")
        other.execute("DELETE FROM expenses")
        assert "lunch" in replay("$ view")
