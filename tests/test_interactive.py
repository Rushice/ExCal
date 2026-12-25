import re

import pytest

import config
import main


@pytest.fixture
def repl(tmp_path, monkeypatch, capsys):
    """Type lines into interactive mode and return what it printed to stdout and stderr."""
    (tmp_path / "config.toml").write_text(
        "database = 'excal.db'\n[categories]\nneeds = ['Food']\nwants = ['Fun']\n"
    )
    monkeypatch.setattr(config, "app_folder", lambda: tmp_path)

    def run(*lines, argv=()):
        remaining = iter(lines)

        def fake_input(prompt):
            line = next(remaining, EOFError)
            if isinstance(line, str):
                return line
            if line in (EOFError, KeyboardInterrupt):
                raise line()
            line()  # A function to run between commands
            return ""

        monkeypatch.setattr("builtins.input", fake_input)
        main.main(list(argv))
        assert next(remaining, None) is None, "stopped before reading every line"
        return capsys.readouterr()

    return run


def saved_descriptions(repl):
    """The descriptions a separate run lists for January 2024, in the order they were added."""
    out = repl(argv=["view", "-y", "2024", "-m", "1"]).out
    return re.findall(r"^\d+ .*\$\S+ +(.+)$", out, re.MULTILINE)


def test_commands_share_data(repl):
    out, err = repl(
        'add 12.50 Food "Mom\'s lunch" -d 2024-01-02',
        "add 5 Fun Game -d 2024-01-03",
        "delete 2",
        "view -y 2024 -m 1",
        "exit",
    )
    assert "Mom's lunch" in out
    assert "Total Expenses: $12.50" in out
    assert err == ""
    assert saved_descriptions(repl) == ["Mom's lunch"]


def test_editing_an_expense(repl):
    out, err = repl("add 5 Food Lunch -d 2024-01-02", "edit 1", "edit 1 --description \"Mom's lunch\"")
    assert "✓ Expense updated:\n1     2024-01-02" in out
    assert err == "Error: Nothing to change. Give a new amount, category, description or date\n"
    assert saved_descriptions(repl) == ["Mom's lunch"]


@pytest.mark.parametrize(
    "line, message",
    [
        ("add 5 Nope x", "Category Nope does not exist"),
        ("add lots Food x", "invalid float value"),
        ("add 5", "required"),
        ("nonsense", "invalid choice"),
        ("add 5 Food Mom's", "Unmatched quote"),
    ],
)
def test_mistakes_do_not_end_the_session(repl, line, message):
    out, err = repl(line, "categories")
    assert message in err
    assert "- Food (needs)" in out


def test_new_subscription_reaches_a_month_already_viewed(repl):
    out, _ = repl(
        "view -y 2024 -m 1",
        "subscriptions add 10 Fun Music 2023-05-01",
        "add 5 Food lunch -d 2024-01-02",
        "view -y 2024 -m 1",
    )
    assert out.index("No expenses recorded yet.") < out.index("Total Expenses: $15.00")


def test_changes_from_another_window_are_kept(repl):
    def add_elsewhere():
        main.main(["add", "1", "Food", "elsewhere", "-d", "2024-01-02"])

    repl("add 1 Food a -d 2024-01-02", add_elsewhere, "add 1 Food b -d 2024-01-03")
    assert saved_descriptions(repl) == ["a", "elsewhere", "b"]


def test_a_storage_error_does_not_end_the_session(repl, break_saves, database):
    out, err = repl("view", break_saves, "add 5 Food x", "categories")
    assert f"Error: Could not use the database {database}: disk full" in err
    assert "- Food (needs)" in out


def test_an_unusable_database_does_not_end_the_session(repl, database):
    database.write_text("not a database" * 100)
    out, err = repl("view", database.unlink, "add 5 Food lunch", "view")
    assert f"Error: Could not use the database {database}: file is not a database" in err
    assert "lunch" in out


@pytest.mark.parametrize("last", ["exit", "quit", " exit ", EOFError])
def test_ways_to_leave(repl, last):
    assert repl("", KeyboardInterrupt, last).err == ""


@pytest.mark.parametrize(
    "line, expected",
    [
        ("help", "subscriptions"),
        ("help", "piggybank"),
        ("help add", "--date"),
        ("help subscriptions add", "start date"),
        ("help edit", "stays the same"),
        ("help piggybank set", "balance"),
        ("help piggybank deposit", "negative"),
        ("help piggybank deposits set", "difference"),
    ],
)
def test_help(repl, line, expected):
    out, _ = repl(line, "exit")
    assert "usage:" in out
    assert expected in out
    assert "--interactive" not in out


def test_broken_config_is_reported_before_the_prompt(repl, tmp_path):
    (tmp_path / "config.toml").write_text("")
    with pytest.raises(ValueError, match="database must be set"):
        repl("exit")


@pytest.mark.parametrize("argv", [[], ["-i"]])
def test_starts_with_no_command_or_the_flag(repl, argv):
    assert "ExCal interactive mode" in repl("exit", argv=argv).out


def test_a_command_runs_once_without_a_prompt(repl):
    out = repl(argv=["categories"]).out
    assert "- Food (needs)" in out
    assert "interactive mode" not in out


def test_subscriptions_alone_lists_them(repl):
    out, _ = repl(
        "subscriptions",
        "subscriptions add 10 Fun Music 2023-05-01",
        "subscriptions",
    )
    assert "No subscriptions yet." in out
    assert out.count("Music") == 2  # The added message, then the list


def test_piggy_bank_commands(repl):
    out, err = repl(
        "piggybank",
        "piggybank set 2000",
        "piggybank deposit 500 -y 2024 -m 1",
        "piggybank deposit -100 -y 2024 -m 1",
        "piggybank deposits set 300 -y 2024 -m 1",
        "piggybank show",
        "help piggybank",
        "exit",
    )
    assert err == ""
    assert "Piggy bank balance: $0.00" in out
    assert "✓ Piggy bank balance set from $0.00 to $2,000.00" in out
    assert "✓ Deposited $500.00 into the piggy bank for 2024-01" in out
    assert "✓ Took $100.00 out of the piggy bank for 2024-01" in out
    assert "✓ Deposits set from $400.00 to $300.00 for 2024-01" in out
    assert "Piggy bank balance: $2,300.00" in out
    assert "piggybank [-h] {show,set,deposit,deposits}" in out


def test_piggy_bank_from_the_command_line(repl):
    repl(argv=["piggybank", "set", "12.5"])
    assert "Piggy bank balance: $12.50" in repl(argv=["piggybank"]).out


def test_paying_from_the_piggy_bank(repl):
    out, err = repl(
        "piggybank set 100",
        'add 30 Fun "Concert" -d 2024-01-02 --from-piggybank',
        'subscriptions add 5 Fun "Game" 2024-01-01 --from-piggybank',
        "piggybank",
        "exit",
    )
    assert "paid from the piggy bank" in out
    assert "Piggy bank balance: $70.00" in out
    assert "unrecognized arguments: --from-piggybank" in err
    assert "Added subscription" not in out
