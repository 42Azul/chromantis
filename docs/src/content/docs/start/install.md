---
title: Install Chromantis
description: Try the sample archive, set up a NAS, or configure a local or FTP source manually.
---

You need Python 3.10 or later, a photo archive, and a writable location for the SQLite index. Chromantis reads photos from the archive and stores metadata and edits separately.

## Try it with sample folders

With Git and Python installed, clone the repository and start the browser locally:

```bash
git clone https://github.com/42Azul/chromantis.git
cd chromantis
export SOURCE_TYPE=local
export SOURCE_ROOT=tests/fixtures/ftp_tree/server_root/photos/archive
export SQLITE_PATH=./data/chromantis-demo.db
python3 scripts/reindex_source.py
python3 scripts/run_api.py
```

Open [http://127.0.0.1:8787/](http://127.0.0.1:8787/) and search for `city 2021`. The fixtures contain filenames for testing the index. Use your own archive to try photo previews. Press Ctrl+C to stop the API. This unauthenticated example is for loopback only.

## Set up family access on a NAS

From the checkout, open the terminal menu:

```bash
bash scripts/setup_nas.sh --guided
```

Use the arrow keys and Enter to choose an action, or type its number. On simpler terminals the menu accepts numbers. The header shows whether SQLite already exists and whether it has a successful index. If the index is ready, go straight to step 2.

1. Choose **Preparar el archivo de fotos**. Review the preview and confirm with `s`. If asked, enter the folder that contains the year folders. Setup prepares Python, indexes the archive in SQLite and defaults to a 16 MiB thumbnail cache. Rerunning setup keeps the configured archive and credentials.
2. Choose **Iniciar la API y el panel privado** and accept the suggested local port. Keep the terminal open while they run. If the API is already running, choose **Iniciar solo el panel**.
3. Open the address printed in the terminal and sign in as `propietario` with the password stored in `OWNER_DASHBOARD_PASSWORD` in the private `.env`. To connect from another computer, follow the [private dashboard guide](../operate/maintenance.md#open-the-private-owner-dashboard).

Use the panel to create one-time invitations and revoke individual devices. [Check the HTTPS address in Android](../use/android.md) before sharing an invitation. The guided menu also checks local readiness, resumes indexing and starts a separate local listener for an [approved proxy trial](./private-access.md#mobile-access-spike).

## Set up a NAS with Telegram

1. Clone the repository on the NAS and enter its directory.
2. Run `bash scripts/setup_nas.sh`.
3. Enter the local directory that contains the year folders, then enter the Telegram bot token at the hidden prompt.
4. Open the printed Telegram link to enroll your chat as owner. Send `/start`, then try `/years`.

The setup script creates a virtual environment, writes a private `.env` with a separate browser token, indexes the archive incrementally, and starts the API and bot in your terminal. On an older NAS it can use `uv` to install Python 3.12 for your account. Set `CHROMANTIS_OWNER_CHAT_ID` before setup if you already know the chat ID.

| To | Run from the checkout |
| --- | --- |
| Preview setup and see what it will preserve or ask for | `bash scripts/setup_nas.sh --preview` |
| Start the configured API and Telegram bot | `bash scripts/setup_nas.sh --start-only` |
| Start the configured family service independently of Telegram | `bash scripts/setup_nas.sh --start-api-only` |
| Configure and index, then exit | `bash scripts/setup_nas.sh --setup-only` |
| Resume the index after a setup failure | `bash scripts/setup_nas.sh --resume-index` |
| Replace the bot token | `bash scripts/setup_nas.sh --rotate-token` |

Preview mode uses an existing Python 3.10 or newer. It reads local configuration, checks the local archive directory when configured, and lists changes without showing credential values. Once you are happy with the preview, run the usual setup command to apply it.

If setup saved `.env` and then failed during indexing, fix the reported error and run `--resume-index`. It reuses the saved configuration and prepared Python environment, initializes SQLite if needed, and runs an incremental scan. If the API and bot were stopped, start them with `--start-only` after the scan passes.

If the API or bot is already running, you can leave it on while you reindex. If setup or another index scan is in progress, wait for it to finish before retrying.

Use `--start-api-only` if your family uses Android or the web and the Telegram bot is unavailable or optional for you. The command keeps the API in the foreground with the saved address and SQLite index. Stop it with Ctrl+C. Family members can reopen the app with their existing valid sessions after restarting the service.

Open the browser from your computer with an [SSH tunnel](./private-access.md#open-the-nas-from-your-computer).

## Set up the browser manually

Use this path for a browser-only setup, an FTP source, or an existing Python environment.

```bash
git clone https://github.com/42Azul/chromantis.git
cd chromantis
python3 -m venv .venv
cp .env.example .env
chmod 600 .env
```

Set the source and database in `.env`. For a local archive:

```dotenv
SOURCE_TYPE=local
SOURCE_ROOT=/mnt/photos
SQLITE_PATH=./data/chromantis.db
```

For FTP, use `SOURCE_TYPE=ftp`, an absolute FTP path in `SOURCE_ROOT`, and the `FTP_HOST`, `FTP_PORT`, `FTP_USER`, and `FTP_PASSWORD` settings. Use a read-only account. The scanner expects `year/album/photo` under either root and skips deeper directories.

Keep `API_BIND_HOST=127.0.0.1`. To enable browser authentication, generate a token with `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'` and put it in `API_TOKEN`. Use this token for read-only access. For an owner login, configure an individual chat token instead as described in [Private access](./private-access.md#configure-an-owner-token).

```bash
.venv/bin/python scripts/init_db.py
.venv/bin/python scripts/reindex_source.py --progress-every 500
.venv/bin/python scripts/run_api.py
```

Open the browser and check the year list. For Telegram too, install `'.[telegram]'` with `.venv/bin/python -m pip install`, fill in `TELEGRAM_TOKEN`, and run `.venv/bin/python scripts/run_bot.py` in another terminal.

## If the first run stalls

| Symptom | Check |
| --- | --- |
| Zero photos indexed | Point the root at the directory containing year folders. Try a scan with `--verbose --show-skipped` on a small archive. |
| Browser unreachable | Open it on the host running the API, or forward the loopback port through SSH. |
| Sign-in fails | Check the token or issue a fresh one-time family code. Restart the API after editing `.env`. |
| Original or preview unavailable | Check that the source is mounted or the FTP server is reachable. The indexed list and album edits still work from SQLite. |
