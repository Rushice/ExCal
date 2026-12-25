"""Databases that ExCal can't use, and ones it shares with another program."""

import shutil
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier, Timer

import pytest

import config
import main
import store
from errors import ExCalError


def files(path):
    """The database file and any neighbours SQLite would use with it, except for the -shm file."""
    # SQLite may rebuild that one, which only holds locks and an index
    neighbours = path.parent.glob(f"{path.name}*")
    return {p: p.read_bytes() for p in neighbours if not p.name.endswith("-shm")}


def stop_partway_through_saving(path):
    """Leave the files as a crash would after part of a big change has reached the main file."""
    with closing(sqlite3.connect(path, isolation_level=None)) as connection:
        assert connection.execute("PRAGMA journal_mode = DELETE").fetchone() == ("delete",)
        connection.execute("PRAGMA cache_size = 1")
        connection.execute("BEGIN")
        connection.execute("CREATE TABLE unfinished (text TEXT)")
        connection.execute("INSERT INTO unfinished VALUES (?)", ["x" * 100_000])
        left_behind = files(path)
    committed = files(path)
    assert left_behind.keys() - committed.keys() == {path.with_name(f"{path.name}-journal")}
    assert left_behind[path] != committed[path]
    restore(left_behind)


def restore(contents):
    for path, data in contents.items():
        path.write_bytes(data)


def not_a_database(path):
    path.write_text("Dear diary, this is not a database.\n" * 100)


def text_beside_an_unrelated_wal_file(path):
    not_a_database(path)
    path.with_name(f"{path.name}-wal").write_text("Walnuts")


def text_beside_an_unrelated_journal_file(path):
    not_a_database(path)
    path.with_name(f"{path.name}-journal").write_text("Dear journal")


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


def another_programs_half_saved_database(path):
    another_programs_database(path)
    stop_partway_through_saving(path)


def another_programs_wal_database_with_a_broken_header(path):
    another_programs_wal_database(path)
    with closing(sqlite3.connect(path)) as connection:
        connection.setconfig(sqlite3.SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE)
        connection.execute("INSERT INTO songs VALUES ('Help!')")
        connection.commit()
    path.write_bytes(b"Broken" + path.read_bytes()[6:])


def another_programs_database_at_version_1(path):
    another_programs_database(path)
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("PRAGMA user_version = 1")


def another_programs_database_at_version_2(path):
    """One with only the tables that ExCal had at version 1."""
    shutil.copyfile(Path(__file__).with_name("version_1.sqlite"), path)
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("PRAGMA user_version = 2")


def newer_database(path):
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("CREATE TABLE months (month TEXT)")
        connection.execute("PRAGMA user_version = 3")


def newer_half_saved_database(path):
    newer_database(path)
    stop_partway_through_saving(path)


@pytest.mark.parametrize(
    "create, message",
    [
        (not_a_database, "file is not a database"),
        (text_beside_an_unrelated_wal_file, "file is not a database"),
        (text_beside_an_unrelated_journal_file, "file is not a database"),
        (another_programs_wal_database_with_a_broken_header, "file is not a database"),
        (another_programs_database, "belongs to another program"),
        (another_programs_wal_database, "belongs to another program"),
        (another_programs_unfinished_wal_database, "belongs to another program"),
        (another_programs_half_saved_database, "belongs to another program"),
        (another_programs_database_at_version_1, "belongs to another program"),
        (another_programs_database_at_version_2, "belongs to another program"),
        (newer_database, "newer version of ExCal"),
        (newer_half_saved_database, "newer version of ExCal"),
    ],
)
def test_an_unusable_database_is_refused_and_left_unchanged(
    make_tracker, database, create, message
):
    create(database)
    before = files(database)
    with pytest.raises(ExCalError, match=message) as error:
        make_tracker()
    assert str(database) in str(error.value)
    assert files(database) == before
    had_wal = database.with_name("excal.db-wal") in before
    assert had_wal or not database.with_name("excal.db-shm").exists()


def test_an_empty_file_becomes_a_new_database(make_tracker, database):
    database.touch()
    make_tracker().add_expense(5, "Food", "lunch", "2024-01-02")
    assert len(make_tracker().view_all_expenses("2024", "1").rows) == 1


def test_changes_left_in_the_wal_file_by_a_crash_are_kept(make_tracker, database):
    tracker = make_tracker()
    tracker.add_expense(5, "Food", "lunch", "2024-01-02")
    left_behind = files(database)
    tracker.store.close()
    # The version in the main file's header is out of date
    assert left_behind[database][60:64] == bytes(4)
    restore(left_behind)
    assert descriptions(make_tracker()) == ["lunch"]


