# Chromantis Roadmap

The core family MVP is **delivered**. Android is the primary family client. The next cycle focuses on operating the server and making family access easier.

## Top priorities for the next increments

Work in this order. Fix reproducible blockers in sign-in, browsing, saving or sharing and restore Android verification when needed. When a physical-device or NAS check is blocked, take the next independent increment. Keep Android and web delivery status separate.

### 1. Simple owner dashboard

**Read-only dashboard delivered.** The private web page shows the local API and SQLite checks, the last successful index, the latest scan and named invitations and sessions with expiry. An open scan record stays visible until indexing records its outcome. Remote family access shows that verification is unconfigured until there is a supported mechanism.

- **Verified.** With a synthetic archive, a real failed scan preserved the preceding successful index. The dashboard displayed valid invitations and sessions with their expiry, and excluded expired and revoked access, raw errors and credentials. Checked Chromium in light and dark mode and at mobile width. The family API did not serve the dashboard. The dashboard rejected unauthenticated, foreign Host and forwarded requests.
- **Owner controls.** After the read-only page, add issuing short invitations and revoking a device. Show last activity if it can be recorded with low overhead and without collecting photo or search history. Call it “last seen” so an unexpired session is not mistaken for an online device. Verify revocation denies the next protected request for that device while another device continues working. Add a remote-access switch only after the spike identifies a supported mechanism.
- **Access boundary.** Use a dedicated loopback listener and owner authentication. The owner can open it remotely through authenticated SSH forwarding, optionally over their VPN. The family proxy only reaches the family service. Validate the socket peer and an explicit Host allowlist. Check exact origin and CSRF protection for writes. Keep owner actions scoped to existing service operations.

### 2. Guided owner setup

**Read-only setup check delivered.** Run `scripts/check_setup.py` to check the local API, SQLite, the first successful index and access protection. A failing check gives the owner the next step. The check starts from the existing configuration and never rewrites it.

- **Verified.** A synthetic fresh installation reported the missing API and database, then the missing first index. It passed after indexing and continued to pass with the existing configuration and SQLite left byte-for-byte intact. The check failed when the running API allowed unauthenticated reads even with a token in the configuration.
- **Next.** Add a preview for the resumable setup flow that detects existing installations and preserves settings and credentials. Verify the stable HTTPS address and service startup after reboot in later increments. Use the existing short-lived invitation format so the owner can hand the family one invitation containing the server address.
- **Acceptance.** A synthetic fresh installation and an existing installation can both reach the same ready state. Rerunning setup preserves working settings and credentials. A failure identifies what to fix and leaves the previous configuration usable. Android can use the generated invitation and enter after the user confirms the displayed server.

### 3. Short spike for family mobile access without a VPN

**Ready next after the setup check.** Compare Cloudflare Tunnel with a stable HTTPS hostname, one viable alternative, and the existing private-network option as a baseline. Use a disposable service with synthetic data. Record setup steps, whether a domain or account is required, costs, HTTPS termination, provider access to traffic, and how to remove the connector. Prefer a flow where relatives pair once and then open Android over Wi-Fi or mobile data without installing a VPN or managing another account for routine use.

- Prototype owner controls for enable, pause and resume, with clear status and rollback. Pausing must block remote family requests while preserving local access and the private dashboard.
- **Acceptance.** Pair once in Android, reopen the app, switch networks, and recover after an outage or restart. Anonymous and revoked devices cannot load photos. The family endpoint cannot reach the dashboard or unrelated NAS services. Check that private images are not shared-cached and that invitations or session credentials stay out of request logs. Record a go/no-go decision and one follow-up backed by the results.
- Production exposure or deployment on the family NAS requires separate authorization.

## Delivered

| Surface | Family MVP |
| --- | --- |
| Android | Signed APK distribution with emulator installation and startup checks. Private HTTPS access with one-time invitation import, protected session storage and connection recovery. Folders with previews, search by tag and confirmed person, saved searches, album and photo curation, owner index controls, and local save, share and collage. |
| Family web | Private family access, folders and previews, tag and person discovery, saved searches, album and photo curation, bounded downloads, and collages with sharing where the browser supports it. The existing web admin controls serve index maintenance. |
| Owner web | Private read-only dashboard on a separate loopback port, with local API and SQLite checks, scan history status and current family access. |
| Shared service | Read-only FTP or local archive, SQLite index and curation, deterministic search, bounded media reads, backups and recovery, limited revocable sessions, Telegram access and local MCP curation. |

The Android import, invalid-invitation recovery and interrupted sign-in guidance have synthetic coverage. The Android guides describe how to retry and when to request a replacement invitation. The [full delivery ledger](https://github.com/42Azul/chromantis/blob/7fd4edcd01b5e184b5b21128db2b08771a978fc5/PLANNING.md) preserves the shipped milestones, evidence and previous proposals.

The [signed Android build for interrupted sign-in recovery](https://github.com/42Azul/chromantis/releases/tag/android-48015296239) passed installation and startup in CI. The downloaded APK matched the release SHA-256 and passed signature verification.

## Important checks still open

- **One physical Android release check against the NAS.** Use the [recording sheet](docs/src/content/docs/use/android.md#physical-phone-release-checks) and one signed build. Cover first pairing, restart and upgrade with a saved session, revocation, network loss and recovery, previews, saving and sharing, and the two 2003 branches. Include the Android collage memory check and the browser's real share picker if the device allows. Synthetic coverage is already in place. If the reported missing branch or previews recur, confirm the deployed index/configuration before changing parsing or clients. Record the device, build and outcome.
- **Lost response during invitation redemption.** Use the real synthetic HTTPS service to verify the case where the server consumes the invitation and the reply never reaches Android. The same code must remain single-use, and a fresh invitation must restore access. The existing emulator flow covers a simulated timeout, and the service test covers expiration and single use. Close this check as part of setup or the mobile-access spike.

New product work goes into this roadmap when it has a concrete family or owner outcome, an acceptance check and a place in the delivery order. Keep current usage in the [bilingual guides](docs/src/content/docs/) and interface decisions in [DESIGN.md](DESIGN.md).
