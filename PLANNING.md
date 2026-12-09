# Chromantis Roadmap

The core family MVP is **delivered**. Android is the primary family client. The next cycle focuses on operating the server and making family access easier.

## Top priorities for the next increments

Work in this order. Fix reproducible blockers in sign-in, browsing, saving or sharing and restore Android verification when needed. When a physical-device or NAS check is blocked, take the next independent increment. Keep Android and web delivery status separate.

### 1. Simple owner dashboard

**Dashboard with family access controls delivered.** The private web page shows the local API and SQLite checks, indexing status and named access with expiry. The owner can create a single-use Android pairing invitation valid for 15 minutes, withdraw an unused invitation or revoke one device. The owner provides the family HTTPS address. Remote access stays unverified until there is a supported mechanism.

- **Verified.** With a synthetic archive, a real failed scan preserved the preceding successful index. The dashboard displayed valid invitations and sessions with their expiry, and excluded expired and revoked access, raw errors and credentials. Checked Chromium in light and dark mode and at mobile width. The family API did not serve the dashboard. The dashboard rejected unauthenticated, foreign Host and forwarded requests.
- **Access changes verified.** Chromium created pairing information in light and dark mode. The synthetic HTTPS API redeemed the code once. After a confirmed revocation, the device's next photo request got 401 and the other device still got 200. Tests cover owner authentication, exact origin and CSRF checks, and refusal to issue an invitation while the running API allows anonymous access.
- **Recent access verified.** The private web dashboard shows the approximate last authenticated request for each family session from Android or family web. Two synthetic devices showed that only the session used to browse acquired a timestamp. The service stores one timestamp per session in 15-minute intervals and preserves the existing expiry. An older SQLite database kept its sessions through migration, and a competing writer delayed the timestamp without blocking browsing. Checked Chromium in light and dark mode. Android and family web use the same session API with their existing interfaces.
- **Empty listing diagnosis verified.** After a real synthetic scan received an empty listing, the owner dashboard kept the last successful index date and explained what to check before retrying. After the archive returned and a scan succeeded, the warning disappeared. Checked Chromium in light and dark mode at mobile and desktop widths.
- **Android index diagnosis verified.** **Settings → Index** uses a fixed failure code from the existing family status endpoint to explain that the previous index was kept. The emulator triggered an empty scan and a successful retry over HTTPS. Checked the Android warning in light and dark mode. Older servers still show the general failed scan message.
- **Next.** Use the physical mobile-access trial to decide how to control remote access from this panel.
- **Access boundary.** The dashboard uses a dedicated loopback listener with owner authentication. The owner can open it remotely through authenticated SSH forwarding, optionally over their VPN. The family proxy reaches the family service. Dashboard writes reuse existing SQLite operations and check the socket peer, allowed Host, exact origin and CSRF token.

### 2. Guided owner setup

**Setup check and installer preview delivered.** Run `bash scripts/setup_nas.sh --preview` before applying the NAS installer to see what it will preserve, add or request. Run `scripts/check_setup.py` after setup to check the local API, SQLite, the first successful index and access protection.

- **Verified.** A synthetic fresh installation reported the missing API and database, then the missing first index. It passed after indexing and continued to pass with the existing configuration and SQLite left byte-for-byte intact. The check failed when the running API allowed unauthenticated reads even with a token in the configuration.
- **Preview verified.** A synthetic fresh checkout showed the required inputs and proposed defaults without creating files. An existing checkout kept the configuration bytes and file permissions, and the preview showed which credentials it would preserve without printing them. A missing local archive returned an actionable failure.
- **Android address check.** The sign-in screen can check the family HTTPS address from the phone's current network before a code is issued or redeemed. It checks the existing health response and that anonymous index status requests are denied. Synthetic emulator coverage exercises an unreachable address, clears that result after a corrected invitation is imported, checks it over HTTPS and then redeems the still-valid code. The family web keeps its existing sign-in flow.
- **Android recovery verified.** A synthetic HTTPS connection closes after SQLite commits the redemption. Android reports that the code may have been used and stays signed out. A retry rejects the consumed code and prompts for a replacement. A fresh invitation restores browsing on the same server. Reviewed the interrupted sign-in in light and dark mode.
- **Index resumption verified.** After configuring the NAS installer, `bash scripts/setup_nas.sh --resume-index` initializes SQLite and resumes incremental indexing with the existing environment. In a synthetic checkout, removing the archive caused a clear failure while preserving the previous successful index. Restoring it allowed a second photo to be indexed and kept the configuration bytes, permissions, and original photo intact.
- **Local archive readiness verified.** With the API and an existing SQLite index still available, the setup check reported both a missing archive and an empty mount directory. Restoring the synthetic archive cleared the error without changing the existing configuration, index or original.
- **Empty listing protection verified.** After a successful index, an empty listing is recorded as a failed scan and leaves existing photos and curation in SQLite. An owner started the scan over the API while a synthetic family session kept the same folder years. The setup command reported what to check, then indexed a new photo when the archive returned and kept the manual album correction.
- **Family service restart verified.** `bash scripts/setup_nas.sh --start-api-only` starts the configured API independently of Telegram under the same installer lock. After stopping and restarting the actual process, a synthetic family session opened the same photo through loopback HTTPS and revocation still took effect. Settings, the last successful index date and the original stayed intact. This is shared service behavior for Android and family web.
- **Next.** Verify startup after reboot on the NAS when available. Use the Android address check during the mobile-access spike, including transitions between Wi-Fi and mobile data.
- **Acceptance.** A synthetic fresh installation and an existing installation can both reach the same ready state. Rerunning setup preserves working settings and credentials. A failure identifies what to fix and leaves the previous configuration usable. Android can use the generated invitation and enter after the user confirms the displayed server.

