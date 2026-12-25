# ExCal

> A command-line expense calculator.

## Features
- Add expenses with amount, category, description, and date
- View expenses for a month or a whole year in a formatted table
- Filter expenses by category or date range, and sort them
- Edit or delete expenses by ID
- Track your salary for each month
- Summarise expenses against salary for a month or a whole year, broken down by budget bracket and category
- Set spending goals for needs and wants, with the rest going to savings
- Track subscriptions, which are added to each new month from their start date
- Put money aside in a piggy bank for a big purchase, and keep a running balance across months
- All your data in one SQLite database file
- Interactive mode for running several commands in a row
- An optional web app for viewing your months, summaries, subscriptions and piggy bank, and changing them, in a browser, which you can run at home with daily backups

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
| `excal edit 5 -a 12.50` | Correct the amount of expense 5 |
| `excal edit 5 -c Travel --description "Train" -d 2026-03-15` | Change its other details |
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

Every expense and subscription has its own permanent ID, shown by `view` and `subscriptions`. An ID stays the same when others are deleted and is never used again, so `edit` and `delete` need only the ID, not the month.

`edit` changes only what you give it: `-a` for the amount, `-c` for the category, `--description` and `-d` for the date. It needs at least one of them, and shows the expense as it is now. The expense keeps its ID, even if a new date moves it to another month. You can edit an expense whose category is no longer in `config.toml` without changing the category. If anything is refused, nothing is changed.

A month takes its subscriptions from your current list when you first add an expense, move one there with `edit`, set a salary or change deposits in it. After that, changes to your subscriptions no longer affect that month.

### Piggy bank

The piggy bank holds money you set aside for a big future purchase, such as a trip or an expensive item. It has a single running balance that isn't tied to any month.

- A **deposit** is money you put into the piggy bank in a month, such as `excal piggybank deposit 500`. Each month keeps a running total of its deposits rather than a line for each one, so deposits aren't listed as expenses. Each deposit adds to the month's total and the balance. Use `-y` and `-m` for another month.
- To correct a mistake, deposit a negative amount, such as `excal piggybank deposit -100`, or overwrite the month's total with `excal piggybank deposits set 400`, which moves the balance by the difference. A month's total can't go below $0.00, but the balance can.
- A **piggy bank purchase** is an expense paid from the piggy bank, such as `excal add 2500 Travel "Flights" --from-piggybank`. It keeps its real category, so `view -c Travel` still finds it, and `view` marks it "(paid from piggy bank)". It takes its amount out of the balance and is left out of the month's budget in the summary. ExCal refuses it, saving nothing, if it is more than the balance. Only `add` has `--from-piggybank`; subscriptions can't be paid from the piggy bank.
- Editing the amount of a piggy bank purchase moves the balance by the difference. ExCal refuses an increase that is more than the balance. `edit` can't change whether an expense was paid from the piggy bank; delete it and add it again instead.
- Deleting a piggy bank purchase puts its amount back. Deleting any other expense leaves the balance alone.
- `excal piggybank` shows the balance, which is $0.00 until you deposit or set it.
- `excal piggybank set 2000` overwrites the balance, for money you set aside before using ExCal or to correct it. It shows the old and new balance.

The balance is kept on its own rather than added up from your deposits; use `piggybank set` to correct it. A deposit, a piggy bank purchase or an edit to a purchase is saved together with its change to the balance, or not at all.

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

The web app shows your months, summaries, subscriptions and piggy bank in a browser, from the same database as the command line. You can also add, edit and delete expenses and subscriptions, set salaries and manage the piggy bank in it. The prebuilt binaries don't include it, so [run ExCal from source](#run-from-source) and add the `web` extra:

```bash
uv sync --extra web
uv run --extra web src/serve.py
```

Then open <http://localhost:8000> on the same computer. Press Ctrl+C in the terminal to stop the server.

