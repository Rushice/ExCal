"""Databases that ExCal can't use, and ones it shares with another program."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier, Timer

import pytest

import config
import main
import store
from errors import ExCalError


def not_a_database(path):
    path.write_text("Dear diary, this is not a database.\n" * 100)


def another_programs_database(path):
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("CREATE TABLE songs (title TEXT)")


def another_programs_wal_database(path):
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("CREATE TABLE songs (title TEXT)")


def another_programs_unfinished_wal_database(path):
    """One whose program stopped before moving its latest changes into the main file."""
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.setconfig(sqlite3.SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE)
        connection.execute("CREATE TABLE songs (title TEXT)")


def newer_database(path):
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("CREATE TABLE months (month TEXT)")
        connection.execute("PRAGMA user_version = 2")


@pytest.mark.parametrize(
    "create, message",
    [
        (not_a_database, "file is not a database"),
        (another_programs_database, "belongs to another program"),
        (another_programs_wal_database, "belongs to another program"),
        (another_programs_unfinished_wal_database, "belongs to another program"),
        (newer_database, "newer version of ExCal"),
    ],
)
def test_an_unusable_database_is_refused_and_left_unchanged(
    make_tracker, database, tmp_path, create, message
):
    def contents():
        # SQLite may rebuild the -shm file, which only holds locks and an index
        return {p.name: p.read_bytes() for p in tmp_path.iterdir() if p.suffix != ".db-shm"}

    create(database)
    before = contents()
    with pytest.raises(ExCalError, match=message) as error:
        make_tracker()
    assert str(database) in str(error.value)
    assert contents() == before
    assert (tmp_path / "excal.db-shm").exists() == ("excal.db-wal" in before)


def test_an_empty_file_becomes_a_new_database(make_tracker, database):
    database.touch()
    make_tracker().add_expense(5, "Food", "lunch", "2024-01-02")
    assert len(make_tracker().view_all_expenses("2024", "1").rows) == 1


# ── sharing ───────────────────────────────────────────────────────────────────


@pytest.fixture
def other_program(make_tracker, database):
    """Another program's connection to a database that already exists."""
    make_tracker()
    connection = sqlite3.connect(database, isolation_level=None, check_same_thread=False)
    with closing(connection):
        yield connection


def descriptions(tracker):
    return [e.description for _, e in tracker.view_all_expenses("2024", "1").rows]


def test_two_open_runs_keep_each_others_changes(make_tracker):
    first, second = make_tracker(), make_tracker()
    first.add_expense(1, "Food", "a", "2024-01-02")
    second.add_expense(1, "Food", "b", "2024-01-02")
    first.add_expense(1, "Food", "c", "2024-01-02")
    second.delete_expense(1)
    assert descriptions(first) == descriptions(second) == ["b", "c"]


def test_two_open_runs_cannot_spend_the_same_piggy_bank_money(make_tracker):
    first, second = make_tracker(), make_tracker()
    first.piggy_bank.set_balance(100)
    assert second.piggy_bank.balance == 100
    first.add_expense(80, "Food", "a", "2024-01-02", from_piggy_bank=True)
    with pytest.raises(ExCalError, match=r"only \$20.00 in the piggy bank"):
        second.add_expense(80, "Food", "b", "2024-01-02", from_piggy_bank=True)
    assert descriptions(second) == ["a"]
    assert second.piggy_bank.balance == 20


def test_a_purchase_waits_for_one_being_saved_before_checking_the_balance(
    make_tracker, other_program
):
    tracker = make_tracker()
    tracker.piggy_bank.set_balance(100)
    other_program.execute("BEGIN IMMEDIATE")
    other_program.execute("UPDATE piggy_bank SET balance_cents = 2000")
    finish = Timer(0.3, other_program.execute, ["COMMIT"])
    finish.start()
    with pytest.raises(ExCalError, match=r"only \$20.00 in the piggy bank"):
        tracker.add_expense(80, "Food", "b", "2024-01-02", from_piggy_bank=True)
    finish.join()
    assert tracker.piggy_bank.balance == 20


@pytest.mark.parametrize(
    "save",
    [
        lambda t: t.add_expense(5, "Food", "refused", "2024-01-02"),
        lambda t: t.delete_expense(1),
        lambda t: t.deposit(5, "2024", "1"),
        lambda t: t.piggy_bank.set_balance(5),
        lambda t: t.subscriptions_manager.add_subscription(5, "Food", "Tea", "2024-01-01"),
    ],
)
def test_a_database_that_stays_busy_is_reported_and_nothing_is_saved(
    make_tracker, other_program, database, monkeypatch, save
):
    make_tracker().add_expense(1, "Food", "kept", "2024-01-02")
    monkeypatch.setattr(store, "BUSY_TIMEOUT", 0.05)
    tracker = make_tracker()
    other_program.execute("BEGIN IMMEDIATE")
    with pytest.raises(ExCalError, match="is busy.* Nothing was saved") as error:
        save(tracker)
    assert str(database) in str(error.value)
    other_program.execute("ROLLBACK")

    assert descriptions(make_tracker()) == ["kept"]
    assert make_tracker().piggy_bank.balance == 0
    assert make_tracker().subscriptions_manager.subscriptions == []


@pytest.mark.parametrize("report", ["view_all_expenses", "view_summary"])
def test_a_report_leaves_out_what_is_saved_while_it_reads(make_tracker, monkeypatch, report):
    make_tracker().add_expense(40, "Food", "lunch", "2024-01-02")
    make_tracker().deposit(100, "2024", "1")
    tracker, other = make_tracker(), make_tracker()
    read_deposits = tracker.store.get_deposits

    def save_elsewhere_first(month):
        # The report has read the expenses by now, but not the deposits or balance
        monkeypatch.undo()
        other.add_expense(5, "Food", "late", "2024-01-03")
        other.deposit(500, "2024", "1")
        return read_deposits(month)

    monkeypatch.setattr(tracker.store, "get_deposits", save_elsewhere_first)
    during, after = (getattr(tracker, report)("2024", "1") for _ in range(2))
    assert (during.total, after.total) == (40, 45)
    if report == "view_summary":
        during, after = during.piggy_bank, after.piggy_bank
        assert (during.balance, after.balance) == (100, 600)
    assert (during.deposited, after.deposited) == (100, 600)


def test_creating_a_database_waits_for_another_program_starting_on_it(make_tracker, database):
    other = sqlite3.connect(database, isolation_level=None, check_same_thread=False)
    with closing(other):
        other.execute("BEGIN IMMEDIATE")
        finish = Timer(0.3, other.execute, ["COMMIT"])
        finish.start()
        make_tracker().add_expense(5, "Food", "lunch", "2024-01-02")
        finish.join()
    assert descriptions(make_tracker()) == ["lunch"]


def test_programs_creating_the_same_database_at_once_share_it(
    make_tracker, database, monkeypatch, tmp_path, capsys
):
    monkeypatch.setattr(config, "app_folder", lambda: tmp_path)
    programs = 8
    for _ in range(5):
        database.unlink(missing_ok=True)
        start = Barrier(programs)

        def run(number):
            start.wait()
            main.main(["add", "1", "Food", f"from {number}", "-d", "2024-01-02"])

        with ThreadPoolExecutor(programs) as pool:
            list(pool.map(run, range(programs)))
        assert capsys.readouterr().out.count("Creating database") == 1
        main.main(["view", "-y", "2024", "-m", "1"])
        assert capsys.readouterr().out.count("from ") == programs
