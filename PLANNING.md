# Chromantis Roadmap

This file tracks delivery status, upcoming MVPs, and the implementation direction of the project. Use it as the roadmap and progress ledger for Chromantis.

`README.md` is the project index. The [documentation sources](docs/src/content/docs/) cover installation, usage, maintenance, and development. This document explains what is already shipped, what is ready next, and what is intentionally deferred.

**Signed APK installation gate:** CI now installs the final, persistently signed APK on its disposable emulator and requires a successful launcher start and a running app process before uploading it for release. The first signed run exposed that the integration runner can leave the app already uninstalled (`DELETE_FAILED_INTERNAL_ERROR`). Cleanup now checks package presence before uninstalling and still fails if removal of an installed package fails. Verified on main `56af984` in Android run `47545629890`: signed APK installation succeeded, launcher returned `Status: ok`, and the app process was present. All 34 JVM and 14 Android integration tests passed. Next: simplify initial pairing while keeping physical-phone upgrade/session checks open. This does not replace physical-phone upgrade/session checks. Web is unchanged.

## Status Legend

- `Done`: shipped and reflected in the current codebase
- `In Progress`: implemented in part, with explicit remaining delivery or validation work
- `Ready Next`: next implementation target, scoped enough to build now
- `Planned Later`: intentionally deferred
- `Open Risks`: unresolved cross-cutting concerns

## Platform priority

**Android is the primary family client.** Bring the existing web tag discovery flow to Android before optional web polish or the collage. Make the Android build and emulator validation available if they block delivery. Shared service work and serious regressions can proceed independently. Track Android and web delivery separately, and start new family features such as collages in Android after tag parity.

## Top priorities for the next increments

Set on 2026-12-08. Work through these three priorities in order, while keeping critical family regressions and Android verification actionable. If a NAS or phone check is blocked, continue with the next independent increment. Android remains the primary family client.