- It opens on the current month, with its expenses, totals, salary and deposits. Use the arrows or the month box to see another month.
- To add an expense, fill in the form at the top of the month. The date starts as today on your device's clock, or blank if you are looking at another month. If the date is in another month than the one shown, the expense goes there and the page tells you.
- To edit or delete an expense, tap it in the list. The rules are the same as for `edit` and `delete`: an expense can keep a category that is no longer in `config.toml`, and one moved to another month leaves the list, with a message saying where it went. Only the details you change in the form are saved, so changes made to the others on another device are kept. Deleting asks you to confirm first.
- To set a month's salary, open **Set salary** on its page or its summary.
- If the connection drops while saving, what you typed stays in the form. Send it again: a new expense, subscription or deposit is only added once, even if the first try did reach ExCal.
- **Filter and sort** does what `view -c`, `-s` and `-r` do. The choices are kept in the address, so you can bookmark them.
- A month that isn't saved shows the subscriptions that will be added to it. Looking at a month never saves it.
- **Summary** shows what `excal summary` does, for a month or a whole year. Each month's page links to its summary, and a month's summary links to its year. Looking at a summary never saves a month either.
- **Subscriptions** lists every subscription with its start date, as `subscriptions` does. Open **Add a subscription** to add one, or **Edit or delete** under one to change it. Months already saved don't change. If a subscription's category is no longer in your config, choose another one to save changes to it.
- **Piggy bank** shows the balance, as `piggybank` does, and what you have deposited this month. Use the arrows or the month box for another month's deposits.
- To deposit, enter an amount on the piggy bank page. To take a mistaken deposit back out, enter its amount and tick **Take this back out**, or enter a negative amount. You can also overwrite the month's deposits or the balance there, as `piggybank deposits set` and `piggybank set` do.
- Every page shows what is saved at that moment, so reload it to see changes made from the command line.

There is no login, so the server only accepts connections from the computer it runs on. This can't be changed. It also refuses changes sent by other websites open in your browser. To open it from your phone, see [Running it at home](#running-it-at-home).

