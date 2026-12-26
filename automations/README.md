# Automations

This folder holds the mailbox monitor, garage-door monitor, and unified webpage. `python3 setup.py` auto-discovers every immediate subfolder that contains a `setup.py` (sorted alphabetically), so a new automation folder is included automatically. Each subfolder can still be set up on its own:

```bash
cd automations
python3 setup.py
```

## Moving to another computer (`scp`)

Stop running services first so SQLite WAL files flush cleanly, then copy the whole folder:

```bash
scp -r ~/home-automation/automations user@ThatLaptop:~/
```

On ThatLaptop:

```bash
cd ~/automations
python3 setup.py
```

Single-folder option:

```bash
scp -r ~/home-automation/automations/mailbox user@ThatLaptop:~/
scp -r ~/home-automation/automations/garage-door user@ThatLaptop:~/
scp -r ~/home-automation/automations/web user@ThatLaptop:~/
```

Optional faster copy that skips local virtualenvs:

```bash
rsync -a --exclude '.venv' ~/home-automation/automations/ user@ThatLaptop:~/automations/
```

Default paths resolve from each folder's own directory, so the copied tree keeps working after `python3 setup.py` without editing Python or `config.example.env` paths.