1. **Simple owner dashboard.** Start with a read-only page that answers whether Chromantis is running, when it last indexed, and whether remote family access is off, running or unavailable. Show named invitations and sessions with expiry. Add last activity only where it can be recorded with low overhead and without collecting photo paths or queries. Label it “last seen” rather than implying the device is online. Next, let the owner issue short invitations, revoke one device and control remote family access from the same page. Verify that revoking one device blocks its next protected request and leaves other sessions working. The dashboard stays on a separate loopback listener. The owner can reach it remotely through authenticated SSH forwarding, optionally over their VPN. The family proxy only reaches the family service. See [Local server administration console](#local-server-administration-console).
2. **Guided setup for the owner.** Reuse the current installer, settings and one-time invitations. The first increment is a read-only setup check available from the dashboard or CLI that reports the service, database, index and connection status and gives the next action. Follow with a resumable setup flow that detects an existing installation, previews changes, preserves credentials, and verifies the HTTPS address and startup after reboot. Once the service is ready, let the owner create a short invitation with that address for Android. Acceptance: a synthetic fresh install and an existing install both reach the same ready state, and rerunning setup neither resets working settings nor rotates secrets. See [Simple private setup and reconnection](#simple-private-setup-and-reconnection).
3. **Short spike for family mobile access without a VPN.** Compare Cloudflare Tunnel with a stable HTTPS hostname, one viable alternative, and the existing private-network option as a baseline. Evaluate which option lets a relative pair once and then open Android over Wi-Fi or mobile data without installing a VPN, entering an address again or managing another account for routine use. Use a disposable synthetic service. Verify actual setup steps, domain and operating cost, HTTPS, handling of private photo traffic, and recovery after a reboot or outage. Prototype owner controls for enable, pause and resume, with a connection status and a clear rollback path. Pausing must block remote family requests while preserving local access and the owner's private dashboard. Confirm that anonymous and revoked devices cannot load photos and that the family endpoint cannot reach the dashboard. Record a go/no-go decision and the smallest follow-up. Enabling external access on the family NAS requires separate deployment authorization. See [Direct HTTPS access from Android](#spike--direct-https-access-from-android).

## Latest Requests and Delivery Order

Reviewed against `main` and the family product requests on 2026-11-22. Keep the existing milestones below as the delivery ledger; this table makes their priority and remaining work explicit.

| Request | Current delivery | Next concrete outcome |
| --- | --- | --- |
| Phone test: absent previews, saving/sharing, missing `2003(2)` and date formats | Reported in the 2026-11-22 roadmap update; not yet verified as fixed | Follow the four phone-test tasks below in their stated order, across Android and browser |
| A friendly, visual app with coherent icons and light/dark appearance | Android library, album review, classification, search and sign-in have reviewed synthetic captures; the browser has appearance settings | Resolve the phone preview/export reports first, using MVP 20A's design criteria; then redesign the family web review and search surfaces |
| Classify as well as browse; optional swipe review | Album suggestion cards and per-photo review with explicit buttons and undo exist | Compare batch selection and photo review on the same synthetic album; test cancelled gestures and correction before extending the pattern |
| Strong authentication, free by default, little maintenance | Local one-time invitations, revocable limited sessions, HTTPS checks and Android Keystore persistence exist | MVP 20B reviews the complete trust boundary and recovery flow; an optional passkey prototype follows only with a stable trusted HTTPS origin |
| A useful APK, not just screenshots | CI builds and verifies an installable debug APK and checksum; launcher recreation and fresh launch are tested | Finish the combined person/tag interaction test; keep physical-phone, private-LAN and device-key checks as an explicit release gate |
| Short English README and portable bilingual documentation | Static Astro/Starlight documentation and English/Spanish guides are shipped | Update both languages and synthetic examples in the same feature change; keep installation, Android and browser guides easy to reach |
| People, index tools, chat and later local models | MVP 19C and the rules-first portion of 19D are partly implemented | Continue their scoped work after the family UX/auth increments; measure optional model trials before adopting any NAS workload |
| Operator-reviewed MCP curation and places/map | The local stdio curation trial is shipped for synthetic albums; curated place labels are already searchable | Evaluate hosted proposals only with approved data, and build the private place list before choosing a map provider; keep these behind the phone-test follow-up |

**Execution order:** follow the three top priorities above for the next increments. Keep critical family regressions and Android verification actionable, and use the sections below to track delivery and remaining phone checks.

### Android browsing, search, and curation

- Keep **Folders** grounded in the archive hierarchy. Preserve the active breadcrumb, page and
  scroll position on return. Evaluate folder-only name filtering and explicit name/date ordering
  over the complete folder listing, including paged results.
- Folder-name filtering: the shared folders API now filters display and indexed album titles inside a year before pagination. The offline HTTPS fixture finds two identically named albums on separate branches of 2003, including the album originally beyond the first page. Android offers an explicit field in the year list. The synthetic Compose fixture checks zero matches, recovery with a matching title, both themes, and return from the gallery with the filter intact. The year list on the family web now uses the same filter.
- Folder ordering: the shared API supports alphabetical title order and the existing descending timeline order before pagination. The offline family HTTP fixture checks the same year with a corrected date and a one-result page size for both orders. Android adds folder, name and date order controls within each year. The Compose walkthrough combines name order and filtering, checks that the selected order survives a gallery visit, and switches to date order with date provenance. The web year list has the same three options. The offline Chromium fixture combines name filtering and sorting across two distinct same-title albums, visits the second gallery, checks return and changes to date order. Next: verify on a physical phone alongside the independent Organize work below.
- Keep **Search** for retrieval by album, confirmed person or tag, with visible filters, clear
  result types and a return path that keeps the query. A gallery opened from Search can be viewed,
  saved and shared, without surfacing tagging or review actions.
- Keep album and photo tagging under **Organize** and explicit actions from **Folders**. Android **Elegir álbum** opens a paginated, title-filterable album picker from the review queue, shows paths to disambiguate names, and opens the existing editor. The synthetic Compose fixture selects Ana, saves from the picker, returns to the filtered list and finds the album by alias in Search. Android **Clasificar fotos** opens the paginated editing grid from the chosen album. The synthetic Compose fixture applies one tag to a single photo, applies and removes a batch tag, and verifies that the independent single tag survives. Android asks before discarding pending photo-review decisions. The Compose walkthrough cancels a drag, undoes a mark, resumes after a dismissed discard prompt, and verifies that discarding writes no person links. Next: verify on a physical phone and compare the effort of batch selection and swipe review on the same small album. The web keeps its album entry from browsing.

### Family discovery, visual identity, and keepsakes

**Priority:** Fix reproducible blockers in sign-in, browsing, retrieval, saving and sharing first. A physical-device check or missing signing credential can stay open while independent product work ships. Then deliver F1 and F2 in order. Apply F3 to every touched screen from the first increment. Keep the existing MVP entries as the delivery ledger.

#### F1 — Browse and search by tag · Delivered on Android and web

- Add a visible **Tags** entry inside Search on Android and the family web. Start with one shared, permission-scoped, paginated catalog from existing indexed and curated tags. List labels and counts for the selected result type. Filter tag names locally when the catalog is complete or through the catalog API when paginated. Render tags on album and photo details as shortcuts into Search.
- Support exact tag-only search for albums and manually tagged photos, with a clear result-type switch. Add removable year and person filters and retain the query and list position when opening a result. Show album-level evidence on album matches and photo-level evidence on confirmed photo matches. Keep folder navigation and editing in their existing destinations. Reuse tag normalization and SQLite; keep MCP-produced labels discoverable through the same metadata path.
- Next Android slice: reuse the existing catalog API for album and manual photo tags, with name filtering and click-to-search. Then bring year/person refinements, detail shortcuts and result restoration to Android. Verify the Compose flow on synthetic data and produce an installable APK when signing is available.
- Acceptance: from Search, find **Playa** without knowing it's an existing tag, open matching albums or photos, narrow to a year, clear a filter, open a result and return to the same results. Cover case/accent handling according to existing normalization rules, empty results, pagination, a tag edited through the current curation path, and permission-scoped counts. The catalog works with the archive disconnected.

**First web increment:** Search lists album tags with deduplicated album counts and opens exact matches from indexed and curated labels. The active tag can be cleared and survives a round trip to the album. Verified with the disconnected archive, including a curated label, accent normalization and catalog pagination. Next, add the manual-photo catalog and bring Android to parity.

**Manual photo tags on the web:** The same catalog switches between albums and manually tagged photos. It counts only searchable photos and opens the existing exact photo search. The disconnected fixture verifies that a newly saved label is discoverable and only the tagged photo is returned. Next: filter label names in the catalog, then bring Android to parity.

**Catalog name filter:** Both web catalogs filter the full SQLite result set before pagination, ignoring case and accents. The disconnected fixture verifies an empty filter result followed by a partial name that opens the exact photo search. Next: Android catalog parity.

**Combine album tag and search:** Submitting an album search keeps the active exact tag until it is cleared. The offline browser fixture verifies that a nonmatching year returns no albums, a matching year returns the tagged album, and clearing the tag expands the results. Android parity still needs a Gradle/SDK and emulator environment for build and theme verification.

**Album tag shortcuts:** Opening an album from browser results shows its indexed and curated labels. Each opens the exact album search without loading photos. The offline Chromium fixture verifies the shortcut for a curated label. Next: photo detail shortcuts and Android catalog parity.

**Photo tag shortcuts:** Opening a photo in the family browser shows its saved manual labels. Each opens the exact photo search. The offline Chromium fixture verifies that the shortcut works even when the requested original is unavailable and that searching does not reopen it. Next: Android catalog parity when its validation environment is available.

**Removable refinements on tag-only album searches:** The exact tag is enough to start a refinement, and album disambiguation respects that tag. The offline fixture applies and removes year and person filters independently, including an empty combined search. Next: Android catalog parity when build and theme verification is available.

**Search field after a refinement:** The family browser restores the base query after applying a guided album filter. The offline Chromium fixture verifies the field is empty for a tag-only search while the year or person remains visible as a removable filter. Next: Android catalog parity when its build and theme verification environment is available.

**Return to the matching album card:** The family browser restores focus to the album opened from results, using its indexed path, with a fallback if the album no longer matches. The offline Chromium fixture verifies focus on the exact tag result after opening it and returning. Next: Android catalog parity when its build and theme verification environment is available.

**Android catalog fixture:** The offline HTTPS fixture now verifies that an exact manual photo tag returned by the catalog opens only its photos, without a person filter, across pages. A partial label returns no exact matches. Next: connect the Compose catalog to these endpoints and verify it on an emulator.

**Android catalog client:** The Kotlin client reads paginated album and manual-photo tag catalogs and opens exact album or photo matches through the shared API. JVM coverage checks the label, count and pagination response. The native integration test is prepared for the offline HTTPS fixture. Next: connect the Compose catalog, run it on an emulator and inspect both themes before shipping the screen.

**Android catalog screen:** In Search, open Tags, switch between album labels and manual photo labels, filter by name and open exact matches. The Compose fixture covers both catalogs and captures the tag screen in light and dark. Next: add year/person filters to tag results and shortcuts from the album and photo details.

**Android album tag refinements:** Exact album results reuse guided year and person filters and keep the selected tag when removing either filter. The synthetic Compose fixture exercises adding both filters, zero matches and removing each filter. Next: photo search filters and tag shortcuts from album and photo details.

**Android photo tag and person:** From the photo tag results, a name or alias narrows the exact match to confirmed photos. Removing the person filter restores the tag results. The synthetic Android fixture checks two photos with a shared tag and only one person confirmation. Next: add a photo year filter through the shared query and open exact searches from detail tags.

**Photo year query for Android:** The shared photo search API accepts an exact four-digit album year alongside a manual tag or a confirmed person. The offline HTTPS fixture verifies tag-only and combined matches across years, including pagination and invalid years. Next: add a removable year filter to the Android photo tag results and verify both themes.

**Android photo tag year:** Exact photo tag results can also be narrowed by the album year. The Compose fixture combines a year and a confirmed person, verifies an empty result and removes the year while keeping the person. Next: open exact searches directly from album and photo detail tags.

**Android album tag shortcuts:** Album galleries show their indexed and curated labels. A label opens exact album results, keeps galleries opened from those results in browsing mode and provides a return path to the original album. The synthetic Compose fixture verifies the shortcut, the return path and both themes. Next: open exact searches directly from the manual tags in the photo viewer.

**Android photo tag shortcuts:** The viewer reads saved manual labels independently of the original photo and opens exact photo results from each label. The synthetic Compose fixture opens a label and returns to the photo and the prior result list, with both themes captured. Next: verify list position and active filters on return from paginated Android searches.

**Android paginated return:** The paged album list and photo grid retain their scroll state while the result page reloads. The synthetic Compose walkthrough checks the second page of an exact photo tag search with a year filter, opening a photo near the end and returning to the same visible result. Next: verify the equivalent scroll-position behavior for paginated album tags, then start the Android collage.

**Android paginated album return:** The Android Compose walkthrough filters the album catalog, opens exact matches, applies a year, and opens an album near the end of page two. Back preserves the year, page and list position in both appearances. Web tag discovery was delivered separately above. Next: Android collage from a bounded gallery or search selection.

**Web keyboard return from a photo result:** Opening an album from exact photo results and returning restores focus to that photo's album button by indexed path. The offline Chromium fixture verifies keyboard return and the retained tag. The album-cover fixture checks focus on the original album card after saving with 200% text. Next: include saved tag searches in the Android-first discovery work.

#### F2 — Make a family collage from search · In Progress

- Add **Make collage** to a gallery selection or photo search results, alongside existing export actions. Start on Android. Offer a small selection of matching photos, a simple grid and a preview. Allow replacing and reordering photos, then save an ordinary image and use the existing share flow. Let someone make a collage from **Playa** across years without moving or copying originals in the NAS.
- Use bounded preview decoding and local composition with existing media permissions. Pull only user-selected images, respect unavailable photos, strip source metadata from the output, and share only after explicit user action. Keep this on demand and benchmark the maximum selection before expanding it.
- Acceptance: select photos from a tag search, remove one, change the order and export an image containing exactly the displayed set. Validate failed previews, cancellation and mobile memory cost with synthetic photos. Explore a dated contact sheet or a second layout only after the simple grid works.

**Android gallery collage:** Select two to four photos in one gallery on Android 10 or later with previews enabled. The phone assembles their bounded previews in selection order, shows the result, and saves a new JPEG locally on request. The synthetic Compose fixture opens the preview in both themes and saves it to MediaStore. Next: offer the action in exact photo search and add ordering, removal and sharing. Web collage is pending.

**Android collage from photo search:** Exact photo tag results reuse selection and local JPEG export across albums on the current page. The real Compose fixture selects two tagged photos from different years, previews both themes, saves, and resumes the same search. Next: allow removing and reordering photos in the preview and share the resulting JPEG. Web collage is pending.

**Android collage editing:** The preview lets families move a photo earlier or remove it while keeping at least two. The synthetic photo-tag walkthrough selects three photos, removes one, changes the ordering and saves the revised JPEG. Next: share the revised JPEG directly from Android and verify unavailable previews and cancellation. Web collage is pending.

**Android collage sharing:** The edited preview opens the Android share sheet with a temporary JPEG via the existing read-only URI grant. The synthetic photo-tag walkthrough verifies the chooser, the exported JPEG dimensions and edited photo order, and return to the same preview. Next: verify unavailable previews, cancellation during loading and the maximum selection's memory cost. Web collage is pending.

**Android collage recovery:** A missing thumbnail blocks export and offers an explicit retry. The synthetic photo-tag walkthrough selects four indexed photos, with one original absent, tries again, and removes the unavailable photo before completing the same edited export. Closing a failed preview preserves the selection. Rendering checks cancellation between downloads and releases an unfinished canvas after a failed load. Next: measure the four-photo memory cost and verify cancellation while a thumbnail is still loading. Web collage is pending.

**Android collage bounds:** The preview marks the photo whose thumbnail failed. The synthetic Compose fixture verifies the marker and recovery. The Android renderer test exercises four 480 × 480 inputs sequentially, with one live source bitmap and a 960 × 960 output bitmap (4.39 MiB combined pixel allocations, excluding codec and UI overhead). A controlled suspension verifies cancellation stops later thumbnail requests. Next: verify end-to-end memory on a physical phone before increasing the limit and evaluate a web collage. Web collage is pending.

**Web album collage:** Select two to four photos on one album page to preview a grid and download a JPEG. The browser builds it locally from the existing thumbnail endpoint. The synthetic Chromium walkthrough verifies selection order, JPEG download, both themes, and return to the same selection. Next: offer the same action from photo-tag results and evaluate a native share action in supported browsers.

**Web collage from photo tags:** The exact photo results offer the same two-to-four-photo collage action. Chromium verifies two photos with a shared manual label from different albums and years, their selection order, JPEG download in the browser, and return to the same selection in both themes. Next: evaluate the existing browser share capability for a generated JPEG.

**Web collage sharing:** On browsers that accept JPEG files via Web Share, the preview offers sharing on an explicit press and keeps download available. The Chromium fixture substitutes a share target and verifies user activation, matching download bytes, cancellation, failure, and unsupported-browser fallback. Next: verify the native browser picker and total Android memory cost on a physical phone, and consider web preview ordering after that check.

#### F3 — One Chromantis visual identity · Active design direction

- Apply the shared visual direction in [DESIGN.md](DESIGN.md) to Android and the family web. Start with a matched Search/Tags flow in light and dark mode. Give both clients the same vocabulary, typography roles, rounded icon style and semantic colors while following native navigation patterns.
- Prototype a small original mantis mark that suggests seeing many colors. Test a monochrome silhouette at launcher size and a restrained color variant for a few intentional moments. Keep the photo archive visually dominant and the home surfaces focused on browsing, searching and resuming.
- Acceptance: compare the same synthetic journey across phone and browser. Verify contrast, touch and keyboard use, text scaling and an understandable empty state. Publish captures and complete the journey with real controls before marking the work done.

#### Next family experiments

- Let families reopen a useful tag/year/person combination, then use it to create a collage or add matches to a private collection.
- **Android saved photo-tag shortcut:** The tag catalog opens one explicitly saved photo search with its year and person filters. It is local to the family session because the service's saved-search API uses Telegram chat IDs. The Compose fixture verifies reopening an exact label with both filters through the serialized shortcut. The launcher test saves a filtered query, closes and relaunches the real activity, reopens the same results, and clears the shortcut with its own action. Next: verify on a physical phone and evaluate additional shortcuts or shared family storage. Web tag shortcuts are pending.
- **Android saved photo-tag list:** The catalog keeps the three most recently saved distinct tag/person/year combinations, displays their filters, and removes entries individually. The launcher fixture checks compatibility with a previously saved single shortcut. The Compose walkthrough saves two different searches and verifies both remain available. Next: verify on a physical phone.
- **Web saved photo searches:** Save up to three exact photo-tag or confirmed-person searches, including the optional manual tag on a person search. The browser keeps them in the current tab and clears them on sign-out. The Chromium fixture saves two tags, reloads, reopens two exact results, removes one shortcut and checks that signing out clears the other. The catalog was inspected in both appearances. The web now filters exact-tag and confirmed-person photo results by album year. The Chromium fixture narrows two matches to one, restores the year after reload from a shortcut, opens a legacy shortcut without a year returns from the album with the filter intact and clears the year to recover both matches. Next: verify the filtered return from an album on a phone browser and review Android physical-device checks.
- **Android year filter for confirmed people:** After searching by name or alias in **Photos by person**, Android narrows individually confirmed photos by album year using the existing endpoint. The synthetic walkthrough checks an empty year, removal, and return from the viewer with the matching year still selected. The web already supports this filter. Next: let Android save and reopen person-first searches with their year and optional manual tag.
- **Android saved confirmed-person searches:** **Photos by person** can save a confirmed-person query with the album year and optional manual tag. The existing Android tag catalog reopens it from the same three-search list and retains compatibility with saved tag-first searches. The synthetic walkthrough saves Anita with the 2023 filter and a manual tag, then reopens that combination from the catalog. The web already has this capability. The launcher test closes and relaunches the activity, reopens the saved alias, year and manual tag, and verifies sign-out clears the shortcut. Next: repeat on a physical phone and include an OS process restart.
- **On this day:** The shared folders API accepts an exact month and day across years, using indexed or corrected album dates. The family-session HTTP fixture verifies two years, date provenance, pagination, invalid dates and search with the archive disconnected. Android adds one entry in Folders using the device calendar day and shows the effective date with its provenance. The synthetic Compose fixture opens a dated album, returns to its results, and captures both appearances. Older servers require an update. Web offers the same day under the album timeline. The synthetic Chromium flow checks the exact date, provenance, both appearances, and return from the album. Next: verify on a physical phone.
- Audit tag usefulness with a synthetic vocabulary containing similar names. Try a curator-only alias or merge workflow if duplicate labels make discovery harder. Keep curation and automation under existing roles and preserve provenance.

### Signed APK distribution

Delivered: persistent-key signing succeeded in Android verification run 46243837959. The Android release workflow publishes the verified APK and checksum as GitHub Release assets after successful main builds, with a permanent direct download linked in README. The initial release publication passed in run 46244564306. Keep the signing key backed up privately.

## Simple private setup and reconnection

**Status:** `Ready Next`, priority 2 for guided owner setup. Start with the shared read-only setup check for the dashboard and CLI. Audit the actual home deployment before choosing a network provider.

**Family outcome:** The owner configures private connectivity and HTTPS once. A family member installs the signed APK, pairs once, and subsequently opens the app without typing an address or starting a terminal. After a NAS or phone restart, connectivity and the existing scoped session recover automatically where the platform supports it.

**Private-network comparison:** Evaluate Tailscale on the NAS and Android, with MagicDNS and Tailscale Serve proxying HTTPS to the existing loopback API. Keep application invitations and revocation as the app access layer, and restrict network policy to the required server/port. Check the household size against the current Personal plan and test compatibility with another VPN on Android. Offer Android always-on VPN guidance and a connection-settings shortcut where supported. Verify Serve proxy headers against Chromantis origin and local-proxy checks before recommending configuration. Keep any existing private-network deployment usable.

**Pairing preparation:** The shared invitation service accepts a bounded lifetime (60–86400 seconds), retaining the existing 24-hour default. Synthetic SQLite verification covers short expiry and rejected invalid lifetimes. A committed clock-controlled regression also verifies rejection exactly at the expiry boundary, successful redemption of a longer-lived invitation, single-use enforcement and resolution of the resulting session. Android and web usage are unchanged. The owner CLI now accepts `invite LABEL --minutes 10` (1–1440 minutes); invalid durations fail before opening the database. Synthetic CLI/SQLite checks verify ten-minute expiry and one-time redemption. EN/ES private-access guides document the command. Android can use the generated code through existing manual sign-in; web remains unchanged. Owner CLI `--server https://host` now emits a versioned JSON pairing payload containing only the HTTPS origin and one-time invitation. Invalid origins are rejected before database access. Synthetic CLI checks cover payload redemption and invalid origins. Android import is implemented on the verification branch: pasted JSON fills the visible server and ephemeral code without connecting; the existing Connect action confirms redemption. Verified in Android run 47732299211: 36 JVM and 14 integration tests passed; the synthetic HTTPS flow rejects invalid JSON, fills the visible server, waits for explicit sign-in and opens the library. Light/dark captures reviewed. EN/ES guides updated. Signed APK installation remains gated by main CI. Delivered in main 0ea8aad; signed APK install/start verified in run 47753469654. Next verification increment: rejected invitation → retained server and sign-in screen → replacement invitation → successful HTTPS sign-in. Verified in Android run 47806067287 (retry after an emulator timeout): 36 JVM and 14 integration tests passed. Android now provides sign-in-specific connectivity feedback: uncertain redemption may require a new invitation if the old code is subsequently rejected. Existing-session retries keep their existing message. Verified in run 47990531717: 36 JVM and 14 integration tests passed. A simulated redemption timeout displays the guidance, retries, rejects the synthetic invalid code and accepts a replacement via HTTPS. Full guidance reviewed in light/dark; EN/ES guides updated. This does not simulate a real response lost after a server commit. Next: verify that transport-level scenario and session revocation with synthetic data. Physical-phone recovery remains open.

**One-time owner setup:** Extend the existing setup with a resumable connect/check command that detects existing configuration, preserves secrets, reports the stable HTTPS address, and checks startup after reboot. Show the proposed changes before applying host or network settings. Generate a short-lived pairing QR/link containing the intended server and an expiring one-time family invitation. Avoid owner credentials in pairing output. Validate HTTPS origin and show the server identity before redemption; keep QR secrets out of logs and third-party QR services.

**Android daily experience:** Pair by QR or manual fallback, retain the server address and existing Keystore-protected session, and reconnect on app open. Distinguish an unreachable NAS, unavailable private network, expired session and an HTTPS error. Offer a specific recovery action, preserve the current navigation and avoid repeated sign-in for temporary outages. The app should not claim a VPN is disconnected based solely on a failed API request.

**Android connection feedback:** DNS lookup, connection refusal, unreachable route and timeout explain that the server cannot be reached and suggest checking connectivity or an optional private network before retrying. TLS errors retain their separate message; no VPN state is inferred. Verified acceptance: JVM error classification and a synthetic production `LoadContent` connection refusal → Retry → restored content, with two load attempts and no session-expiry callback, in light/dark captures. The full HTTPS fixture walkthrough also passes. This component check does not claim physical-phone or NAS reconnection verification. **Web:** unchanged. EN/ES Android guides explain recovery. Next: audit the actual private deployment and prototype one-time pairing; physical reboot and network-transition checks remain open.

**SSH alternative:** Document a saved SSH host alias with a dedicated key and verified host fingerprint for owner maintenance and the existing desktop tunnel. Assess automatic reconnection for that maintenance workflow. Compare WireGuard configuration if existing household infrastructure supports it. Evaluate phone setup, certificate maintenance, revocation and recovery cost before choosing an alternative.

**Spike acceptance:** Record first setup and repeat-use steps on one NAS and Android phone. Test NAS reboot, phone reboot, Wi-Fi to mobile-data transition, temporary outage, device revocation and recovery with a new invitation. Verify only the intended application service is reachable under the network policy. Report CPU/idle memory, external dependencies and actual free-plan limits. Publish a small implementation decision and one executable next increment. Physical deployment is a separate authorized operation.

**Official references checked 2026-12-04:** [Serve](https://tailscale.com/docs/features/tailscale-serve), [HTTPS](https://tailscale.com/docs/how-to/set-up-https-certificates), [Android](https://tailscale.com/docs/install/android), and [Personal plan](https://tailscale.com/docs/account/manage-plans/free-plans-discounts).

### Spike — Direct HTTPS access from Android

**Status:** `Ready Next`, priority 3. Time-box the comparison around ordinary family use and owner control from the local dashboard.

**Outcome:** Pair once, then open the Android app over Wi-Fi or mobile data using a stable HTTPS address and a revocable, limited session. Compare a managed outbound HTTPS tunnel, starting with Cloudflare Tunnel, with a second viable approach and the existing always-on private-network option. Choose based on family usability, security, cost and NAS maintenance.

**Investigation and prototype:**
- Verify current provider documentation, free-plan limits, domain requirements and cost, media-transfer terms, TLS termination, logs, caching and provider access to traffic. Record external dependencies and a practical exit path.
- Draw the trust boundary from Android through the tunnel to the loopback API. Evaluate application authentication alone versus an additional identity gateway. Audit invitation guessing/replay, session expiry and revocation, per-photo authorization, proxy headers, exact origins, HTTPS validation and request limits before recommending public reachability.
- For an identity gateway, prototype native Android login with the system browser and supported return flow, credential renewal, logout and lost-device revocation. Keep shared gateway credentials and owner tokens out of the APK. Confirm that API/image requests receive useful authentication errors rather than an unexpected HTML sign-in page.
- Keep the NAS connector narrowly scoped to the Chromantis service. Verify administration, SSH, FTP and unrelated NAS routes remain unreachable through it. Disable shared caching of private responses and check invitation/session values do not enter request logs or analytics.
- Use synthetic data for a disposable proof of concept. Test initial pairing, reopening after restart, Wi-Fi/mobile transitions, expired sessions, revoked devices, unavailable tunnel and interrupted image downloads. Measure startup steps, idle memory, latency and large-photo behavior.
- Design an idempotent setup/check command with persistent service startup, actionable diagnostics and rollback. Validate correct proxy settings with the existing application checks.

**Deliverable and acceptance:** Commit a comparison and go/no-go decision with measured results, remaining risks and the smallest Android-first implementation increment. Demonstrate pairing once and reopening the synthetic app without manual VPN interaction, denial of anonymous and revoked image requests, and recovery after an outage. Production exposure of the family NAS requires the owner's separate deployment instruction.

## Local server administration console

**Status:** `Ready Next`, priority 1. Start with read-only status and an invitation/session overview. Reuse existing administration, scan history, configuration and audit services.

**Owner outcome:** Open a local web page on the NAS to inspect server health, API activity and configuration, and carry out bounded maintenance tasks. Support remote owner access through the existing authenticated SSH local-forward workflow.

**Network boundary:** Run the console on a dedicated loopback listener bound explicitly to 127.0.0.1 and, if enabled, ::1. Keep its routes outside the family API listener and every HTTPS tunnel/proxy publication. Validate the actual socket peer and an explicit Host allowlist; forwarded headers cannot grant local access. Protect the console with owner authentication or a CLI-issued short-lived local session, exact-origin checks and CSRF protection for writes. Test cross-origin requests and DNS rebinding defenses. A loopback bind alone does not establish owner identity.

**First increment — status and calls:** Show version, uptime, API/bot state, last successful index, current scan, SQLite readiness, preview-cache usage and recent sanitized errors. Add a bounded API-call summary by route template, response status, latency and time window. Reuse existing measurements where possible; otherwise introduce a small bounded in-memory aggregate. Redact query strings, tokens, invitation codes, headers, photo paths and family identities. Offer manual refresh and modest optional polling while the page is visible. Mark missing or unavailable measurements clearly and measure monitoring overhead.

**Configuration increment:** Display effective safe settings and their source, with secrets masked. Add a small allowlist of editable settings, input validation, previewed changes and an explicit indication of restart requirements. Save atomically with restrictive file permissions and a recoverable prior configuration. Reuse existing parsing and restart mechanisms; expose only supported operations. Initial candidates are preview budgets, indexing settings and connection diagnostics. Secret rotation uses a dedicated write-only flow.

**Maintenance increment:** Reuse the owner scan trigger and lock, scan history, invitation/session revocation and backup verification tools. Show progress and actionable failures. Keep restore and other destructive recovery in the CLI until a separate reviewed workflow is defined. Every action must check authorization server-side and use service calls with fixed arguments.

**Acceptance:** Synthetic fixtures demonstrate a healthy instance, failed source, scan in progress and recovered failure; the last complete index stays visible. Verify request summaries are bounded and redacted. Confirm the console is unreachable from LAN interfaces and the family tunnel, and rejects unauthenticated writes, unapproved Host headers and cross-origin requests. Validate configuration failure and rollback without corrupting existing settings. Complete a synthetic browser walkthrough in light/dark mode and document the local address and SSH-forward command.

## Current State

Chromantis currently provides:

- source-agnostic, read-only archive indexing from either FTP or a local root
- deterministic path parsing and deterministic tagging
- SQLite persistence with migration-aware startup
- deterministic search over years, year ranges, titles, tags, and curated people aliases
- a Telegram bot with multi-image replies, persistent browse sessions, mixed-folder disclosure, guided onboarding, per-chat English/Spanish language preferences, plain-text query handling, and explicit `owner`/`admin`/`viewer` auth management
- a shared application/query service used by both Telegram and the local HTTP API, with an optional local model interpreter and a rule-based default
- a local HTTP API for search, indexed image delivery, persistent browsing, query interpretation, people curation, and role-based chat and invite administration
- guided people curation in Telegram and per-chat recent and pinned searches shared by Telegram and the API
- direct photo browsing from Telegram person cards and home or command shortcuts to both search histories
- optional image enrichment with model provenance and opt-in search over captions, OCR, and object tags
- incremental indexing with stored sync summaries, a cron recipe, and bounded enrichment retries
- a browser interface for visual search, browsing, people, saved searches, and role-based administration
- browser-based album review with name-only tag suggestions, manual tags, curated people and limited viewer permissions
- batch acceptance and rejection of repeated name-based album suggestions without photo reads
- the batch API also accepts a replacement tag per album in the same transaction. The synthetic regression covers mixed decisions with the archive offline and verifies they survive a full reindex. The browser batch controls also offer correction per album and retain the replacement tag when returning from the individual editor. A browser logic regression also checks that the replacement survives a failed save and a valid revision change caused by saving another group.
- local browser-only family sign-in with one-time codes and revocable SQLite sessions
- album aliases, notes, and title and date corrections shared by the browser and Telegram
- optional local thumbnails with a disk budget and an index freshness indicator
- opt-in JPEG capture dates with separate camera, album and file-time provenance
- manually curated album places and a dated timeline shared by the browser, API and Telegram
- revocable, expiring browser links that grant read-only access to one album
- consistent, locally verifiable SQLite backup and fresh-path recovery
- a transport-neutral read-only MCP tool trial scoped by a revocable one-album grant
- optional OpenCode MCP folder curation over stdio, with live whole-library or selected-album browsing and opt-in SQLite edits

Not implemented yet:

- production semantic embeddings or model-based reranking (MVP 14 remains an optional experiment)
- automatic face identification (manual person links are implemented)

Current architecture map:

- `source/` and `parsing/`: archive access and deterministic metadata extraction
- `db/`: SQLite schema, migrations, persistence, and audit storage
- `search/`: deterministic retrieval logic
- `app/`: shared product/query logic and rule-based request interpretation
- `api/`: local HTTP surface
- `bot/`: Telegram-specific interaction layer

## Shipped MVPs

### MVP 0 — Archive Foundation

**Status:** `Done`

**Goal:** Build a reliable archive index without changing the original photo source.

**Deliverables:**

- archive scanning from FTP and local roots
- read-only source access and root confinement
- deterministic path parsing and tag derivation
- SQLite indexing and full reindex flow
- scan progress logging and depth-limited traversal

**Acceptance:**

- indexing works from the configured source root
- no archive write operations are used
- scanner, parser, and source safety behavior are covered by tests

### MVP 1 — Search and Retrieval

**Status:** `Done`

**Goal:** Make folders and images retrievable through deterministic search and Telegram delivery.

**Deliverables:**

- folder and image search
- exact year and inclusive year-range queries
- curated people aliases and folder links
- deterministic reasons attached to results
- Telegram media replies, multi-image flows, session continuation, and mixed-folder disclosure

**Acceptance:**

- `/folders`, `/images`, `/random`, `/more`, and `/years` work against the SQLite index
- people aliases and year ranges affect retrieval correctly
- results explain why they matched

### MVP 2 — Product Service Layer

**Status:** `Done`

**Goal:** Move product logic out of Telegram handlers and make it reusable.

**Deliverables:**

- shared application/query service
- local read-only HTTP API
- invite-based auth and stored chat roles
- audit storage for auth and curation actions
- rule-based plain-text interpretation for Telegram

**Acceptance:**

- Telegram and API run on the same shared query layer
- invites can authorize new chats
- plain-language text is rewritten into deterministic search actions
- API behavior and legacy DB migration are covered by tests

### MVP 3 — Stability and Migration Safety

**Status:** `Done`

**Goal:** Keep local deployments stable while the schema evolves.

**Deliverables:**

- migration-safe startup for legacy SQLite databases
- schema regression tests for older local DBs
- explicit contributor guidance to preserve startup compatibility

**Acceptance:**

- `Repository.init_schema()` works on both fresh and legacy DB files
- schema changes include compatibility coverage

### MVP 4A — Explicit Telegram Auth and Admin Management

**Status:** `Done`

**Goal:** Make Telegram auth, roles, and small-deployment admin operations explicit instead of relying on implicit allowlist behavior.

**Deliverables:**

- explicit effective principal resolution for `owner`, `admin`, `viewer`, and unauthenticated chats
- static owner and static viewer compatibility through allowlists without implicit admin fallback
- Telegram invite management:
  - list active invites
  - revoke active invites
  - show invite expiry and usage
- Telegram chat management:
  - list effective authorized chats and auth mode
  - change dynamic chat role
  - revoke dynamic chat access
- expanded audit events for role changes, invite revocation, and actor-aware access revocation

**Acceptance:**

- role checks are consistent across Telegram commands
- role changes and invite revocations are auditable
- existing DBs still migrate without manual intervention

### MVP 4B — Local API Auth/Admin Parity

**Status:** `Done`

**Goal:** Expose the same explicit auth and admin operations through the local API so future clients do not depend on Telegram-only administration.

**Deliverables:**

- expose effective principal and chat-management operations through the local API
- expose invite listing, creation, and revocation through the local API
- keep API behavior aligned with Telegram role rules and audit behavior
- document the stable request and response shapes for a future UI

**Acceptance:**

- role checks are consistent between bot and API
- role changes and invite revocations are auditable
- existing DBs still migrate without manual intervention

### MVP 5 — Query API Maturation

**Status:** `Done`

**Goal:** Turn the local API into a stable query surface for future clients.

**Deliverables:**

- normalize API response envelopes and query parameter conventions
- add endpoints for session-aware continuation:
  - continue current scope
  - same folder
  - same year
  - related images
- add people detail and audited curation endpoints
- add auth/admin endpoints needed by a future UI
- add a plain-text interpretation endpoint on top of the existing rule interpreter
- deliver indexed photo bytes through the configured read-only source

**Acceptance:**

- every current Telegram retrieval flow has an equivalent API path
- archive access remains read-only
- response shapes are stable enough for a later UI client

### MVP 6A — Guided Telegram UX and Bilingual Onboarding

**Status:** `Done`

**Goal:** Make Telegram usable without relying on command memorization and support per-chat English/Spanish guidance.

**Deliverables:**

- per-chat language selection on first `/start`, stored in SQLite
- localized onboarding, help, settings, examples, and button labels for English and Spanish
- stronger guided home flow after `/start` and after login
- clearer browse entry points for years, people, random memory, and search help
- better empty-state and no-result suggestions
- lightweight clarification for low-information plain-text requests
- Spanish request framing support in the rule-based interpreter

**Acceptance:**

- a non-technical user can retrieve images without needing slash commands
- existing command flows still work
- conversation-state behavior stays covered by tests

### MVP 6B — Guided Curation and Saved Search UX

**Status:** `Done`

**Goal:** Finish the remaining non-technical UX work that was intentionally deferred from MVP 6A.

**Deliverables:**

- guided admin curation flows instead of only pipe-based syntax
- guided people management for admins:
  - add person
  - add alias
  - rename person
  - link folder
  - unlink folder
- replace current command-only people and alias management flows with button-driven, step-by-step Telegram UX
- recent searches per chat
- favorite or pinned searches per chat
- richer disambiguation for ambiguous plain-text requests

**Acceptance:**

- common admin curation tasks are possible without memorizing pipe syntax
- people and alias management no longer depend on `|`-based command syntax
- repeated retrieval flows can be resumed from recent or pinned searches
- the Telegram adapter dispatches actual people and history button updates in integration tests
- conversation-state behavior stays covered by tests

### MVP 7 — Query Interpreter Abstraction

**Status:** `Done`

**Goal:** Prepare for richer natural-language handling without making paid APIs mandatory.

**Deliverables:**

- define an interpreter interface in `app/`
- keep the current rule-based interpreter as the default implementation
- add provider slots for:
  - a local small model
  - an external LLM provider later
- add confidence and clarification behavior
- keep retrieval deterministic after interpretation

**Acceptance:**

- interpreter providers are swappable without changing bot or API clients
- low-confidence requests ask for clarification instead of guessing
- default deployment remains local and low-cost

### MVP 8 — Image Enrichment Pipeline

**Status:** `Done`

**Goal:** Add optional image understanding on top of deterministic indexing.

**Deliverables:**

- captions
- OCR text
- object tags
- provenance by model and version
- optional enrichment signals in search

**Acceptance:**

- enrichment is stored separately from source facts and deterministic fields
- deterministic-only mode still works without enrichment

### MVP 9 — Sync and Operations

**Status:** `Done`

**Goal:** Improve long-running operation and maintenance.

**Deliverables:**

- incremental sync or change detection
- scheduled indexing
- operational summaries and health reporting
- optional reprocessing queues for enrichment

**Acceptance:**

- large archives no longer require only full rescans for routine updates
- operational state is visible without reading raw logs

### MVP 10 — Browser UI

**Status:** `Done`

**Goal:** Add a browser/admin interface on top of the same product layer.

**Deliverables:**

- visual search and browsing UI
- admin/configuration UI
- people and invite management UI
- search history and favorites UI

**Acceptance:**

- the UI reuses the existing API rather than reimplementing product logic
- Telegram remains a supported client, not a separate code path

### NAS Bootstrap

**Status:** `Done`

- Create or reuse a private `.env`, install compatible Python when needed, and index the archive from the NAS.
- Enroll the owner through a one-time Telegram challenge and generate a separate browser token.
- Start the API and bot together and document token rotation and the repeat-start command.

### MVP 11A — Family Album Tagging

**Status:** `Done`

- Review albums in the Spanish browser interface, choose people by name or alias, and add or remove album-level links. When a family member opens an album from search or the timeline, return to the same filtered results after editing.
- Explain image matches from those links as album-level evidence, never as per-photo identification.
- Accept or reject suggestions in a batch, correct individual suggestions, and add manual tags. The rules use only the indexed folder name and expose the evidence.
- Persist decisions in SQLite across rescans of the same path. Leave unsaved albums and unresolved suggestions pending.
- Open the album gallery on demand and browse one small page at a time. The gallery lists indexed filenames with the archive offline, and the remaining review flow works fully from the index.
- Give authorized viewers optional browser curation permission without granting administration.

**Acceptance:** Select Ana (or her alias), save and find the album by searching Ana. Reindex and verify that tags, decisions and the person link survive. Cover migration and restricted permissions with synthetic fixtures.

### MVP 11B — Local Family Web Sign-in

**Status:** `Done`

**Goal:** Let a family member curate from a mobile browser on the home network without registering through Telegram.

- The owner issues one-time codes and revokes sessions from the NAS CLI. Only hashes are stored in SQLite.
- Family members redeem a code in the local web app and can return to album review and search with the same browser. The session is scoped to album review, folder search and indexed previews.
- Existing Telegram and browser-token flows use the same indexing, search and curation logic.
- Network requests require HTTPS and configured API credentials. Plain HTTP remains available through loopback for the SSH tunnel and local development. Family writes require the exact scheme and host, and HTTPS sessions use secure cookies.

**Acceptance:** A family member opens the browser, signs in once and can resume album review after a reload. The owner can revoke the session and the curator cannot access administration.

### MVP 11C — Album Context and Corrections

**Status:** `Done`

**Goal:** Find the same memory even when family members remember it by different names.

- Store aliases, short notes and optional title and date corrections separately from the index.
- Search by the original name, an alias or the corrected title. Search results explain alias and correction matches, and year navigation uses the corrected date.
- Edit and clear details in the existing browser review screen or through Telegram's `/album` command.

**Acceptance:** “Abuela's birthday” finds the same album as its original folder name. A full reindex preserves corrections and the source files stay unchanged.

### MVP 12 — Fast Browsing on the NAS

**Status:** `Done`

**Goal:** Make the archive usable from a phone without a burst of full-size downloads.

- Generate optional 480 px JPEG previews on demand and limit concurrent rendering, input size and cache size.
- Invalidate thumbnails when the indexed source fingerprint changes. Keep warmed previews available during a source outage.
- Use previews for web grids and fetch the authorized original only when the user opens a photo.
- Show the latest successful index date and source errors in the browser.

**Acceptance:** A gallery page loads small previews. Changing a source image invalidates its thumbnail. The original remains downloadable to authorized users.

### MVP 13A — Capture Dates and Provenance

**Status:** `Done`

- Extract JPEG `DateTimeOriginal` on demand in small, resumable batches, without pixel decoding.
- Show camera-reported dates, indexed or corrected album dates, and file modification times separately in the browser and local API.
- Keep GPS outside the capture-date extractor.

**Acceptance:** A photo with an inconsistent folder date and EXIF date exposes both values with sources. An unchanged JPEG does not need to be read again.

### MVP 13B — Album Places and Timeline

**Status:** `Done`

- Store an optional place in the existing album context and reuse its edit permissions.
- Browse by date and place from the family web, local API and Telegram. Show where each date came from.
- Use curated labels for place matching and keep GPS outside the album index.

**Acceptance:** Find a curated album by place and year, see the source of its date, and verify that private GPS metadata stays outside the default index.

### MVP 14A — Search Baseline and Bounded OCR

**Status:** `Done`

- Benchmark four metadata, four written-text, four visual and one negative query on nine synthetic images. Report exact matches, recall and latency.
- Compare deterministic search and the existing local OCR adapter. OCR recovers all four written-text cases, including year and linked-person restrictions. The visual cases still have no matches.
- Allow manual enrichment runs restricted to one album with the existing resumable index.

### MVP 14B — Local Visual Search Trial

**Status:** `Done`

- Compare a fixed bilingual tag vocabulary through the existing adapter and a similarity fallback using the same quantized CLIP model, with a pinned revision and verified files.
- Record build time, query latency and storage. Tags found the four original visual cases but missed a new paraphrase. Similarity found the paraphrase and one original case, and returned false positives for the wrong colour and setting.
- Verify year and linked-person restrictions together and retain the existing metadata behavior.

**Acceptance:** A visual query such as “red bicycle by the sea” can retrieve an unlabeled fixture. Results identify why they matched, and the baseline search works with the model disabled.

### MVP 15A — Guided Recall

**Status:** `Done`

- Narrow the preceding album or photo search by year, a linked person, or an exact album.
- Ask which album the user meant if multiple names match within the active filters.
- Reuse the web search form, Telegram's saved-search history and the existing retrieval service.

**Acceptance:** “Playa con Ana” can be narrowed with “antes de 2020”. The refined search can be pinned through the existing history.

### MVP 15B — Named Memory Collections

**Status:** `Done`

- Save selected photos and albums from the browser in private, owner-specific collections.
- Keep only references to indexed paths and their source roots. Retain missing entries across reindexing so the owner can inspect or remove them.
- Keep creation, display, entry removal and deletion behind the existing owner permissions.

**Shared service increment:** The owner collections API can save up to 30 selected indexed photos or albums in one transaction, on creation or in an existing collection. Synthetic HTTP coverage checks selection order, duplicate retries, owner isolation, rollback and operation with the archive disconnected. Web keeps its individual-entry flow. Android is pending; define session-scoped ownership and recovery before exposing private collections in the family client.

**Collection name correction:** The owner API renames an existing collection while keeping its ID and selection. The synthetic HTTP test reopens it after renaming with the archive disconnected, rejects a duplicate normalized name and checks that another owner and an administrator cannot rename it. Next: settle a durable family identity before connecting collection editing to Android. Existing family sessions expire after 90 days and are deleted on sign-out, so they cannot own recoverable collections by themselves.

**Acceptance:** Name a collection, reopen it later, remove one entry and verify that the originals are still in the same place.

### MVP 16A — Private Album Invitations

**Status:** `Done`

- Add revocable, expiring links that grant read-only access to one album from the browser.
- Verify the grant on each album, photo and thumbnail request and test that guests cannot use broader search, collections or curation routes.

**Acceptance:** A guest can open one shared album and its images. Revoking the grant removes access on the next request.

### MVP 16B — Backup and Recovery

**Status:** `Done`

- Add backup and restore for the database and user curation, plus a documented recovery drill.

**Acceptance:** A restore onto a fresh instance preserves collections and corrections.

### MVP 17A — Mobile Album Presentation

**Status:** `Done`

**Case:** A family guest should understand and browse a shared album comfortably on a phone, without gaining broader archive access or downloading every original.

- Reuse the existing album context and private invitation grant to show title, date, place and note in a compact shared-album header.
- Add a responsive cover and thumbnail-first gallery with an explicit action for each original. Do not introduce a new image store, frontend framework or external service.
- Keep every metadata, thumbnail and original request behind the existing per-album grant.

**Dependencies:** Existing album context, local thumbnail cache and MVP 16A grants only.

**Acceptance:** At a 360 px viewport, a guest can understand the album, browse previews and open one original; revocation still blocks the next metadata, preview and original request.

### MVP 17B — Batch Album Review

**Status:** `Done`

**Case:** After an index adds many albums, a curator should resolve repeated name-based suggestions without opening every album or loading photos.

- Add a compact pending-album queue that can select several albums and accept or reject one shared suggested tag across the selection.
- Stream pending indexed album metadata until the queue is full so albums without suggestions cannot hide later actionable albums. Read only saved name decisions for matching albums and leave people and manual tags to the individual editor.
- Reuse the existing suggestion evidence and decision tables. Allow a replacement tag on each corrected row. Leave uncertain albums pending and keep the individual editor available for fuller review.
- Operate only on indexed names and SQLite; do not request thumbnails or originals during the batch action.
- Offer group actions to fill undecided rows and show how many decisions will be submitted. Keep existing row choices and require an explicit save.
- Preserve unsaved selections in other groups after a save and when returning from an individual album review. Restore a selection only if the refreshed queue still offers it with the expected album revision. If the refresh fails, keep the selections available through a read-only retry.

**Dependencies:** Existing deterministic vocabulary, album review permissions and decision persistence only.

**Acceptance:** Accept, correct and reject a shared suggestion across three pending albums in one save with the archive disconnected. Find the corrected album by its replacement tag, then reindex and verify the same search and all three decisions.

### MVP 18A — Scoped Read-only MCP Trial

**Status:** `Done`

**Case:** Fernando should be able to query selected family albums from an MCP-capable assistant without granting it access to the whole archive or making MCP necessary for normal use.

- Verify current MCP client and authentication capabilities against official documentation before choosing a transport.
- Prototype with synthetic metadata only and reuse the application service behind a read-only album-scoped principal. Do not send real photos, family metadata or credentials to an external provider.
- Keep the adapter optional and disabled by default. The browser, Telegram and indexing workflows must remain fully functional without it.

**Dependencies:** Existing application query service and album-level permission semantics. Any new SDK or network transport requires a separate cost, privacy and NAS-resource decision.

**Acceptance:** A synthetic scoped identity can list and search one granted album but cannot inspect another album, mutate curation or retrieve unrestricted originals; disabling the adapter leaves the existing test suite unchanged.

The trial confirmed that the authorization boundary can stay in the application layer without a transport or SDK. The tool core returns no archive paths or original URLs and checks expiry or revocation on every call. Current official documentation says ChatGPT needs public HTTPS or a Secure MCP Tunnel rather than a direct local process, so no endpoint or tunnel was enabled.

### Folder Curation MCP — Local Transport and Review

**Status:** `Done` for the synthetic stdio trial. The NAS and hosted-model evaluation are opt-in follow-ups.

- Browse selected albums or opt into paging the whole live SQLite index, optionally filtered by indexed year or missing place. Expose folder-name evidence, current metadata, known tag evidence, linked people and unambiguous matches to existing people. No photos, photo filenames, album-share tokens, or raw SQL.
- Propose a display title, full folder-derived date, named place, album tags and existing person links. Leave ambiguous dates and people unresolved. Never replace curated titles, dates, places or reviewed tag decisions.
- Stage proposals in private files without writing SQLite. Apply a selected batch from a terminal or opt into exposing the MCP write tool, with the host deciding whether to require approval. Reject stale or superseded proposals, apply atomically and record the write channel. Keep the web API, Android app and original files unchanged.
- Synthetic transport tests use the official MCP client, a private scope file and a disconnected archive. OpenCode 2.3.2 also connected to the synthetic server after explicit registration in the running service. The [operator guide](docs/src/content/docs/reference/mcp.md) covers NAS-side album selection, SSH setup, and applying proposals. The place-only test verifies an approved label is searchable without adding a general tag or building the future map.

- Service verification runs the Python suite with the optional Telegram, thumbnail and MCP dependencies in one virtual environment. The stdio client starts the same interpreter, including its installed MCP SDK. The workflow also runs the three browser JavaScript regression suites.

## Active MVPs

### Phone-test follow-up — pick in this order

These are the next automation picks from the physical Android test against the NAS. Apply the browser changes alongside the APK where specified. Finish these tasks before expanding native owner tools or model-assisted curation.

#### 1. Reliable album covers and gallery thumbnails (Android and browser)

- First check that the deployed API has thumbnails enabled and can generate one for a representative indexed photo. Trace missing previews from the archive and API through both clients; separate deployment issues from client bugs. Android already requests visible album covers, so verify that path before replacing it.
- Show one cover per visible album in **Carpetas**: choose a random eligible indexed photo, keep the choice stable while browsing and on reload, and choose a replacement if it disappears or cannot be previewed. Inside the album, load low-resolution thumbnails for visible photos as the user scrolls. Request full-size originals only on explicit open, save or share.
- Reuse the existing NAS preview endpoint and disk budget. Add bounded, private thumbnail reuse on Android and in the browser. Invalidate previews when the source changes; scope reuse to the server and signed-in session. Clear or isolate previews at sign-out or origin change, and make sure revoked access cannot be bypassed by reopening cached private images. Never put family previews in a shared cache.
- **Acceptance:** On the phone and browser, album cards show covers and opening an album shows low-resolution thumbnails without downloading originals. Revisiting the same gallery avoids unnecessary thumbnail requests. A replaced photo refreshes its preview, and missing previews show a placeholder without blocking navigation.

**First increment:** Inspection found that the quick NAS setup installs only the Telegram extra and leaves `THUMBNAIL_CACHE_MIB=0` unless configured separately. This is a reproducible configuration pitfall, not a confirmed diagnosis of the running NAS. The bilingual configuration guide now explains how to check the authenticated thumbnail flag, enable the existing renderer deliberately and distinguish individual-image failures. Photo listings expose the existing SQLite revision identity without source reads. Android uses that identity for its existing 4 MiB cache and clears it after sign-out or an unauthorized response; old-server listings without identities bypass reuse. The browser adds a 4 MiB/64-entry memory-only thumbnail cache, clears it on sign-in/out or unauthorized responses, and discards late responses from an ended session. No schema or dependency is added. Stable randomized album covers, replacement after an unpreviewable cover, and the actual NAS/phone acceptance checks remain pending.

**Verification:** All 214 service tests (including the newly shipped local MCP transport), three Node UI suites and the bilingual documentation build pass on the updated main base; 737 internal links are checked across 25 pages. The cache regressions cover replacement identity, unchanged and disconnected indexing, memory/entry limits, old servers, logout, late responses and unauthorized fetches. [Android branch CI](https://github.com/42Azul/chromantis/actions/runs/45057774246) passes formatting, APK compilation, lint, 31 JVM tests and eight Android 16/API 36 instrumented tests, with no failures, errors or skips. Its nine synthetic PNG exports include the visually inspected light gallery and dark library. The Android/cache implementation is unchanged by the subsequent merge of the independent MCP work. No NAS configuration or deployment was changed.

**Cover API increment:** The private API now serves a JPEG cover using the existing thumbnail budget. It ranks up to 12 indexed entries by a stable path hash and tries up to three candidates. A missing or unpreviewable candidate can fall back to another, and a source outage stops the attempt. Client integration and phone validation remain pending.

Cover selection excludes photos whose indexed size exceeds the renderer limit before choosing its 12 candidates. A regression with 12 oversized entries before a small photo verifies that the cover is still returned and only the small photo is opened. Entries with unknown size still use the existing bounded reader. The bounded cover fallback also handles an FTP 550 reply to an individual file read. The synthetic FTP test verifies that the next candidate can supply the cover, and that a temporary source failure stops further attempts.

**Cover recovery with the archive offline:** The shared endpoint checks the remaining cover candidates in the local thumbnail cache when an archive read fails. A synthetic family HTTP request returns the cached alternative after disconnecting the archive and verifies that the NAS is contacted only once. Android and web benefit through their existing cover requests. Next: repeat the cover outage and recovery check on the physical phone and NAS.

**Cover lookup cost:** The shared endpoint reads the bounded candidate paths and their cache fingerprints in one SQLite query. The authenticated outage fixture verifies one database session for authentication and one for the full cover lookup, including the cached fallback. This applies to Android and web album lists. Next: measure cold and warm album scrolling on the physical phone and NAS.

**Android integration:** Album cards request the stable cover through the existing preview concurrency limit, with the original thumbnail flow as a compatibility fallback. [Android verification](https://github.com/42Azul/chromantis/actions/runs/45091864982) passed 31 JVM and eight emulator tests. Synthetic light and dark screenshots were reviewed. Physical-phone and NAS validation remain pending.

**Browser integration:** Visible album cards load stable covers in the search and year views. A synthetic HTTPS Chromium smoke test (`tests/browser_album_covers.cjs`) verifies that the year grid requests no covers, opening a year loads exactly one decoded cover, switching themes reuses it, and the flow downloads no originals. The light and dark captures were reviewed at a 390 px viewport. The deployed NAS and physical-device acceptance checks remain open.

#### 2. Save and share one photo or a selection (Android and browser)

- Add visible **Guardar/Descargar** and **Compartir** actions to the photo viewer and gallery selection toolbar. Keep selection for export distinct from tagging. Support a single photo, a multi-photo selection, and an explicit **Descargar álbum** action for saving everything, not just the currently loaded page.
- On Android, save originals to the phone gallery and use the Android share sheet for one or more photos so WhatsApp can receive them when installed. In the browser, download a single original or a ZIP for a selection or album. Use file sharing where the browser supports it and offer download as the fallback; don't assume every desktop or browser can hand files to WhatsApp directly.
- Keep downloads behind existing photo permissions. Bound batch work and temporary storage; confirm large exports and show progress, cancellation and partial failures. Don't upload anything until the user chooses a share target and confirms there.
- **Acceptance:** Save one photo to the Android gallery, share one and then several photos through WhatsApp on a physical phone, and download a selection and a multi-page synthetic album from the browser. Output contains only the intended originals, and a failed transfer can be retried without silently duplicating the successful ones.

**Selection export API:** A private POST route returns a ZIP of explicitly selected indexed originals. It deduplicates paths, caps each export at 20 entries and 16 MiB of input, and allows one export at a time per API process. It returns an error if the archive is unavailable or a file is missing. Synthetic HTTP tests cover authentication, exact ZIP contents and failure handling. The family web gallery now offers **Descargar selección** for checked photos on the current page. It keeps the selection on failure and cancels the browser request when leaving the selection or gallery. The synthetic Chromium smoke test verifies the exact requested paths and the resulting ZIP download at mobile width in both themes. **Descargar álbum** resolves every indexed photo in the album through the same export route and applies the same 20-photo/16 MiB ceiling. Oversized albums return an explicit error and can be downloaded by selections. Chromium downloaded all nine originals of a synthetic album while only the first six were visible, and both themes were reviewed at mobile width. The synthetic family HTTPS test verifies that a 33-photo album hits the limit and that a two-photo selection can be retried after reconnecting the archive, with byte-for-byte original contents. Android save and share are implemented as described below, with physical checks still open.

**Browser single-photo share:** On a browser that supports sharing the loaded file, **Compartir** opens the device share sheet from the photo viewer. The viewer reuses the authenticated original and retains **Descargar original** as a fallback. The synthetic HTTPS Chromium flow verifies the handed-off bytes, no second original request on share, cancellation, failure, and download when file sharing is unsupported. Light and dark captures were reviewed at mobile width. A real share target on a physical phone remains unverified.

**Browser selection sharing:** The gallery prepares the selected originals with the existing authenticated export, using its one-export concurrency limit and 20-entry/16 MiB ceiling. Its second button press opens the device share sheet with individual files. Changing the selection discards prepared files, and ZIP download remains available. The HTTPS Chromium fixture verifies exact filenames and bytes, cancellation and retry without rereading the archive, and a browser that rejects file sharing. Physical-device validation remains open.

**Larger browser album download:** On a 413 from the normal album export, the gallery offers a second, explicit confirmation. The same authenticated route stages one temporary ZIP and streams it after preparation, with limits of 100 indexed photos, 64 MiB of originals in total and 16 MiB per photo. The HTTPS fixture byte-checks all 33 synthetic originals after an archive outage, verifies revocation, and the Chromium flow checks the confirmation, retry and exact ZIP entries. Selection export remains available above the larger limit.

**Original transfer bound:** The production HTTP service applies the Android client's existing 32 MiB per-original limit at the archive reader, including for browser requests. The family HTTP fixture verifies that a local adapter's size refusal returns 413. The NAS no longer loads the entire oversized original before the client can refuse it. Next: check the physical phone's failure and recovery flow with one oversized original and a smaller photo.

**Android oversized-original feedback:** The viewer explains the 32 MiB limit on either a server refusal or the local download guard. Batch exports distinguish a rejected original from a selection that exceeds the combined limit. The synthetic Compose walkthrough opens the rejected original, checks the message in both appearances, then returns to the same exact photo results. Web continues to use its existing download error handling. Next: repeat the check with a physical phone and NAS.

**Android single-photo save:** The original viewer can save the authenticated original bytes to `Pictures/Chromantis` on Android 10 and newer. It uses the client's existing 32 MiB read cap and MediaStore's pending flag, with no broad storage permission. Verification includes an instrumented byte-for-byte MediaStore check and light/dark viewer captures. Physical-device validation, Android 8–9 saving, multiple photos and the share sheet remain open.

**Android single-photo share:** **Compartir** opens Android's share sheet with one authenticated original, using the existing 32 MiB client cap. A private cache retains at most one prepared photo, and the receiving app gets a temporary read grant. The emulator checks intent permissions, original bytes and replacement of the prior cached export. The physical WhatsApp check remains open.

**Android selection share:** The gallery selection toolbar prepares up to ten originals with one 32 MiB aggregate budget and opens the Android share sheet only after successful preparation. The selection stays available on failure or cancellation. Requests are sequential and use the existing authenticated image route. The previous private export is replaced. The physical-device WhatsApp check remains open.

**Android selection save:** Android 10 and newer can save the selection to the phone gallery using the same ten-photo and 32 MiB transfer limits. Originals are committed individually. The current selection displays the completed count and retries only unfinished photos. Cancellation stops before the next write, and a write already in progress finishes. Physical-device validation remains open.

#### 3. Recover the second 2003 folder and recognize dates in album names

- Reproduce the reported missing `2003(2)` while `2003(1)` appears. The source adapters and path parser already accept both exact names; trace the exact folder spelling, directory depth, scan skips, indexed paths and year-list pagination before changing the parser. Both branches should appear under year **2003**, with distinct paths even if they contain albums with the same name.
- Gather a few sanitized examples of missed date-bearing names and extend deterministic parsing for the confirmed formats. Before the compact-date increment, indexing recognized a leading `YYYY-MM-DD` followed by `_`, `-`, or the end of the name. Reject invalid dates and leave ambiguous dates unguessed. Keep folder-derived dates separate from manual corrections, JPEG capture dates and file modification times.
- **Acceptance:** Synthetic local and FTP fixtures show both branches under 2003 in the API, browser and Android. Representative album names show the correct folder-derived dates. Document and test how to refresh existing affected rows without discarding manual corrections or other curation: today's incremental scan skips unchanged files, so use a full reindex unless a targeted metadata refresh is added.

**Split-year regression:** A synthetic FTP listing now exercises both MLSD and the NLST fallback through a scan, SQLite and the API. Year 2003 contains 31 albums, and opening the second page returns `2003(2)/album_00` even though page one has an identically titled album from `2003(1)`. The first page carries the extra result used by both clients to offer pagination. The synthetic HTTPS Chromium flow opens both exact paths, returns to page two after viewing the second album, and navigates back to page one with the archive disconnected. The real NAS discrepancy remains unconfirmed. Follow the [maintenance guide](docs/src/content/docs/operate/maintenance.md) to distinguish a listing or scan issue from an index or client issue before changing the parser.

**Compact dates:** The existing FTP fixture uses `20210101 - Reyes`. Indexing now accepts leading `YYYYMMDD - Title` or a bare `YYYYMMDD` when the date is valid and agrees with the indexed year, including split-year branches. A full-scan regression refreshes the derived date in an existing SQLite index and preserves the manual date and title. The rule has been verified with synthetic names. Other formats still need representative examples.

#### 4. Run the physical-phone release checklist

Use the [Android guide recording sheet](docs/src/content/docs/use/android.md#physical-phone-release-checks) for one APK and device. The [Spanish guide](docs/src/content/docs/es/use/android.md#comprobaciones-en-un-teléfono-físico) carries the same checks. The synthetic HTTPS fixture supports `--split-year` and verifies that both same-title albums open as separate galleries across the page boundary. The HTTPS test also checks that a cached thumbnail remains available, and that uncached thumbnails and covers load again after the synthetic archive is restored using the same session. Physical results are pending.

- A first NAS phone test produced the reports above; it did not complete the release checklist. After the fixes, record the APK build, Android version and device model, and verify one-time sign-in, session recovery after a cold start and process death, gallery position, revocation on the next protected request, and recovery after Wi-Fi or NAS loss. Check local-network permission denial and recovery where the OS requires that permission.
- Rerun the cover, export and year-browsing acceptance checks on the same build. Use synthetic albums for repeatable checks and keep household addresses, folder names, invite codes and photos out of shared evidence.
- **Acceptance:** The checklist records pass, fail or not applicable for each scenario. Failures have a reproduction and owner; do not mark MVP 19A done while any required check is failing or unverified.

### MVP 19A — Android Family App (APK)

**Status:** `In Progress` — emulator flow and test APK delivered; physical-phone release checks pending

**Case:** A family member can open Chromantis from an Android home-screen icon, sign in with a one-time family code and find or review an album over the home Wi-Fi without a Telegram account.

**Scope:** Make **Carpetas** the home screen. Use the familiar Cx File Explorer pattern: browse by year, open a folder, see its path and return to the same place. Show photos in a paged grid with thumbnails loaded when the user opens the grid and reaches the relevant rows. Load an original only when opened. Keep the existing album review as a separate action with explicit photo previews. Reuse the local HTTP API, SQLite index, and revocable family permission. Build a small native Android client in Kotlin and Jetpack Compose, with a Spanish UI and English code and technical documentation, and produce a signed APK for private testing. The archive stays read-only and the web and Telegram remain independent clients.

**Dependencies:** Android SDK and build tools on the development computer, the family-session, album-review, year and paged album-image APIs, and a reachable HTTPS endpoint on the private test network with certificate validation. Check local-network permissions for the chosen target SDK and private installation rules for the test device. The NAS runs the existing service.

**Acceptance:** Build and install the APK on an emulator or test phone with synthetic albums. Sign in once, reopen the app and navigate year → folder → photo, then go back to the same folder position. Link the fixture person Ana to an album, save it, and find the album by searching for Ana. Verify revocation on the next protected request. With the photo source disconnected, folder navigation, filename listing and album tagging still work. Preview errors, an unreachable NAS and a denied local-network permission where applicable show how to recover.

**Progress:** The Kotlin and Compose client includes HTTPS family sign-in, session persistence, year and album navigation, album search, and a paged photo grid. It saves the explorer path when Android recreates the activity. It can open the pending album review queue or correct a specific album. It uses index metadata for listings and review and requests previews on demand. The temporary HTTPS fixture covers synthetic browsing and curation. A loopback test verifies the one-time code, secure session cookie, gallery pagination, search after tagging with the archive disconnected, and revocation on the next request. Gradle creates the release variant only with complete private signing configuration from an ignored local file or environment variables. Verified that a general build without keys produces only a debug APK and that the release APK passes independent signature verification. An initial physical-phone test against the NAS informed the follow-up above; the complete release checklist is still pending.

**References:** [Cx File Explorer](https://play.google.com/store/apps/details?id=com.cxinventor.file.explorer), [Android lazy grids](https://developer.android.com/develop/ui/compose/lists), [APK distribution](https://developer.android.com/studio/publish), [network security](https://developer.android.com/privacy-and-security/security-config), and [local network permissions](https://developer.android.com/privacy-and-security/local-network-permission).

**Interaction design:** Use three equally visible entry points: **Carpetas**, **Clasificar**, and **Buscar**. Keep layouts quiet with neutral surfaces, one accent and clear text labels. **Ajustes** remembers the system, light or dark appearance. Each entry point keeps its own saved screen state. Take the predictable navigation and selection patterns from file managers. Test other controls only when they shorten a family task. The browser sidebar also offers system, light and dark appearance before and after sign-in, stored locally in that browser.

**Family visual design:** The Android library now uses a year grid with indexed counts, rounded navigation controls at the bottom, and readable album cards. Entering an album list loads one cover for each visible card through the existing bounded thumbnail client; the home year grid stays metadata-only. Album titles and date captions are formatted for display without altering indexed paths. Manual review groups selectable people with initials and aliases and keeps Save and conflict feedback outside the scrolling form. The warm light and dark palettes share the same hierarchy. [DESIGN.md](DESIGN.md) records the reviewed Android, Ente, Immich and design-tool references and the intended direction. A separate connected synthetic fixture exercises visible covers while the existing client regression retains its disconnected archive. Verified in [branch CI](https://github.com/42Azul/chromantis/actions/runs/44486813440): 30 JVM tests and six Android 16/API 36 instrumented tests pass without failures, errors or skipped tests, together with formatting, APK compilation, lint and five validated PNG exports. All five light/dark and curation screenshots were visually reviewed. The Compose test requires Save to be visible without scrolling and waits for actual cover and gallery bitmaps. Next visual work should bring the same hierarchy to the quick-review deck and chat search, while launcher lifecycle and physical-phone checks remain explicit parallel validation work.

**Quick classification design:** The Android **Clasificar** workspace now presents one folder as a focused, rounded card with a readable title and date, a quiet suggestion panel, and the exact folder-name evidence. Swipe remains optional: accept, leave pending and open the full people/photo/tag editor are explicit controls. The card uses index metadata only and opens no preview. The shared swipe surface now has restrained motion and the same shape and elevation in album and per-photo review. A 320×640 regression requires all three actions to remain visible, after the first version exposed an overflow in that viewport. Verified in [branch CI](https://github.com/42Azul/chromantis/actions/runs/44510741303): formatting, APK compilation and lint pass; all 30 JVM and six Android 16/API 36 instrumented tests pass with no failures, errors or skipped tests; six synthetic PNG exports validate the updated walkthrough. The classification capture was visually reviewed before publication. The next visual target is the conversational search surface, followed by the documented launcher lifecycle and physical-phone checks.

**Session protection:** Saved family sessions use AES-GCM with a non-exportable Android Keystore key and authenticate the NAS origin as additional data. Startup migrates legacy plaintext sessions; damaged envelopes or unavailable keys require a new family code, with no plaintext fallback. A failed save keeps only the active in-memory session and shows a warning. Sign-out and server revocation clear the envelope and album shortcut. Backup and device-transfer exclusions remain in place. JVM tests exercise real AES-GCM with synthetic keys, migration, tampering, origin binding, failed persistence and key loss. Verified: all 28 Android unit tests and 200 service tests pass, the debug APK and its signature verify, and lint reports no errors (three existing warnings). Hardware-backed behavior depends on the device; Keystore creation, migration and recovery still need the documented physical-device drill before extending native owner access. See [Android Keystore](https://developer.android.com/privacy-and-security/keystore).

**Platform session verification:** Four Android instrumentation tests use the actual Android Keystore provider with random test-only aliases and preferences. They cover encrypted persistence and non-exportability, legacy migration, origin mismatch, and key-deletion recovery without touching production keys, the NAS or release signing. A public-repository-only Linux workflow checks formatting, JVM tests, debug APKs and lint before running the instrumented suite on an API 36 emulator. Verified on [branch CI](https://github.com/42Azul/chromantis/actions/runs/44464949064): all 28 JVM tests and four instrumented tests pass on Android 16/API 36, with no failures, errors or skipped tests. Formatting, debug app and test APK compilation, and lint also pass. Both documentation languages build with 690 checked links across 25 pages. A physical-device check and the full family interaction flow remain required before native owner access.

**Native HTTPS integration:** A test-APK-only fixture runs the Kotlin client against the real Python service with the synthetic photo source disconnected. It exercises one-time sign-in, Keystore session restoration, metadata paging, the Ana album link and alias search, and rejection after sign-out. The fixture binds to loopback; only the instrumentation process trusts its generated certificate, retaining hostname verification. Test assets and preferences are isolated from production data. Verified on [branch CI](https://github.com/42Azul/chromantis/actions/runs/44469806637): 28 JVM tests and five Android 16/API 36 instrumented tests pass with no failures, errors or skipped tests; formatting, debug APKs and lint pass too. The existing Python HTTPS fixture regression and the helper startup/termination check pass. English and Spanish documentation builds with 696 checked links across 25 pages. The Compose control flow is covered by the walkthrough below; launcher lifecycle and physical-phone checks remain pending.

**Compose walkthrough:** An instrumented test hosts the production sign-in and explorer composables without opening saved family preferences. It presses sign-in, year and album navigation, selects Ana, saves, switches appearance and finds the album by alias. A separate synthetic one-time code and the untouched 2023 album keep it independent of the HTTP client test. Optional screenshot capture uses synthetic pixels only, on a disposable API 29+ emulator; CI validates PNG headers and exports library, cover, gallery and curation screens after app cleanup. English and Spanish guides explain the folder list, album links and appearance with these captures. Verified in [CI, attempt 2](https://github.com/42Azul/chromantis/actions/runs/44477803272/attempts/2): all 28 JVM and six Android 16/API 36 instrumented tests pass without failures or skipped tests, together with formatting, debug APK compilation, lint and PNG export. The three captured screens were visually inspected before inclusion in the guides.

**Launcher lifecycle:** A separate instrumented test opens the exported `ExplorerActivity` rather than hosting its composables. It signs in with a dedicated one-time code, confirms that production preferences contain only the encrypted session, visits a gallery, recreates the activity, closes it and starts a fresh activity. **Continuar en…** restores the gallery and sign-out removes both the encrypted session and shortcut. The two visual tests use separate fixture invitations, the archive is disconnected, and the fixture cleans up its generated asset. Verified in [branch CI](https://github.com/42Azul/chromantis/actions/runs/44532324264): formatting, APK compilation and lint pass; all 30 JVM and seven Android 16/API 36 instrumented tests pass with no failures, errors or skipped tests. This covers activity recreation and a fresh launch, not process death, manufacturer-specific local-network behavior or hardware-backed Keystore on a physical phone; those checks remain the next release gate.

**Test APK handoff:** Successful Android push runs now verify the debug APK signature and checksum after the full test suite, then retain only the APK and `SHA256SUMS.txt` for seven days. The bilingual Android guide explains how to download, verify and install it, and distinguishes this disposable debug build from a privately signed release. No NAS address, invitation, family metadata, photos or release key is included. Verified in [branch CI](https://github.com/42Azul/chromantis/actions/runs/44534989034): formatting, APK compilation and lint pass; all 30 JVM and seven Android 16/API 36 instrumented tests pass with no failures, errors or skipped tests. The published artifact was downloaded again and its checksum passed. Installing it on a current physical phone and completing the family flow remain the next release gate.

**Gradle dependency cache:** Android CI reuses Gradle dependencies across runs with the same build configuration, reducing repeated registry downloads after the Maven Central 429 seen during the oversized-original verification. The Gradle distribution checksum and emulator gate still apply. The previous main run also recorded a Compose snapshot observer race during album-tag search. Next: check cache reuse on a second run and investigate the emulator race if it recurs.

**Emulator diagnostics on timeouts:** An Android Compose dispatcher trial stalled in instrumentation until the job was cancelled. CI now bounds the connected test command and retains the existing diagnostic and emulator cleanup steps after a timeout. A synthetic shell check verifies success, ordinary failure and a stalled command. Next: reproduce the Compose threading issue in a smaller test and validate a fix before signing.

**Compose walkthrough threading:** The HTTPS walkthrough and launcher lifecycle test use Android's lifecycle-aware window recomposer. This keeps layout and lifecycle callbacks on the main thread after network responses while retaining the existing walkthrough and screenshot checks. Next: verify repeatability on main and check the signed APK handoff.

**Test signing configuration:** The anniversary build passed the emulator on main, but its APK was not published because the persistent signing settings were absent. CI now reports absent signing separately from build and emulator verification. Partial settings or a failed certificate/checksum verification still fail signing. Next: configure the existing dedicated test signing key and verify an uploaded APK before the physical-phone checklist.

**Family sign-in design:** Android now introduces the private archive as a short two-step flow: the household HTTPS address followed by the owner's one-time family code. The compact screen explains that photos remain at home and that the returning session is protected on the device; the existing implementation keeps the saved secret encrypted with Android Keystore and revocable by the owner. The code field submits from the keyboard, the form remains scrollable on small phones, and no OAuth provider, external account or new dependency is required. The synthetic walkthrough captures the screen independently in light and dark appearance, signs in, and still signs out at the end. Verified in [branch CI](https://github.com/42Azul/chromantis/actions/runs/44634117119): formatting, APK compilation and lint pass; all 30 JVM and eight Android 16/API 36 instrumented tests pass with no failures, errors or skipped tests; nine synthetic PNG exports cover the complete walkthrough. The sign-in captures were visually inspected before publication. Physical-phone installation, private-LAN behavior and hardware-backed Keystore remain the release gate.

**Quick album review:** **Clasificar** shows a pending album and one folder-name suggestion with its evidence. Right accepts the displayed suggestion, left skips for this pass, and buttons offer both actions. The detailed editor remains available for people, optional photo previews, and corrections. Verify short and cancelled drags, a folder with several suggestions, and a skipped folder that reappears when the curator restarts the queue.

**Explorer shortcuts:** The folder trail links to the year list, the current year and, from an original photo, its gallery. **Continuar en…** on the home tab reopens the last gallery browsed through folders at its last loaded page. The shortcut is stored locally and cleared when the family session ends. Verify on a phone that the shortcut survives a cold start and that the year and album steps return to their existing positions. The family browser also lists indexed years with album and photo counts, opens paged albums for a year, and returns from an album editor to that page without archive reads.

### MVP 19B — Manual Photo Tagging

**Status:** `In Progress` — service and both clients delivered; combined native interaction and phone comparison pending

**Case:** A family member who knows which photos show Ana can record that for those photos and find them later.

**Scope:** Add **Etiquetar fotos** to the gallery. Let the curator select one or more photos and apply manual tags or link existing people, correct changes, or skip. Test a brief optional prompt inside the review mode and keep prompts out of ordinary browsing. Reuse the people directory and existing curation permission. Store explicit photo-level evidence in SQLite separately from indexed tags and album-level links.

**Dependencies:** MVP 19A gallery, existing person IDs and aliases, and a migration with stable indexed photo identity. Preserve decisions for unchanged indexed paths across reindexing and define what happens when a photo is replaced.

**Acceptance:** Link Ana to the album and tag only two of three synthetic photos with Ana. The photo-level filter returns exactly those two while album search still finds the album. Correct one link, reindex and verify the remaining decision and its origin. A non-curator cannot edit. No metadata is written to image files.

**Progress:** The application service and local HTTP API support curator-only photo edits, SQLite provenance, and paged search by confirmed person. Full and incremental scans preserve decisions for unchanged indexed photos. The Android gallery supports explicit selection and long press, with one atomic batch of additions or removals per page. **Buscar → Fotos por persona** uses the confirmed-photo endpoint. The family browser also lists confirmed photos by name or alias, with paged results and originals opened on demand. Curators can add or remove people on an individual photo from those results or any page of the album gallery, using the existing photo identity and permissions. The family gallery can also add or remove the same people and manual tags on several selected photos from one page, in one atomic save. The individual photo editor supports manual tags too. Family photo-search results reuse the gallery selection controls and batch editor for a bounded page, including photos from different albums. Select-this-page and cancel are explicit; mixed-album batches show full paths. Saving preserves the search filters and paging, falling back when a page becomes empty. All 201 service tests and three Node UI suites pass. Synthetic UI and HTTP regressions cover exact selection, stale page events, cross-album atomic edits, and a disconnected archive without photo reads. Visual review remains pending here: terminal Chromium cannot create its process-singleton socket, and the browser surface cannot access the loopback fixture. The family browser has a paged exact manual-tag search backed by the existing SQLite table. Correcting a tag refreshes the same search. A confirmed-person search can be narrowed by an exact manual tag on that same photo, preserving both constraints across pages and album navigation. Android offers the same optional tag in Photos by person and restarts result paging when either submitted filter changes. The debug APK builds, formatting passes, and all 17 Android unit tests pass; the combined-filter phone drill is documented in both languages. A photo result can open its album editor and return to the same search page, with or without saving album changes. Browsing and photo edits leave the album draft in place. A changed identity requires a reload before making another edit. The synthetic HTTPS family session verifies batch edits, combined alias and manual-tag search, and correction with the archive disconnected. The Android phone interaction test is still pending.

**Photo review trial:** Android and the family browser offer the trial on the current gallery page. With thumbnails enabled, **Revisar foto a foto** lets a curator choose one existing person and review the current gallery page. The right gesture marks the visible photo and the left gesture skips it for this pass. Buttons offer both actions, and **Deshacer** revisits the last decision. **Guardar** sends a single batch for the newly marked photos. This trial uses people only and requires a visible preview before marking a photo. The bilingual browser guide illustrates the current gallery, batch editor and review with screenshots from synthetic fixtures. Keep manual tags in the batch editor. Compare the two flows on the same small synthetic album on a phone, measuring time and incorrect selections.

**Interaction test:** Provide an explicit **Seleccionar** action and a long-press shortcut. Keep the number selected and the **Etiquetar** action visible while browsing a page. Preview proposed people or tags before saving only to the selected photos. After validating the gallery flow, test opening a search result directly in this mode with its album context. Verify that Back cancels selection without writing and that the normal tap still opens a photo.

### MVP 19C — Index and People Tools

**Status:** `In Progress` — browser scan trigger and native read-only index status delivered; native people tools and owner access remain

**Case:** The owner has added folders to the NAS and wants to update the catalogue and check the result from the app.

**Scope:** Add **Herramientas → Índice** for last run, status and **Buscar carpetas nuevas**, a background incremental scan. Reserve the trigger for an owner credential, share a single scan lock with scheduled scans, and reuse the existing scanner and run history. Give the owner a place to inspect database readiness and reach existing backup and verification tools. Keep initial NAS setup and destructive recovery in the existing CLI. Group the directory, aliases and corrections under **Personas**, with the current role checks.

**Dependencies:** Existing incremental scanner, run summaries, backup commands and owner authorization. The app must never pass arbitrary commands or filesystem locations to the server.

**Acceptance:** Add a synthetic folder, start an incremental scan from the owner UI and confirm only one run starts under concurrent requests. See its status and find the folder without opening any image. A family curator can tag albums, while the same credential is denied an index trigger. A failed scan preserves the last complete index and reports the failure.

**Progress:** The existing browser admin panel can request a background incremental scan and refresh its run history. The API checks the owner role and accepts no scan options. Scheduled and manual runs share the same lock beside SQLite. Synthetic HTTP tests cover role denial, contention with a separate process, successful discovery and failure with the previous index intact. Android Settings now opens a read-only index status screen using the existing family-authorized archive-status endpoint. It shows the current scan state and last successful date, refreshes only on demand, and reuses session-expiry and connection recovery. No archive access or background polling is needed. A synthetic HTTP test covers a disconnected archive, a failed scan retaining the previous success date, and session revocation; Android parsing tests cover empty history and unknown states. The debug APK builds, all 20 Android unit tests pass, and lint reports no errors (three existing warnings). Native scan triggers with a separate owner credential and the physical phone interaction test remain pending.

**Android people lookup:** From an empty **Photos by person** search, the family can open the existing people directory on demand, see names and aliases, and tap a person to start photo-level search. The synthetic Compose flow selects Ana from the directory and finds her confirmed photo. The lookup uses the existing family permission and leaves edits in Organize. Next: evaluate dedicated native people tools for alias corrections after the phone checks.

**Shared directory paging:** The authenticated people-summary endpoint supports partial name and alias lookup before paging, using independent alias and album counts to avoid multiplying linked rows. The synthetic family HTTP test verifies normalized alias matches across pages, accurate counts, and the original unpaged response. Android and web still use their existing directory views. Next: use the paged summaries to build a native People directory with a selected-person detail.

**Android paged people directory:** **Settings → People** uses the shared paged endpoint and opens confirmed-photo results for the selected name. The synthetic walkthrough searches by an accented alias, opens the matching person, and checks the directory filter on return. The web keeps its existing people view. The directory can clear the current filter and return to the first page. The synthetic Android walkthrough covers 31 matching people, paging in both directions and clearing from page two. Next: repeat on a physical phone.

**Shared alias detail:** The album-review API can read one person's name and aliases with the existing album-curation permission. It does not return album links or allow editing. The synthetic family HTTP test verifies the exact response, anonymous denial, invalid and missing IDs, and continued denial of the unrestricted person detail and administrative edit. Android opens this read-only alias detail from Settings → People and then opens confirmed photos. The Compose walkthrough verifies both appearances and return to the filtered directory. The family test host uses the Compose rule's own recomposer and clock so asynchronous loads and lifecycle-bound navigation share the test scheduler. A competing window recomposer had caused intermittent thread and layout failures. The full synthetic walkthrough remains the APK publication gate. The web keeps its existing people view. Next: repeat on a physical phone and evaluate native alias editing with a separate authorized credential.

**Android linked albums from People:** A person may have album-level links while none of their individual photos has been confirmed. The person detail offers Linked albums alongside Photos by person. It uses the existing canonical person-ID album search, keeps gallery navigation in browsing mode and returns to the same person and directory filter. The synthetic Compose walkthrough opens Ana's linked album, visits its photos and returns before opening her confirmed photos. Both detail appearances are captured. The web retains its existing people view. Next: verify on a physical phone and evaluate authorized alias editing.

**Shared alias removal:** An administrator can remove an incorrect alias through the existing people API. Name normalization matches case and accents, repeated removal succeeds, and the person and album links survive. The mutation and actor audit commit in one SQLite transaction. Synthetic HTTP checks cover anonymous, viewer and family-session denial, lookup before and after removal, repeated requests, invalid aliases and an unrelated person's alias. Android and web keep their existing alias display. Next: design the separate administrative credential flow on Android before offering alias edits there.

**Shared alias correction:** Administrators can replace an existing alias in one operation. A duplicate name, missing old alias or audit failure preserves the original state. Synthetic HTTP checks cover family/viewer denial, accent-normalized matching, collision rollback, audit rollback, updated discovery, and intact album links. Android and web display the corrected directory through their existing reads. Native editing still needs the separate administrative credential flow. Next: implement temporary administrative sign-in on Android, verify role denial and clear the credential on exit before connecting the alias editor.

**Android temporary alias administration:** The person detail can verify an existing administrative chat token and add an alias through the existing admin API. The credential and editor state live only in the dialog's memory, separate from the persisted family session; reopening requires verification. The synthetic Compose walkthrough verifies access, saves an alias, observes the refreshed directory and reopens an empty credential form, with both editor appearances captured. Verification uses the stable Compose 2026.04.01 timing release, AndroidUiDispatcher.Main, isolated instrumentation processes and Android window screenshots. The full 33-JVM/13-emulator suite passed before publication. Android delivers this first editor; web retains its existing administrator tools. Next: connect alias correction/removal with explicit confirmation and check role rejection, cancellation and process recreation.

**Android alias correction:** A saved alias offers Correct, which reuses the temporary administrative credential dialog, preloads the current alias and asks for confirmation of the old and new values before the shared atomic replacement. The synthetic Compose v2 flow adds an alias, corrects it, confirms the refreshed list and reopens a credential-free dialog, with confirmation captures in both appearances. Android delivers correction; web keeps its existing tools. Next: add explicit alias removal and test denied roles, stale edits and cancellation in the native editor.

**Android alias removal:** After administrative verification, the alias editor offers Remove alias with a dedicated confirmation naming the alias. Cancel keeps the alias; confirming refreshes the person detail through the existing DELETE endpoint. The synthetic Compose v2 walkthrough rejects a viewer credential, recovers with an administrator, cancels one removal and confirms another, then checks the remaining alias and a fresh credential prompt. Both confirmation appearances are captured. Android delivers removal; web retains its existing tools. Next: verify stale correction feedback and credential clearing on activity recreation, and repeat alias management on a physical phone.

**Android stale alias recovery:** A correction whose original alias has disappeared returns a shared 409 conflict. Android explains the concurrent change, blocks repeated confirmation and offers Reload aliases, which closes the administrative editor and reads the current person list. The synthetic HTTP test preserves the winning alias and links; the Compose v2 walkthrough changes the alias through a second synthetic admin client, checks both conflict appearances, reloads the winner and continues normal alias management. Android delivers this recovery; web receives the explicit API conflict. Next: verify credential clearing on activity recreation and alias management on a physical phone.

**Android administrative lifecycle regression:** The real launcher walkthrough now verifies an administrator, recreates the activity while the alias editor is open, reopens it and asserts an empty credential field before continuing family browsing. Verified in Android CI run 46959353019: 33 JVM and 13 emulator tests pass, including the full launcher flow after returning through People. No production behavior is changed. Web delivery is unchanged. Next: repeat alias management on a physical phone and evaluate the separate native owner-only index trigger.

**Android owner scan delivery:** The native client can verify an owner-only temporary credential and submit the existing option-free scan request, returning its run ID. It creates a separate bearer client and does not persist the credential. Owner/admin/family denial and simulated acceptance passed Android CI. Index status now opens a temporary owner credential dialog with a separate confirmation and read-only refresh after acceptance. Verified in Android CI run 47223255981: 33 JVM and 13 emulator tests pass. The Compose flow confirms a real incremental scan, discovers a newly added synthetic album among more than 40 albums and refreshes the status. Confirmation captures were inspected in light and dark. Android now delivers the owner scan action; web scan delivery is unchanged. Next: verify on a physical phone, improve feedback for an already-running scan and verify cancellation leaves the index untouched.

**Android scan contention recovery:** A 409 scan conflict explains that another scan is running and changes confirmation into a read-only status refresh. Closing the dialog drops the temporary owner client. Verified in Android CI run 47349421837: 33 JVM and 13 emulator tests pass. The synthetic flow acquires the real scanner lock, receives the conflict, opens read-only status, requires a fresh credential and completes a later scan. Both conflict appearances were inspected. Android delivers this recovery; web remains unchanged. Next: verify on a physical phone and add explicit cancellation/no-write coverage.

**Android scan cancellation regression:** The synthetic Compose flow cancels after owner verification, compares index status before and after, reopens a fresh credential prompt and continues through the first-request lock conflict and successful scan. Verified in Android CI run 47413562724: 33 JVM and 13 emulator tests pass. Cancellation preserves index status and does not consume the fixture's first scan request; reopening requires verification again. Physical-phone checks remain open. No production behavior changes; web delivery is unchanged. Next: take the one-time setup and private reconnection increment, keeping public tunnel activation gated on separate approval.

### MVP 19D — Chat Search and Local Model Comparison

**Status:** `In Progress` — rules-first chat delivered; bounded model comparison deferred until the family flow is validated

**Case:** A family member can ask «fotos de la playa con Ana antes de 2020» from the **Buscar** tab, inspect the filters and open the result in its folder.

**Scope:** Start with the existing Spanish rule interpreter, query refinement, and deterministic search. Keep the chat read-only and ask for clarification when a year or person is ambiguous. Compare the rules with one small locally run quantized text model through the existing command adapter. Try it on a development computer first, send only the query to the local process, validate structured output, and retain the rules as default and fallback. Keep OCR and image/text search as separate optional experiments from MVP 14.

**Dependencies:** Existing interpreter, refinement and search services. For the comparison only, a pinned GGUF model, model license and a local runtime such as [llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md). Set latency and memory budgets before considering the NAS.

**Acceptance:** On the same synthetic Spanish prompts, compare correct filters and clarification for both modes. Report latency, peak memory and model size. Cover aliases, compound dates, ambiguity, invalid model output and timeout. Enable the model only if it improves retrieval within the stated budget.

**Progress:** Android **Buscar** starts a regular album search and accepts follow-up messages through the existing private refinement API. It shows the active phrases and lets the user choose an album if the name is ambiguous. This first flow needs no model. The rules recognise Spanish album requests and explicit ranges such as “de 2018 a 2020” and “entre 2018 y 2020”. Unconnected years still prompt for clarification. The family browser shows refinements as removable person, year and album filters and refreshes the results with the remaining constraints. Android uses the same album search response to show removable filters and reruns the remaining query from the first page. Android still supports servers that omit filter metadata. Compare removal with starting over on a phone. The album search API accepts a Spanish request such as “fotos de la playa con Ana antes de 2020”. It resolves a name or alias to a curated album link, applies an exclusive year boundary, and preserves both constraints in follow-ups. A synthetic family API test covers the flow with the archive disconnected. Album requests and follow-ups now accept lists of existing people or aliases joined by commas, Spanish y/e or English and. They compose the existing person filters with AND, preserve exact aliases containing separators, deduplicate IDs, and reject a list containing unknown names without changing the previous search. API, search, and Telegram regressions cover these rules with a disconnected archive. All 203 service tests and three Node UI suites pass.

**Conversational search design:** Android **Buscar** now opens as a calm prompt surface with grounded examples instead of an empty utility form. A submitted request remains visible as a message, the same composer accepts one refinement at a time, and removable deterministic filters stay beside the visual album results. **Fotos por persona** remains a separate exact photo-level action, so the interface does not blur confirmed links with album search or imply that a model ran. The result area reuses the existing album cards, thumbnail client and navigation. Verified in [branch CI](https://github.com/42Azul/chromantis/actions/runs/44521306283): formatting, APK compilation and lint pass; all 30 JVM and six Android 16/API 36 instrumented tests pass with no failures, errors or skipped tests; seven synthetic PNG exports validate the walkthrough. The 320×640 dark search capture was visually reviewed before publication. The next product validation is the documented launcher lifecycle and full flow on a physical phone; only after comparing this rules-first UX should a bounded local model trial be considered.

## Ready Next

### MVP 20A — Family Web Design and Accessibility

**Status:** `Ready Next`

**Case:** Fernando's father can identify the next pending album, choose Ana, save and find the album again from a phone or home computer, with a clear and welcoming interface.

**Scope:** Bring the existing family browser review and search to the visual hierarchy recorded in [DESIGN.md](DESIGN.md): readable album title/date, quiet grouping, coherent labelled icons, clear selected people and one visible primary action. Reuse current routes, drafts, permissions and thumbnails. Keep preview loading explicit in album review. Improve one complete task before adding more screens. Preserve light, dark and system appearance and make the family navigation usable without knowing technical terms.

**Dependencies:** Existing browser, album/person APIs and synthetic UI fixture only. Use the reviewed design references; no new frontend framework, paid design service, remote fonts or runtime CDN.

**Browser album viewer:** Keep **Buscar álbumes** focused on finding and opening albums. Open search results in a browsing view and enter the existing editor through an explicit **Etiquetar álbum** action for curators. Preserve the search query, filters and page on return. Reuse gallery, thumbnail and export controls. The synthetic HTTPS Chromium flow verifies that opening a result does not load the editor or photos, returning after an intentional edit restores the year results, and searching for Ana finds the edited album. The viewing gallery retains selection and album downloads.

**Keyboard and large text:** Opening the editor from a search result moves focus to the person search once the editor loads, provided focus is still on the return button. The synthetic Chromium run uses Tab and Enter to enter the editor, select Ana by alias and save. It checks focus on the restored results, finds the edited album by name, and checks for horizontal overflow at 200% text size at mobile and desktop widths.

**Offline save recovery:** With the synthetic archive disconnected and thumbnails disabled, Chromium verifies that a failed save leaves Ana selected, puts the error beside the save button and allows retrying the same changes. Retrying persists the link and search finds the album by Ana. The test rejects all media requests and external traffic. Both themes were reviewed at 360 px.

**Queue actions:** Save and Skip stay together at the bottom of the viewport while scrolling through an album on a phone-sized screen. The next album title receives focus after a save or skip when focus would otherwise return to the page body. The disconnected-archive Chromium fixture verifies the save action at 200% text size, retry after a failed save, focus after save and skip, and finding the saved album by Ana. Skipping and ordinary review make no media requests.

**Album identity in review:** The editor displays the exact indexed folder below the date or year so duplicate titles can be distinguished before editing. The disconnected-archive Chromium fixture opens both same-title albums across the split-year page boundary, checks both folder paths and verifies that the Ana link appears only on the saved album.

**Queue load recovery:** A failed read after a successful save confirms that the album was saved and offers **Reintentar la carga**. The retry keeps the same queue position and issues no additional write. The disconnected-archive Chromium fixture injects both a save failure and a subsequent read failure, then checks that the same read is retried and Ana's saved link is searchable.

**Concurrent review recovery:** The individual editor keeps a stale draft visible and offers an explicit discard-and-reload action for the same album. The disconnected-archive fixture saves a competing tag through the real API, reloads without a write, and then saves the person link while preserving the other edit and the results page.

**Search after a correction:** If refreshing results after a save fails, the browser confirms the save, clears stale results and offers a read-only retry of the same search. The disconnected-archive fixture removes Ana from one of two same-title albums, simulates a failed refresh, then checks that the unchanged album is the only one returned and no write is repeated.

**Validation:** At 360 px and desktop widths, complete open album → select Ana or her alias → save → find by Ana. Inspect synthetic light/dark captures, keyboard focus, touch targets, large text, empty/error states and the visible save action. Confirm that ordinary navigation and name-only review require no originals or external requests. Record the remaining physical-phone usability check separately.

### MVP 20B — Family Authentication Review and Passkey Trial

**Status:** `Ready Next` for the existing-auth review; passkey implementation is gated on origin and recovery validation

**Case:** Family members return easily with limited access, and the owner can revoke a lost device without running an external identity service.

**Scope:** First review the current invitation → session → protected request → revocation path across the browser and Android. Document what protects against code guessing, replay, cross-site writes, session theft and privilege escalation; add regression coverage for any demonstrated gap. Keep HTTPS, bounded invitations, hashed server secrets and limited curation as the free default. Do not describe any option as absolutely secure. Keep owner credentials outside the family app until its separate access design and device checks are complete.

**Existing access review:** The code uses 32 random bytes for each invitation and session, stores only their digests, and exchanges the invitation for a new secret in one conditional SQLite update. The existing suite includes a two-thread redemption test, expiry, revocation and same-origin write checks. The bilingual access guide now records the lost-device recovery order and distinguishes archive-wide family curation from single-album sharing. A synthetic HTTP regression now verifies CLI revocation and replacement: the lost credential and its invitation stay invalid, the replacement retains family permissions, and another household session remains active. Physical-device recovery and the passkey trial remain open.

**Optional next increment:** Use an existing invitation to enroll a passkey through a maintained WebAuthn library, with required user verification, one configured RP ID/origin, short-lived single-use challenges, per-credential revocation and recovery by a new owner invitation. Store public credentials and permissions in the existing SQLite database. Do not implement signature or attestation verification by hand. Compare device-local and synced credential recovery; do not promise offline sign-in on every authenticator.

**Dependencies and decision:** A stable DNS name, trusted HTTPS and compatible authenticators are required for the passkey trial. W3C specifies secure contexts and explicit origin/RP binding. Google's web OAuth redirect rules reject raw IP hosts except loopback, so a typical LAN-IP NAS is not a drop-in Google web login. Our current choice is to validate the local approach first; Google/OIDC remains an opt-in alternative only if an identified household need justifies provider configuration and internet dependence. Official [WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/) and [Google web redirect requirements](https://developers.google.com/identity/protocols/oauth2/web-server#uri-validation) were checked on 2026-11-22. No provider is enabled by this roadmap.

**Validation:** Existing auth tests reject expired/reused invitations, revoked sessions, cross-origin writes and curator administration; verify concurrent redemption and recovery. For a later synthetic passkey prototype, reject wrong origin/RP, wrong challenge, missing user verification, replay and revoked credentials. Try two household device/browser combinations with internet disconnected after enrollment, report any authenticator dependency, and measure recovery steps and NAS request/idle cost. The web remains usable with passkeys disabled.

## Planned Later

### Owner-only missing-album diagnostics

**Case:** When an album is absent after a scan, the owner can tell whether it was skipped, not indexed, or indexed but missing from a browse page.

**Scope:** Start with a read-only CLI check for one owner-supplied, archive-relative path. Reuse the source adapters, parser and index queries to distinguish an unavailable source, depth or parsing skips, and indexed albums. Report inconclusive results explicitly when the available scan data cannot explain a skip. Do not fetch photos, trigger a scan, or expose paths through family-facing endpoints.

**Index-only increment:** The operator can check an exact album path and its photo count through `scripts/diagnose_album.py`. The command opens the existing SQLite file read-only, needs no archive connection and reports absence without assigning a cause. A synthetic scan of two same-title albums in separate year branches verifies both lookups after disconnecting the archive. Pass `--check-source` to list only that album’s direct entries over local storage or FTP (MLSD or NLST fallback). The diagnostic counts supported photos and subfolders without retrieving images. An unavailable or unlistable folder is reported as inconclusive. The production NAS branch remains unverified.

**Validation:** Synthetic local and FTP fixtures distinguish a skipped branch from an indexed album on a later page and an unreachable source. The command leaves the archive and curation unchanged.

### MVP 19E — Face Enrollment and Review

**Status:** `Planned Later` — time-boxed local spike followed by an Android-first delivery decision. Keep the current Android delivery priorities.

**Family flow:** In **People → Faces**, an authorized curator chooses an album and starts a scan explicitly. The review queue shows face crops with photo context. On the first clear example, choose an existing person by name or alias and explicitly save the crop as a reference. Search and resolve aliases through the existing directory and store the stable person ID. If someone is missing, use the existing person editor and return to the same face. A person page shows registered examples and lets a curator remove them. A photo can contain several independently reviewable faces.

**Review:** Present a suggested person, an unknown face, or an ambiguous match. Offer **Confirm**, **Choose someone else**, **Skip**, and **Undo**. Turning a confirmed face into a reference is a separate action. A confirmation feeds the existing exact-photo person search; album-level links stay separate. Corrections and undo preserve independent manual tags and other confirmed faces for the same person in the same photo.

**Spike · one selected album, offline:** Use synthetic or explicitly consented fixtures, including group photos, age variation, blur, lookalikes and unknown people. Compare two paths on the same fixtures:

1. Detection and manual linking as the baseline. Verify the review workflow is useful without recognition.
2. Detection plus optional local similarity against a few explicitly curated references per person. Compare on-device Android processing with a bounded desktop batch. Assess the NAS only if measurements justify it. Check model licenses and offline operation before choosing a runtime.

Record detection misses, incorrect suggestions, abstentions, time to review, per-photo processing time, peak memory and storage. Hold back photos from reference enrollment for evaluation. Document a go/no-go for similarity and keep the manual flow viable on its own. Use a disposable fixture and validate resumable processing and cancellation before adopting a persistent design.

**Data and permissions:** Keep detections, reference examples, suggestions and confirmed links distinct. Key detections to photo revision and model version. Mark derived results stale on replacement and rescan only on request. Keep crops and embeddings local and private, with curator-only review and explicit deletion of references or all derived face data. Removing a reference should remove its derived data and invalidate dependent suggestions. Keep independent human-confirmed photo tags unless explicitly removed. Document access, retention and backup behavior before storing real face data. Keep scanning off by default, independent of indexing and outside MCP.

**Acceptance:** In an Android synthetic flow, find Ana by alias and enroll a reference; review two faces in one photo; skip an unknown or ambiguous face; correct a mistaken link and undo a confirmation. Exact-photo search returns only confirmed links. Interrupt and resume a bounded batch, replace a photo, and delete derived data without changing originals or independent tags. Record the spike results and next decision in this entry.

### Optional remote MCP transport and hosted-model evaluation

**Case:** Evaluate how accurately a hosted model proposes folder curation, then decide whether OpenCode over local stdio (including over SSH) is sufficient or a separate remote connector is justified.

**Scope:** Trial [OpenCode V2](https://opencode.ai/docs/mcp-servers) with GPT‑6.2 Sol using the shipped stdio tools on synthetic folders. A direct remote connector would be separate work: use authenticated, revocable, narrowly scoped access, keep it proposal-only by default, and leave the adapter disabled when unused.

**Dependencies:** OpenCode must be able to reach the chosen transport; the existing Chromantis HTTPS endpoint is not an MCP endpoint. Verify what tool output goes to the configured model provider. Real family metadata stays out of a hosted model unless the owner explicitly approves the specific data. Trial visual tagging with synthetic images or local inference first; use only explicitly selected, small previews if an owner approves a hosted image trial. Never grant the model unrestricted archive access or send originals by default.

**Validation:** Compare synthetic model proposals with known correct dates, acceptable titles, ambiguous people and existing tag rules. Before shipping any remote connector, verify discovery and live revocation and reject out-of-scope albums, database writes and original bytes. Measure idle memory and request latency on representative NAS hardware before deployment.

### Optional visual curation

- Try a second pass only for albums whose folder names provide little evidence. Start with synthetic images and local inference. Pick a small, representative sample of low-resolution previews from one operator-selected album; use it to propose reviewable scene, activity or object tags, not exact dates or identities.
- Compare folder-only results with folder plus visual evidence on a separate evaluation set. Measure useful tags, unsupported guesses, CPU and memory. Keep visual provenance distinct from folder-name evidence and require approval before applying a suggestion. Don't send family images to a hosted model without explicit approval of the specific preview sample.

### Browse albums by place and map

**Case:** A family member opens **Lugares** in the Android library, chooses a place, and browses its albums across years. A map offers another way into the same list.

**Scope:** Build the place list first using the existing curated album labels and permissions. MCP may propose a label explicitly named in the folder, but must not guess coordinates. Let a curator confirm an optional map point at city, town, or region precision, and reuse it across albums that share that place. Keep unresolved or text-only places searchable without putting them on the map.

**Privacy:** Do not request the phone's location or extract photo GPS for this feature. Keep album-to-place links and confirmed coordinates private. Before selecting a map or geocoding provider, check what requests disclose to third parties, and keep the place list usable without that provider.

**Acceptance:** Two albums labeled Madrid in different years appear under one confirmed marker and in the place list. An ambiguous name stays off the map until a curator resolves it. Opening a place and returning from an album restores the previous map or list position.

### Optional EXIF GPS

- Revisit only if manual places leave a specific retrieval gap, such as finding unlabelled photos from a known trip.
- Reuse the bounded local JPEG header reader in a separate opt-in workflow. Define how the owner controls visibility and clears retained coordinates before storing any.
- Validate activation and deletion on synthetic coordinates. Default extraction, browsing and search must continue to leave GPS out.

## Open Risks

- SQLite migration compatibility must remain stable as schema grows.
- Auth semantics should become explicit without making small-family deployment heavy.
- Telegram UX complexity must not leak into `app/` or `search/`.
- Future AI interpretation should stay explainable and must not silently replace deterministic retrieval.
- Archive access must remain strictly read-only in both FTP and local modes.

## Maintenance Note

- When a milestone lands, move it from `Ready Next` to `Done`.
- Update the existing MVP entry instead of appending loose notes elsewhere.
- Use this file as the progress ledger when resuming work, proposing features, or deciding what is still missing.
- When a new client or subsystem is added, anchor it to the existing `app/` and `api/` direction instead of creating a parallel roadmap.