def test_a_change_left_half_saved_by_a_crash_is_undone(make_tracker, database):
    tracker = make_tracker()
    tracker.add_expense(5, "Food", "lunch", "2024-01-02")
    tracker.store.close()
    stop_partway_through_saving(database)
    make_tracker().add_expense(5, "Food", "dinner", "2024-01-02")
    assert descriptions(make_tracker()) == ["lunch", "dinner"]
    assert not database.with_name("excal.db-journal").exists()


# ── sharing ───────────────────────────────────────────────────────────────────


@pytest.fixture
def other_program(make_tracker, database):
    """Another program's connection to a database that already exists."""
    make_tracker()
    connection = sqlite3.connect(database, isolation_level=None, check_same_thread=False)
    with closing(connection):
        yield connection


def descriptions(tracker):
    return [e.description for e in tracker.view_all_expenses("2024", "1").rows]


def test_two_open_runs_keep_each_others_changes(make_tracker):
    first, second = make_tracker(), make_tracker()
    first.add_expense(1, "Food", "a", "2024-01-02")
    second.add_expense(1, "Food", "b", "2024-01-02")
    first.add_expense(1, "Food", "c", "2024-01-02")
    second.delete_expense(1)
    first.deposit(10, "2024", "1")
    second.deposit(5, "2024", "1")
    second.set_salary(100, "2024", "1")
    for run in (first, second):
        assert descriptions(run) == ["b", "c"]
        assert run.view_all_expenses("2024", "1").deposited == run.piggy_bank.balance == 15
        assert run.view_salary("2024", "1").amount == 100


def test_two_open_runs_cannot_spend_the_same_piggy_bank_money(make_tracker):
    first, second = make_tracker(), make_tracker()
    first.piggy_bank.set_balance(100)
    assert second.piggy_bank.balance == 100
    first.add_expense(80, "Food", "a", "2024-01-02", from_piggy_bank=True)
    with pytest.raises(ExCalError, match=r"only \$20.00 in the piggy bank"):
        second.add_expense(80, "Food", "b", "2024-01-02", from_piggy_bank=True)
    assert descriptions(second) == ["a"]
    assert second.piggy_bank.balance == 20


