---
title: Index, previews, and backups
description: Update the catalogue, control thumbnail costs, and recover SQLite safely.
---

## Open the private owner dashboard

The dashboard shows whether the local family API responds, whether SQLite can be read, the last successful index, and the most recent scan. It lists valid invitations and sessions by label and expiry. A valid session can be used again until expiry or revocation. After an interrupted scan, the most recent run may still be marked as running until the next scan.

The family setup sets `OWNER_DASHBOARD_PASSWORD` in your private `.env`. If you installed manually, generate a dedicated password on a trusted machine with `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'` and set that variable. From the checkout, start the dashboard:

```bash
.venv/bin/python scripts/run_owner_dashboard.py
```

Open [http://127.0.0.1:8788/](http://127.0.0.1:8788/) on the server and sign in as `propietario` with that password. To open it from your computer, use your existing private SSH access:

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8788:127.0.0.1:8788 user@nas
```

Open the same address on your computer while SSH is running. If port 8788 is occupied, start the dashboard with `--port` and use the same new port in both places in the SSH command and in the URL. Keep the family proxy pointed at the family API. The dashboard checks local readiness. Verify remote family access from a device on the intended network.

Under **Acceso familiar**, enter a device name and the HTTPS address your relative will use. Select **Crear invitación de 15 minutos** and copy the pairing text. Send it privately to one person. They can paste it into [Android's invitation field](../../use/android/) and review the server before signing in. The panel displays the pairing text right after creation. If you lose it, remove that invitation and create another.

If the invitation form is unavailable, the panel explains whether to start the local API, check its authentication settings or check SQLite. After fixing the reported problem, select **Actualizar estado**.

For a proxy pilot, **Instancia familiar para proxy** shows whether the local service is ready to accept HTTPS forwarding. The dashboard checks port 8789 by default. If you need another port, set `FAMILY_API_PORT` in `.env` and restart the panel and the family listener. For a one-off check, use `scripts/run_owner_dashboard.py --family-port PORT`. When the local check passes, use **Comprobar dirección** in Android to verify the HTTPS address from the intended network. If the configured port is invalid, the dashboard shows which setting to fix and still lets you revoke access.

Under **Sesiones vigentes**, **Último acceso** shows the last recorded request with that session from Android or the family web, rounded down to a 15-minute interval. Use **Actualizar estado** to refresh the page. A device can keep its session while offline. The server stores one timestamp per session, with no photo, search, or IP history for this feature.

To withdraw an invitation or disconnect a device, select **Retirar acceso** on its row and confirm. The next protected request for that device requires a new invitation. Other devices keep their sessions. The command-line tool `scripts/family_access.py` remains available.

## Check the local setup

After installation or after changing configuration, run from the checkout:

```bash
.venv/bin/python scripts/check_setup.py
```

The command checks the local API, SQLite, the first successful index and whether the running service rejects unauthenticated access to the index status endpoint. For a local archive, it checks that the configured directory is readable and contains a year folder such as `2024` or `2024(2)`. If folders by year are missing after a restart, check the photo volume mount and `SOURCE_ROOT` before reindexing. The command returns 1 for an incomplete check and leaves files and settings untouched. Verify the HTTPS address separately from the family phone.

## Pick up new folders

In the browser, sign in with an owner token and open **Admin → Recent indexing runs**. Click **Find new folders** to start an incremental scan and **Refresh status** to check the run number, outcome and counts. The scan uses the configured archive and runs in the background. Family and admin credentials without the owner role cannot start it.

After adding photos to the archive, run from the checkout:

```bash
.venv/bin/python scripts/reindex_source.py --incremental --progress-every 500
```

Incremental mode lists the configured subtree, applies changes, and removes missing items only after a successful listing. The API and CLI share a lock file beside the local SQLite index, both for incremental and full scans. If a scan is already active, the next request exits without starting another. Keep the lock file in place. When a scan starts after an abrupt shutdown, it marks the interrupted run as failed. Run without `--incremental` after changing parsing rules to refresh derived metadata.

If the source returns an empty listing and the index already contains photos, the scan fails with `EmptyArchiveListing` and keeps the previous index and curation. The private dashboard explains this under **Último escaneo**. Check the mount or source settings, retry after the archive is available and select **Actualizar estado** to see the result.

An album name starting with `YYYYMMDD - Title`, or consisting of `YYYYMMDD` alone, supplies a folder date if the date is valid and its year agrees with the year directory. Use a full scan to refresh dates in an existing index. It keeps manual date corrections and leaves original files read-only.

The browser shows the latest successful index. `GET /api/v1/sync/runs?limit=10` reports started and finished runs, counts, and errors. For a daily scan at 03:20 in the NAS timezone, adapt the checkout and log paths in this cron entry:

```text
20 3 * * * cd /path/to/chromantis && .venv/bin/python scripts/reindex_source.py --incremental >> /path/to/chromantis-sync.log 2>&1
```

## Load small previews on demand

Install the optional Pillow extra in the same environment as the API:

```bash
.venv/bin/python -m pip install '.[thumbnails]'
```

Set `THUMBNAIL_CACHE_MIB=64` in `.env` and restart the API. The cache sits beside SQLite and stores up to 2,048 JPEG previews within the configured budget. It generates previews up to 480 px on demand and evicts the oldest entries first. Generating a preview requires an original of at most 32 MiB and 30 megapixels.

Cached previews can work while the source is offline. Changed sizes or modification times detected by indexing invalidate the corresponding preview. Set the budget to `0` to turn previews off.

## Read camera capture dates

With the same Pillow extra installed, process a small batch of indexed JPEGs:

```bash
.venv/bin/python scripts/index_capture_dates.py --limit 25 --album "2024/2024-08-04_beach"
```

Omit `--album` for the next batch across the index. The reader inspects up to 512 KiB per JPEG, stores the valid camera-reported day, and skips unchanged files on later runs. It reads no GPS directory and decodes no pixels. Read failures remain eligible for retry.

## Curate places and map pins

A place is a reusable record. Albums linked to the same place share its name and optional pin, even across different years. Old text-only `Lugar` values still work in search; they aren't automatically assigned coordinates or merged with equally named places.

On an existing installation, [back up SQLite](#back-up-sqlite) and migrate before starting an updated MCP process. `scripts/init_db.py` updates the schema without scanning or rebuilding your index; it uses `SQLITE_PATH` from `.env`. In the commands below replace the Python and database paths if your installation differs.

```bash
.venv/bin/python scripts/init_db.py
.venv/bin/python scripts/places.py --database data/chromantis.db \
  create "Madrid" --latitude 40.4168 --longitude -3.7038
.venv/bin/python scripts/places.py --database data/chromantis.db list
```

Use a known city, town or region center, not a home address. Leave out both coordinates to create an unpinned place. For different places with the same name, use distinct labels such as `Valencia, España` and `Valencia, Venezuela`.

Use the ID returned by `create` and an exact indexed album path to link a folder yourself:

```bash
.venv/bin/python scripts/places.py --database data/chromantis.db \
  link 1 '2003(2)/Viaje a Madrid'
```

Or let [MCP propose a link](../reference/mcp.md#what-the-curation-server-does) when the place is named in the folder. To change a pin later use `pin ID LATITUDE LONGITUDE`; `unpin ID` keeps its album links, and `unlink 'year/album'` detaches a single album and restores its previous text label, if any. These commands never read photos or extract GPS. The [private map API](../reference/api.md#place-directory-and-map-search) is available for clients; the visual map is still planned.

## Back up SQLite

```bash
mkdir -p backups
.venv/bin/python scripts/database_backup.py create backups/chromantis.sqlite
.venv/bin/python scripts/database_backup.py verify backups/chromantis.sqlite
```

The online backup includes committed WAL changes and prints the size and SHA-256 digest. The backup contains private index and curation data, including access records. Keep a private copy outside the NAS. Back up your original photos and local configuration separately.

If two operations choose the same output name, the first completed file keeps that name and the other command reports a conflict. Create and restore to a local filesystem that supports hard links, then copy the verified backup to your private backup drive if needed.

## Restore to a new file

```bash
.venv/bin/python scripts/database_backup.py \
  --database data/restored-chromantis.db restore backups/chromantis.sqlite
```

Restore applies current schema migrations and refuses to overwrite an existing database. Stop the API and bot before switching `SQLITE_PATH`, keep the old database, and restart against the restored file. Check a corrected album and a private collection. Reindex if the archive location or contents have changed. Backup, verification, and restore work without the photo source.
The restored database starts with family invitations, sessions and album links cleared. Issue new invitations for Android and family web, and create new album links as needed. This keeps a restored snapshot from bringing back access withdrawn since the backup.

## A year branch is missing

The year view groups indexed albums under the four-digit year. For split years such as `2003(1)` and `2003(2)`, compare the album paths while paging through the year. A repeated title can correspond to separate paths. The clients show 30 albums per page.

If the branch is absent from every page, check the most recent index run in **Archive status**. On the NAS, compare the exact directory name and depth exposed by the configured source with the layout `year/album/photo.jpg`. For FTP, check whether the scan used MLSD or fell back to NLST and whether the source listing includes both branches. An album needs at least one indexed image to appear in the year view. Keep paths and scan logs local when diagnosing a family archive.

From the repository on the NAS, check a single exact path in the existing index:

```bash
.venv/bin/python scripts/diagnose_album.py '2003(2)/example_album'
```

The command opens SQLite read-only and reports how many photos are indexed for that path. An absent row leaves the cause open. Use the source and scan checks above to investigate.

Add `--check-source` to compare with the configured archive. It lists only the album’s direct entries without opening photos. If it finds subfolders and no supported direct photos, photos inside those subfolders are outside the indexed layout. A listing failure leaves the album’s presence inconclusive.