### 3. Short spike for family mobile access without a VPN

**Loopback prototype verified.** A disposable HTTPS relay fronts the existing family API and starts paused. The test enabled it, redeemed an invitation once and opened a synthetic photo. Pausing returned 503 for new requests while the direct local API and the separate owner dashboard stayed available. Resuming recovered the same session, and revocation immediately blocked the next photo request. The photo response kept `Cache-Control: no-store`, relay logs held only status codes, and stopping the relay left the local API available.

- **Decision.** Keep private access as the default. The [provider comparison](docs/src/content/docs/start/private-access.md#mobile-access-spike) identifies Tailscale Funnel as the first candidate for an isolated field trial because it offers a managed hostname without requiring provider accounts on family devices. Public production access remains a no-go pending a separately authorized trial.
- **Android verified in the emulator.** The app's HTTPS client checked the server, redeemed an invitation once and opened a synthetic photo through the relay. While paused, the next request returned 503. A new client restored the stored session and opened the same photo after resumption. An anonymous client and the signed-out session both received 401 for the photo.
- **Android recovery guidance verified.** A temporary gateway or server response uses a retry message when checking the address, pairing or browsing. The real relay's 503 maps to that message. The Compose walkthrough shows it in light and dark mode and opens the content with **Retry** without expiring the session. A genuine certificate problem or rejected invitation still uses its own message.
- **Repeatable local rehearsal.** Run the synthetic Android fixture with `--relay` to pause, resume or revoke access from its terminal. A subprocess test used the actual commands and a trusted loopback TLS connection. It verified 503 while paused, recovery of the original JPEG with the same session, 401 after revocation and cleanup on exit. The emulator rehearsal is available for owners before the physical network trial.
- **Web verified locally.** The separate owner dashboard stayed available throughout the Python relay test. Its controls do not yet manage the relay.
- **Next.** With an approved disposable endpoint, reopen the Android app on a physical device and switch between Wi-Fi and mobile data. Use that result to decide whether to add pause and resume controls to the owner dashboard.
- **Acceptance.** Pair once in Android, reopen the app, switch networks, and recover after an outage or restart. Anonymous and revoked devices cannot load photos. The family endpoint cannot reach the dashboard or unrelated NAS services. Check that private images are not shared-cached and that invitations or session credentials stay out of request logs. Record a go/no-go decision and one follow-up backed by the results.
- Production exposure or deployment on the family NAS requires separate authorization.

## Delivered

| Surface | Family MVP |
| --- | --- |
| Android | Signed APK distribution with emulator installation and startup checks. Private HTTPS access with one-time invitation import, protected session storage and connection recovery. Folders with previews, search by tag and confirmed person, saved searches, album and photo curation, owner index controls, and local save, share and collage. |
| Family web | Private family access, folders and previews, tag and person discovery, saved searches, album and photo curation, bounded downloads, and collages with sharing where the browser supports it. The existing web admin controls serve index maintenance. |
| Owner web | Private dashboard on a separate loopback port, with local status, short Android pairing invitations and per-device revocation. |
| Shared service | Read-only FTP or local archive, SQLite index and curation, deterministic search, bounded media reads, backups and recovery, limited revocable sessions, Telegram access and local MCP curation. |

The Android import, invalid-invitation recovery and interrupted sign-in guidance have synthetic coverage. The Android guides describe how to retry and when to request a replacement invitation. The [full delivery ledger](https://github.com/42Azul/chromantis/blob/7fd4edcd01b5e184b5b21128db2b08771a978fc5/PLANNING.md) preserves the shipped milestones, evidence and previous proposals.

The [signed Android build for interrupted sign-in recovery](https://github.com/42Azul/chromantis/releases/tag/android-48015296239) passed installation and startup in CI. The downloaded APK matched the release SHA-256 and passed signature verification.

## Important checks still open

- **One physical Android release check against the NAS.** Use the [recording sheet](docs/src/content/docs/use/android.md#physical-phone-release-checks) and one signed build. Cover first pairing, restart and upgrade with a saved session, revocation, network loss and recovery, previews, saving and sharing, and the two 2003 branches. Include the Android collage memory check and the browser's real share picker if the device allows. Synthetic coverage is already in place. If the reported missing branch or previews recur, confirm the deployed index/configuration before changing parsing or clients. Record the device, build and outcome.

New product work goes into this roadmap when it has a concrete family or owner outcome, an acceptance check and a place in the delivery order. Keep current usage in the [bilingual guides](docs/src/content/docs/) and interface decisions in [DESIGN.md](DESIGN.md).