The web app includes [htmx](https://htmx.org), under the [Zero-Clause BSD licence](src/web/static/htmx.LICENSE.txt).

#### On your phone

On Android, you can add ExCal to your home screen, so that it opens full screen from its own icon:

1. Open ExCal in Chrome at its `https://` address. Browsers only install apps from `https://` addresses, or from `localhost` on the same computer.
2. Open Chrome's ⋮ menu and look for the option to install the app or add it to your home screen, such as **Install and create shortcut**, then **Install**.
3. Open ExCal from the new icon. It always starts on the current month.

When the phone can't reach the server, ExCal shows a "No connection" page. Press **Try again** once you are back online. Only that page and the app's icons, styles and scripts are kept on the phone. Your expenses never are, so you can't see or add any without a connection. After you update ExCal, the phone gets the new files the next time you open it.

Chrome on a computer can install it too, from the icon in the address bar or from its ⋮ menu.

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
- `backups` is optional, and is the folder for daily copies of the database when [running it at home](#running-it-at-home). It is relative to the folder containing `config.toml` unless you give a full path, and goes above `[categories]`. If you set it, the web app warns you when your PC stops fetching the copies.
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

### Upgrades

When a new version of ExCal needs a change to the database, it makes the change the next time it opens it, and all your data is kept. It first copies the database, and tells you where the copy is:

```
Upgraded the database /path/to/excal.db. A copy from before the upgrade is at /path/to/excal-v1-2026-03-15.db
```

The copy is in the same folder, named with the old database version and the date. It never replaces an existing file, and ExCal never deletes it, so delete it yourself once you no longer need it. If the copy or the upgrade fails, ExCal shows an error saying why and leaves the database at its old version with all its data.

Older versions of ExCal refuse an upgraded database. To go back to the copy:

1. Close every program using the database.
2. Make a new, empty folder, even if you have done these steps before, so that nothing in it can be replaced.
3. Move the database into it, along with any files with the same name followed by `-wal`, `-shm` or `-journal`. Leaving an old `-wal` file behind could damage the restored data.
4. Make a duplicate of the copy, and give the duplicate the database's name, such as `excal.db`. Keep the copy itself, in case you need it again. If you are asked whether to replace a file, stop: the database hasn't been moved yet.
5. Run the older version of ExCal. A newer one would upgrade the database again.

If you [run it at home](#running-it-at-home), switch to the older version first, then follow [Restoring a backup](#restoring-a-backup) with the copy's name as the `backup`.

The copy doesn't have anything you saved after the upgrade.

### Files ExCal can't use

ExCal refuses a file that isn't a SQLite database, a database that belongs to another program, and one from a newer version of ExCal. It shows an error naming the file and leaves it unchanged.

### Other files

While ExCal is running, SQLite may keep extra files beside the database, ending in `-wal` and `-shm`. They are part of your data, so copy the database only when ExCal isn't running. If a save fails, ExCal shows an error and your data stays as it was.

Older versions kept your data in JSON files in the folder set by `dataFolder`. ExCal no longer reads them, so existing data has to be entered again. It never changes or deletes them, so you can keep them to copy from and delete them yourself.

## Running it at home

You can keep the web app running on an always-on Linux computer at home, such as an old laptop or a Raspberry Pi, and open it from your phone through [Tailscale](https://tailscale.com), a private network that only your own devices can join. Your data stays on your own computers: the laptop holds the live database and a copy from each day, and your PC fetches those copies.

> [!WARNING]
> **ExCal has no login.** Tailscale is all that keeps other people out: any device that can reach the app can read and change your data. Never turn on Tailscale Funnel for it, which would put it on the internet, and don't share the laptop or invite other people to your tailnet.

These steps call the always-on computer "the laptop" and the one that keeps the extra copies "the PC". They assume a Linux distribution with systemd on the laptop, and Windows with WSL on the PC. Replace anything in `<angle brackets>`:

- `<laptop>` is the laptop's name on Tailscale, which you get in step 1.
- `<user>` is your user name on the laptop.

### 1. Connect your devices

1. Install [Tailscale](https://tailscale.com/download) on the laptop, the PC and your phone, and sign in to the same account on each. On the laptop, that is `curl -fsSL https://tailscale.com/install.sh | sh`, then `sudo tailscale up`. On the PC, install it on Windows and not inside WSL, [as Tailscale recommends](https://tailscale.com/kb/1295/install-windows-wsl2). WSL can then reach the laptop through Windows.
2. In the [Tailscale admin console](https://login.tailscale.com/admin/dns), turn on **MagicDNS** and **HTTPS Certificates** on the DNS page, if they aren't on already. MagicDNS lets your devices find each other by name. Certificates are listed publicly, so the laptop's name on Tailscale becomes public, but your data doesn't.
3. On the Machines page, find the laptop's name. This is `<laptop>` in the steps below. If a command in WSL can't find it, use its full name instead, such as `<laptop>.<tailnet>.ts.net`.
4. Open the laptop's menu there and choose **Disable key expiry**, or it will drop off the network after a few months.

### 2. Prepare the laptop

1. Stop it from sleeping, including when its lid is closed. Skip the first command on a computer without a lid:

   ```bash
   sudo mkdir -p /etc/systemd/logind.conf.d
   printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\n' | sudo tee /etc/systemd/logind.conf.d/excal-lid.conf
   sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
   ```

   Restart the laptop for this to take effect.
2. Set the same time zone as on the PC, since the copies are named by date: `timedatectl` shows it, and `sudo timedatectl set-timezone <Region/City>` changes it.
3. Turn on SSH, which the PC needs to fetch the copies. On Debian, Ubuntu or Raspberry Pi OS: `sudo apt install openssh-server git`.
4. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then ExCal in your home folder, with the `web` extra:

   ```bash
   cd ~
   git clone https://github.com/Rushice/ExCal.git
   cd ExCal
   uv sync --extra web
   ```

Keep ExCal in `~/ExCal`, because the service files and the commands below expect it there.

### 3. Set up the config

On the laptop, run `cp -n config.toml config.local.toml` in `~/ExCal`, which leaves a `config.local.toml` that is already there as it is. Then edit `config.local.toml`. Set your categories and goals, and add `backups = "backups"` below `database`. Leave `database` as `excal.db`, which the commands below expect.

If the PC has ExCal too, give it a separate database for development and testing, so that nothing you try there touches real data. Do this after moving your data in the next step: create a `config.local.toml` on the PC the same way, with `database = "test.db"` and no `backups`.

### 4. Create or move your data

If you are starting fresh, run `./run.sh view` in `~/ExCal` on the laptop. It creates the database, which has to exist before the first backup. Then go to step 5.

If you already have data, do this on the computer that has it:

1. Close every ExCal window, and stop the web app if it is running.
2. Run `ls excal.db*` in the database's folder. If it lists a file ending in `-wal` or `-shm`, ExCal is still running or was cut off. Close it, or run `excal view` once to tidy up, and look again. Copying the database without its `-wal` file can lose data.
3. Copy it to the laptop. The second command, which you should only run if the first worked, gives it its real name. It fails with "File exists" if the laptop already has a database, so doing this again can't replace newer data:

   ```bash
   scp excal.db <user>@<laptop>:ExCal/incoming.db
   ssh <user>@<laptop> 'cd ExCal && ln incoming.db excal.db && rm incoming.db'
   ```

4. On the laptop, run `./run.sh view` in `~/ExCal` and check that your expenses are there.
5. Rename the old file to a name that isn't in use, such as `excal-moved.db`, so that you don't add to it by mistake.

### 5. Start the service and the daily backup

On the laptop, as your normal user and without `sudo`:

```bash
loginctl enable-linger    # Start your services at boot, without waiting for you to log in
systemctl --user enable --now ~/ExCal/hosting/excal.service
systemctl --user link ~/ExCal/hosting/excal-backup.service
systemctl --user enable --now ~/ExCal/hosting/excal-backup.timer
systemctl --user start excal-backup.service    # Make the first copy now
```

- `systemctl --user status excal` shows whether the app is running, and `journalctl --user -u excal` shows its messages. It restarts by itself after a crash.
- `ls ~/ExCal/backups` should list today's copy, such as `excal-backup-2026-03-15.db`. If not, `journalctl --user -u excal-backup` says why.
- A copy is made every day at 04:00, or at the next start if the laptop was off. It is safe to make one while ExCal is in use. To make one yourself, run the last command again. It replaces the laptop's copy for that day, so don't do it if you may need that copy to undo a mistake.

### 6. Open it from your phone

On the laptop, run `sudo tailscale serve --bg 8000`, with your own `port` if you set one. It stays on after a restart.

`tailscale serve status` shows the address, such as `https://<laptop>.<tailnet>.ts.net`. Open it on your phone with Tailscale connected. The status should say "tailnet only", never "Funnel on". You can then [add it to your home screen](#on-your-phone).

### 7. Fetch the backups to your PC

In WSL on the PC:

1. Install ExCal in `~/ExCal`, as in step 2. The daily task runs whatever is checked out there.
2. Make an SSH key with `ssh-keygen` if you don't have one, and add it to the laptop with `ssh-copy-id <user>@<laptop>`. The task can't type a passphrase, so use a key without one.
3. Fetch the copies by hand, to check that it works. The folders are the laptop's `backups`, relative to your home folder there, and where to keep the copies on the PC:

   ```bash
   cd ~
   ExCal/.venv/bin/python ExCal/src/fetch_backups.py <user>@<laptop> ExCal/backups excal-backups
   ```

Then, in PowerShell on the PC, create a task that does this every day at noon:

```powershell
$action = New-ScheduledTaskAction -Execute "wsl.exe" -Argument "--cd ~ -e ExCal/.venv/bin/python ExCal/src/fetch_backups.py <user>@<laptop> ExCal/backups excal-backups"
$trigger = New-ScheduledTaskTrigger -Daily -At 12:00
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "ExCal backups" -Action $action -Trigger $trigger -Settings $settings
Start-ScheduledTask -TaskName "ExCal backups"
```

If the PC is off or asleep at noon, Windows starts the task after it is next on, usually after a delay of about 10 minutes. It may also wait until you sign in to Windows, so don't expect new copies while nobody is signed in.

This uses your default WSL distribution; add `-d <distribution>` before `--cd` for another one. In Task Scheduler, the task's last run result should be `0x0`. If it isn't, run the command from step 3 to see the error.

- Each computer keeps its newest 30 copies, and deletes older ones only after saving a new one. It never deletes files with other names.
- Every copy is checked before it is kept. The PC never replaces a good copy that it already has, even if the laptop makes another one for that day.
- Copies dated in the future, from a clock that was wrong, aren't fetched and don't count towards the 30.
- Once the PC holds a good copy from today or yesterday, it records the time in `last-fetch` in the laptop's `backups` folder. If that time is missing or more than 3 days old, every page of the web app shows a warning. Check the task on the PC first, then the timer on the laptop with `systemctl --user list-timers`.

### Using the command line on the laptop

The command line and the web app can use the database at the same time:

```bash
ssh <user>@<laptop>
cd ExCal
./run.sh view
```

### Updating

On the laptop, in `~/ExCal`:

```bash
systemctl --user stop excal
git pull
uv sync --extra web
systemctl --user daemon-reload    # In case the service files changed
systemctl --user start excal
```

If the new version upgraded the database, `journalctl --user -u excal` says where the copy from before the [upgrade](#upgrades) is. It does so once you have opened a page.

Update the PC's copy too, with `git pull` and `uv sync`.

### Restoring a backup

This goes back to how everything was when that backup was made. The database you have now isn't deleted, but moved to a new folder.

1. Close any ExCal windows on the laptop.
2. Choose a backup from `ls ~/ExCal/backups`. If the laptop doesn't have the one you want, send it from the PC, and use `backup=incoming.db` in the next step:

   ```bash
   scp ~/excal-backups/excal-backup-<yyyy-mm-dd>.db <user>@<laptop>:ExCal/incoming.db
   ```

3. On the laptop, paste all of this into bash at once, with the date you want in the first line:

   ```bash
   backup="backups/excal-backup-<yyyy-mm-dd>.db"
   (
     set -e    # Stop at the first command that fails
     cd ~/ExCal
     folder=$(mktemp -d "before-restore-$(date +%Y-%m-%d)-XXXXXX")    # A new one every time
     cp "$backup" "$folder/restored.db"
     systemctl --user stop excal
     for file in excal.db-wal excal.db-shm excal.db-journal excal.db; do
       if [ -e "$file" ]; then mv "$file" "$folder/"; fi
     done
     mv "$folder/restored.db" excal.db
     systemctl --user start excal
     echo "Restored. What you had before is in ~/ExCal/$folder"
   )
   ```

4. If it says "Restored", open the app and check your expenses.

If it stops with an error instead, nothing is lost, but the web app may be stopped and your database may already be in the newest `before-restore` folder. Fix the problem and do step 3 again before you use ExCal. You can also do it again with another date if you chose the wrong one. Every try makes its own folder and never changes the earlier ones or the backups.

To undo a restore, do step 3 again with `backup=<folder>/excal.db`, where `<folder>` is the `before-restore` folder it made. Don't if that folder also has an `excal.db-wal` file, which happens only if ExCal was cut off: the latest changes are in that file, and this would leave them out.

Keep the `before-restore` folders until you are sure you don't need them. On a new laptop, follow the setup steps instead. In step 4, send the PC's newest copy in place of `excal.db`, and don't rename it afterwards.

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
