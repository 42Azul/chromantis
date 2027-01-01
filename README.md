# Chromantis

Turn an existing photo archive into a searchable family library. Chromantis indexes local or FTP folders in SQLite, keeps originals read-only, and offers a browser, a Telegram bot, and an Android preview.

**[Documentation](https://42azul.github.io/chromantis/)** · [Español](https://42azul.github.io/chromantis/es/) · [Installation](docs/src/content/docs/start/install.md) · [Android APK](docs/src/content/docs/use/android.md) · [Family guide](docs/src/content/docs/use/family.md) · [Roadmap](PLANNING.md)

**[Primeros pasos en español](EMPEZAR.md)** · **[Guía del móvil y del servidor](GUIA.md)** · **[Download the latest signed Android APK](https://github.com/42Azul/chromantis/releases/latest/download/Chromantis.apk)**

Guests can open a public album in a browser without an app, account or VPN. On Android, copy a public link or a family invitation and tap **Pegar y continuar**. The private owner panel is under **Otras opciones → Administrar biblioteca** at startup or **Ajustes → Administrar biblioteca** inside the library.

Try **Buscar** with `playa 2024` or `barcos en Málaga`. Switch between photos and albums, browse **Lugares**, or open **Tal día como hoy** from the year covers. The [Android walkthrough](docs/src/content/docs/use/android.md#a-short-walkthrough) uses synthetic photos.

Android 0.5.0 adds **Buscar → Lugares → Mapa** with bundled Natural Earth outlines and owner-confirmed pins. Text-only places remain searchable. Pinch or double-tap in the family and guest viewers, pan while zoomed, and swipe left or right at normal size. The guest browser also supports the mouse wheel and JPEG downloads.

For private library access, issue a separate named grant per person from **Biblioteca completa**. Each grant admits 1–10 devices in 24 hours; each device has its own renewable 90-day session. The owner can revoke a device, revoke the grant or review **Historial de accesos**. A one-use 15-minute invitation is also available. Keep the library on private HTTPS. The public guest service only serves expiring album links and metadata-stripped copies.

The Android release workflow publishes `Chromantis.apk`, the signed, non-debuggable release APK, from a successful verification run on `main`. Open it on Android to install or update. Builds signed with the existing CI certificate can update in place.

## What you can do

- Browse albums by year, title, place, tags, and curated people.
- Review albums with family members, correct folder-name suggestions, and open photo previews on demand.
- Sign in without Telegram, keep private collections, or share one album with an expiring link.
- Run on a NAS with Python and SQLite. OCR and other model experiments are optional.

## Start here

From a checkout on the NAS, open the guided setup:

```bash
bash scripts/setup_nas.sh --guided
```

Use the arrow keys and Enter, or choose by number. The menu shows whether it found the SQLite index. Choose **Preparar el archivo de fotos** to preview and apply setup. Then choose **Iniciar la API y el panel privado**. If you also use a Telegram bot, use the Telegram installer:

```bash
bash scripts/setup_nas.sh
```

Preview the NAS setup and the settings it will preserve with `bash scripts/setup_nas.sh --preview`.
Start the configured family service without the Telegram bot with `bash scripts/setup_nas.sh --start-api-only`.
The guided menu also starts and checks the separate family listener for an approved proxy trial. It shares the private dashboard’s `FAMILY_API_PORT` setting (default 8789).

For a browser-only installation, FTP, or a synthetic first run, follow the [installation guide](docs/src/content/docs/start/install.md). See also [Telegram](docs/src/content/docs/use/telegram.md), [Android](docs/src/content/docs/use/android.md), [maintenance](docs/src/content/docs/operate/maintenance.md), the [local API](docs/src/content/docs/reference/api.md), and [optional MCP folder curation](docs/src/content/docs/reference/mcp.md).

Check an exact album path in the existing index with `.venv/bin/python scripts/diagnose_album.py '2003(2)/example_album'`. See the [maintenance guide](docs/src/content/docs/operate/maintenance.md#a-year-branch-is-missing).

Start the private owner dashboard with `.venv/bin/python scripts/run_owner_dashboard.py`. The [maintenance guide](docs/src/content/docs/operate/maintenance.md#open-the-private-owner-dashboard) covers credentials and local access.

Run `.venv/bin/python scripts/check_setup.py` for a read-only check after installation or a configuration change.

For phone administration and optional guest viewing, keep `OWNER_MOBILE_TOKEN`, `OWNER_PRIVATE_ORIGIN`, `OWNER_VPN_LOGIN`, `OWNER_VPN_IPS` and `PUBLIC_SHARE_ORIGIN` in a private `.env.local` (mode `0600`). Process variables take priority over `.env.local`, then `.env`. Run the private API with `.venv/bin/python scripts/run_api.py` and validate the separate guest listener with `.venv/bin/python scripts/run_guest.py --check` before running `.venv/bin/python scripts/run_guest.py`. Only proxy the guest port to the public Internet. See [owner and guest access](docs/src/content/docs/reference/api.md#private-owner-dashboard-and-guest-links).

For photo cataloguing, run `python scripts/folder_curation_mcp.py --help` with Python 3.11+ and the `mcp,thumbnails` extras. The [MCP guide](docs/src/content/docs/reference/mcp.md) explains how to opt into small previews and separately authorize resumable Spanish visual annotations.

On a POSIX client, run `python scripts/catalogue_albums.py --server-argv-json PRIVATE/server.json --progress PRIVATE/simulation.json` to preview a batch of folder edits. To write the proposed edits, use a separate progress file, `--apply` and a server with `--allow-apply`. See the [resumption and date rules](docs/src/content/docs/reference/mcp.md#resume-folder-review).

For local photo tagging with Python 3.11+, install `.[mcp,vision]` and run `python scripts/catalogue_images.py --download` once. Run `python scripts/catalogue_images.py --server-argv-json PRIVATE/visual.json --coverage` to check the index, then replace `--coverage` with `--album album-1 --max-images 8` for a read-only pilot. See [local visual tagging](docs/src/content/docs/reference/mcp.md#local-visual-tagging) for the separate write permission and model details. With `ENRICHMENT_SEARCH=true`, family members can find these suggestions in Android under **Buscar → Etiquetas → Automáticas**.

[Prompts reutilizables en español](PROMPTS.md): catalogación por MCP, experiencia de Android y administración del servidor.

## Development

Run the service suite in an isolated Python 3.11+ environment so the MCP stdio subprocess uses the same installed SDK as the test runner. The service verification workflow runs these Python and Node checks.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install '.[telegram,thumbnails,mcp]'
python -m unittest discover -s tests -v
node tests/test_album_review_ui.cjs
node tests/test_confirmed_photo_ui.cjs
node tests/test_photo_review_ui.cjs
gradle -p android spotlessCheck testDebugUnitTest assembleDebug assembleDebugAndroidTest lintDebug
gradle -p android connectedDebugAndroidTest # requires a running emulator or test device
npm --prefix docs ci
npm --prefix docs run dev
npm --prefix docs run check
```

To exercise the optional MCP stdio transport with Python 3.11 or newer:

```bash
python -m pip install '.[mcp]'
python -m unittest tests.test_folder_curation_mcp -v
```

To manage shared place records and map pins, see [the `scripts/places.py` workflow](docs/src/content/docs/operate/maintenance.md#curate-places-and-map-pins).

See [interface direction and design references](DESIGN.md), and [contributing and publishing](docs/src/content/docs/reference/contributing.md) for requirements and the static-site workflow.


### Android CI signing

Without signing settings, CI still builds the APKs and runs the emulator tests. Partial or invalid signing configuration fails the signing step.

On `main`, the [Android verification workflow](.github/workflows/android.yml) signs the release APK with the existing CI key, verifies its certificate, and installs and launches it on the emulator. The `chromantis-release-<commit>` artifact contains `Chromantis.apk` and `SHA256SUMS.txt`; the [release workflow](.github/workflows/android-release.yml) publishes those files only while the verified commit is still the tip of `main`. For a manual build use `gh workflow run android.yml --ref main`. To retry publication of that verified commit, use `gh workflow run android-release.yml --ref main`.

Reuse the configured keystore and certificate for updates. For first-time signing setup only, run the following from a trusted machine with an authenticated GitHub CLI and Android Build Tools on PATH. Use the same password for the PKCS#12 store and key, and keep a private backup.

```bash
umask 077
keytool -genkeypair -storetype PKCS12 -keystore chromantis-test.keystore \
  -alias chromantis-test -keyalg RSA -keysize 3072 -validity 10000 \
  -dname 'CN=Chromantis Android Test'
base64 -w0 chromantis-test.keystore | gh secret set ANDROID_TEST_KEYSTORE_BASE64
gh secret set ANDROID_TEST_KEYSTORE_PASSWORD
keytool -list -v -keystore chromantis-test.keystore -alias chromantis-test
gh variable set ANDROID_TEST_CERT_SHA256 --body '<lowercase SHA-256 fingerprint without colons>'
gh workflow run android.yml --ref main
```

Copy the certificate fingerprint from `keytool`. CI rejects a mismatched fingerprint before uploading or publishing.

For Android smoke testing, see the [synthetic HTTPS fixture](docs/src/content/docs/use/android.md), including the optional `--split-year` case.
For the family browser smoke test, start that fixture with both `--index-only` and `--split-year`. With Playwright and Chromium available, run `node tests/browser_offline_album_review.cjs` with `FIXTURE_URL` and `FIXTURE_CODE` from the local fixture. Set `CHROMIUM_EXECUTABLE` if using a system Chromium binary.