def test_a_piggy_bank_purchase_waits_for_one_being_saved_before_checking_the_balance(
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
        lambda t: t.edit_expense(1, description="refused"),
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


# ── upgrades ──────────────────────────────────────────────────────────────────


def assert_has_version_1_data(tracker):
    january, february = (tracker.view_all_expenses("2024", month) for month in ("1", "2"))
    assert [(e.id, e.date, e.amount, e.description, e.from_piggy_bank) for e in january.rows] == [
        (1, "2024-01-02", 12.34, "lunch", False),
        (2, "2024-01-03", 40, "party", True),
    ]
    assert [(e.id, e.amount, e.description) for e in february.rows] == [(3, 30, "Phone")]
    assert (january.deposited, february.deposited) == (100, 0)
    assert tracker.view_salary("2024", "1").amount == 4000
    assert tracker.view_salary("2024", "2").amount == 4100
    subscriptions = tracker.subscriptions_manager.subscriptions
    assert [(s.id, s.amount, s.description, s.date) for s in subscriptions] == [
        (1, 30, "Phone", "2024-02-01")
    ]
    assert tracker.piggy_bank.balance == 75.5


def copies(database):
    """The copies made by upgrades, with any files left beside them."""
    return sorted(database.parent.glob("*-v*"))


def version(path):
    with closing(sqlite3.connect(path)) as connection:
        return connection.execute("PRAGMA user_version").fetchone()[0]


def test_an_older_database_is_upgraded_and_keeps_everything(make_tracker, version_1_database):
    assert_has_version_1_data(make_tracker())
    assert version(version_1_database) == 2
    tracker = make_tracker()
    assert_has_version_1_data(tracker)
    # The highest IDs were deleted, and still aren't used again
    tracker.add_expense(5, "Food", "new", "2024-01-04")
    assert [e.id for e in tracker.view_all_expenses("2024", "1").rows] == [1, 2, 5]
    tracker.subscriptions_manager.add_subscription(5, "Food", "new", "2024-01-01")
    assert [s.id for s in tracker.subscriptions_manager.subscriptions] == [1, 3]


def test_a_new_database_is_at_the_latest_version_and_has_no_copy(make_tracker, database):
    make_tracker()
    assert version(database) == 2
    make_tracker()
    assert not copies(database)


def test_an_upgrade_first_copies_the_database(make_tracker, version_1_database, fixed_now):
    store = make_tracker().store
    [copy] = copies(version_1_database)
    assert copy == store.backup == version_1_database.with_name("excal-v1-2024-03-15.db")
    assert not store.created
    assert version(copy) == 1
    # Going back to it works
    store.close()
    copy.replace(version_1_database)
    assert_has_version_1_data(make_tracker())


def test_the_copy_never_replaces_a_file(make_tracker, version_1_database, fixed_now):
    first, second, third = (
        version_1_database.with_name(f"excal-v1-2024-03-15{suffix}.db") for suffix in ("", "-2", "-3")
    )
    first.write_text("Mine")
    second.with_name(f"{second.name}-journal").write_text("Left behind")
    assert make_tracker().store.backup == third
    assert first.read_text() == "Mine"
    assert second.with_name(f"{second.name}-journal").read_text() == "Left behind"
    assert not second.exists()


def test_the_copy_has_changes_that_a_crash_left_in_the_wal_file(make_tracker, version_1_database):
    with closing(sqlite3.connect(version_1_database)) as connection:
        connection.execute("UPDATE expenses SET description = 'late lunch' WHERE id = 1")
        connection.commit()
        left_behind = files(version_1_database)
    assert b"late lunch" not in left_behind[version_1_database]
    restore(left_behind)
    tracker = make_tracker()
    assert descriptions(tracker) == ["late lunch", "party"]
    tracker.store.close()
    tracker.store.backup.replace(version_1_database)
    assert descriptions(make_tracker()) == ["late lunch", "party"]


def test_an_older_database_left_half_saved_by_a_crash_is_upgraded(make_tracker, version_1_database):
    stop_partway_through_saving(version_1_database)
    assert_has_version_1_data(make_tracker())
    assert version(version_1_database) == 2


def test_only_the_owner_can_read_the_copy_of_a_private_database(make_tracker, version_1_database):
    version_1_database.chmod(0o600)
    assert make_tracker().store.backup.stat().st_mode & 0o777 == 0o600


def test_a_database_that_cannot_be_copied_is_not_upgraded(make_tracker, version_1_database):
    # Another program has it open, so SQLite doesn't need to add any files itself
    with closing(sqlite3.connect(version_1_database)) as connection:
        connection.execute("SELECT * FROM months").fetchall()
        folder = version_1_database.parent
        folder.chmod(0o555)
        try:
            with pytest.raises(ExCalError, match="Could not copy .*not upgraded.*Permission denied"):
                make_tracker()
        finally:
            folder.chmod(0o755)
    assert version(version_1_database) == 1
    assert_has_version_1_data(make_tracker())


def test_a_failed_step_undoes_the_whole_upgrade(make_tracker, version_1_database, monkeypatch):
    with monkeypatch.context() as patch:
        # This step needs the one before it, so it also shows that they run in order
        patch.setattr(store, "STEPS", (*store.STEPS, (
            "ALTER TABLE used_form_tokens ADD COLUMN page TEXT",
            "DELETE FROM expenses",
            "INSERT INTO nowhere VALUES (1)",
        )))
        patch.setattr(store, "SCHEMA_VERSION", 3)
        with pytest.raises(ExCalError, match="Could not upgrade .*no such table: nowhere") as error:
            make_tracker()
        assert str(version_1_database) in str(error.value)
    assert version(version_1_database) == 1
    assert not copies(version_1_database)
    assert_has_version_1_data(make_tracker())


def test_programs_opening_an_older_database_at_once_upgrade_it_once(
    make_tracker, version_1_database, monkeypatch, tmp_path, capsys
):
    monkeypatch.setattr(config, "app_folder", lambda: tmp_path)
    original = version_1_database.read_bytes()
    programs = 8
    for _ in range(5):
        for path in [version_1_database, *copies(version_1_database)]:
            path.unlink()
        version_1_database.write_bytes(original)
        start = Barrier(programs)

        def run(number):
            start.wait()
            main.main(["add", "1", "Food", f"from {number}", "-d", "2024-03-02"])

        with ThreadPoolExecutor(programs) as pool:
            list(pool.map(run, range(programs)))
        assert capsys.readouterr().out.count("Upgraded") == 1
        assert len(copies(version_1_database)) == 1
        # March also gets the subscription
        assert len(make_tracker().view_all_expenses("2024", "3").rows) == programs + 1
