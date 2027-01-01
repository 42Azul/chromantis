---
title: Android preview
description: Build the native Kotlin and Compose APK and try it over private HTTPS.
---

**Received an album?** Tap its public link to open the album in your browser and choose **Descargar foto** to save a copy. If you have the app, you can copy the link and choose **Pegar y continuar → Ver álbum** on the welcome screen. Tap a photo to enlarge it, swipe to browse or select **Guardar copia** (Android 10 or later).

**Invited to the whole library?** Install the app on Android 8.0 or later, connect to the private network and copy the [family invitation](../start/private-access.md#invite-a-family-member-without-telegram). Tap **Pegar y continuar**, review the address, name the phone and select **Registrar dispositivo**. For a one-use code, select **Entrar**.

**[Download the signed Android release APK](https://github.com/42Azul/chromantis/releases/latest/download/Chromantis.apk).** Open `Chromantis.apk` on Android to install or update.

## What you can do

- **Folders** (*Carpetas*) shows years and albums with covers. In both viewers, pinch or double-tap to zoom and drag to pan. At normal size, swipe left for the next photo or right for the previous one, even across pages. Back returns to the grid at the last photo you saw. **Continue in…** (*Continuar en…*) reopens the last page visited through a year. This shortcut stays on the device and clears when the family session ends.
- **Search** (*Buscar*) accepts Spanish phrases like `barcos en Málaga`, `cumple de Ana` or `fotos de la playa con Ana antes de 2020`. Try dropping accents or using a saved alias. For a date, try `16 de marzo` or `16/03/2024`. Switch between **Fotos** and **Álbumes**. Edit the phrase or select **Afinar** to add `solo 2024` or `con Ana`. Tap **×** on a filter to remove it.
- **Search → Places** (*Buscar → Lugares*) shows locations recorded for albums. Type part of a name and tap a cover for albums in date order. Names work without coordinates. Two places can have the same name when the family has yet to confirm whether they refer to the same location.
- **Mapa** shows confirmed pins. Tap a pin or use **Elegir marcador → Ver álbumes vinculados**. Android draws the bundled Natural Earth outlines locally. Locations stay private from map providers.
- **Organize** (*Clasificar*) shows one album at a time. Swipe right to accept the visible tag or left to leave the album pending. Both actions have buttons. Open **Personas, fotos y etiquetas** to review people by name or alias or edit tag decisions. From a year’s gallery, open **Más opciones del álbum → Etiquetar este álbum** to correct a reviewed album.
- In **Search → Tags** (*Buscar → Etiquetas*), select **Álbumes** for albums or **Manuales** for photo labels added by the family. Enter part of a name and tap **Filtrar etiquetas**, then tap a label to open its exact matches. Each label shows its result count. For albums, refine with `solo 2024` or `con Ana`. For manually tagged photos, you can filter by confirmed person or **Año del álbum**. Tap **×** to clear individual filters. Tapping a label inside an album or photo opens its matches.
- When available, choose **Automáticas** to find a scene or object such as `barco` (boat). These suggestions come from the local classifier. They may contain errors and remain separate from family confirmations.

Open **Settings** (*Ajustes*) to choose light, dark, or the Android system appearance. The choice is stored on the device.

Album-search follow-ups also accept `con Ana y Luis` or names separated by commas. The updated local service requires both people to be linked to the album, resolves saved aliases, and keeps the previous search if any name is unknown. Each person remains a separate removable filter.

In an album or on the current page of a manual photo tag search, select two to four photos and tap **Crear collage** to preview them in selection order. Use **Subir** to move a photo earlier and **Quitar** to remove a photo while keeping at least two. Tap **Guardar collage** to save a new JPEG to the phone gallery. Use **Compartir** to open the Android share sheet with only the edited JPEG. If a preview is unavailable, tap **Reintentar** or remove the marked photo if at least two remain. This requires Android 10 or later and server previews.

For a manual photo tag search or **Photos by person**, use **Guardar búsqueda** to keep up to three different shortcuts on this device. **Reabrir búsqueda** in the tag catalog restores the saved label, year and person filters. The most recently saved searches appear first. Use **Quitar acceso** in the tag catalog to remove it, or sign out to clear it.

In **Carpetas → Tal día como hoy**, swipe through covers from this day across years. Tap **Cambiar fecha** to choose another month and day, including 29 February. Tap the cover to open an album, then **Tal día como hoy** in the gallery trail to return.

Inside a year in **Carpetas**, enter part of an album title and tap **Filtrar por nombre**. **Borrar filtro** shows all albums for the year again. The filter remains active when you return from a gallery.

Open the **Por carpeta** menu. Choose **Por nombre** to sort albums alphabetically or **Por fecha** to see the newest dates first. You can combine the order with the name filter.

In **Clasificar**, tap **Elegir álbum** to edit an existing album directly. Filter by title, then use the folder path to distinguish albums with the same name. Saving returns to the filtered picker.

Open **Clasificar fotos** in the selected album to tag one photo or a batch from the same page. To reverse a batch label, select the same photos again and choose **Quitar** in the tagging dialog. Save or discard pending album edits before switching to photo classification.

In **Revisar foto a foto**, **Deshacer última decisión** returns to the previous photo. If you leave with pending decisions, choose **Continuar revisión** to keep them or **Descartar** to close without saving.

## A short walkthrough

These screenshots show the redesigned production Compose screens in a disposable test host with synthetic photos. A separate disconnected fixture still checks that metadata search and tagging work without the photo source. They contain no family data. System bars and keyboard placement can differ on your phone.

1. **Open your photos.** Copy the link or invitation and tap **Pegar y continuar**. The app displays the address before connecting. Chromantis encrypts the saved family session with Android Keystore and the owner can revoke it.

![Android welcome screen in light mode with the Pegar y continuar action.](../../../assets/screenshots/android-sign-in-light.png)

With a public link, you see just the shared album. Tap **Ver más fotos** at the bottom of the grid to continue. A missing preview leaves the other photos available.

![Guest album in Android with boat previews and one missing thumbnail.](../../../assets/screenshots/android-guest-grid-light.png)

2. **Open Folders.** Pick a year by its cover, browse **Tal día como hoy** or tap **Buscar fotos y álbumes** to start typing.

![Android Folders in light mode, showing the synthetic indexed years.](../../../assets/screenshots/android-folders-light.png)

3. **Classify one folder.** **Organize** presents one pending album as a focused card. The proposed tag names the folder text that produced it. Swipe is optional: the same accept and leave-pending actions are large buttons, and the full people, photo and tag editor stays one tap away.

![Quick album classification with a name-based suggestion and explicit actions.](../../../assets/screenshots/android-classify-light.png)

This first pass uses only the existing index and folder name. Opening the detailed editor is what requests photo previews; the quick card does not open an image or contact a model.

4. **Open an album.** Album cards show a readable title, date and a cover when one is available.

![Album cards with a visible cover, a readable folder title and date.](../../../assets/screenshots/android-albums-light.png)

The app loads thumbnails for visible covers. A folder appears if a preview is missing. Originals load when you open individual photos.

![The photo gallery with rounded previews and selection controls.](../../../assets/screenshots/android-gallery-light.png)

5. **Tag an album.** Open **Etiquetar este álbum** in the three-dot menu, select a person by name or alias and save. Search `Anita` under **Buscar → Álbumes** to find that album. To confirm the person on specific photos, use **Seleccionar fotos**.

![Album review with the synthetic person Ana selected.](../../../assets/screenshots/android-review-light.png)

6. **Choose an appearance.** **Settings → Dark** changes the same screens. Light and system appearance are available too.

![The same Android folder list in dark mode.](../../../assets/screenshots/android-folders-dark.png)

7. **Find a photo.** If you remember the place, open **Buscar → Lugares**. You can also type `barcos en malaga` to combine a photo label with the location of an album.

![Search with examples and shortcuts to places, people and tags.](../../../assets/screenshots/android-discover-light.png)

![Places with covers, counts and years in dark mode.](../../../assets/screenshots/android-places-dark.png)

![Two photos of boats found by words and location.](../../../assets/screenshots/android-words-light.png)

Tap a photo to see why it matched and open its album. An automatic tag is a suggestion. Use **Buscar → Personas → Fotos por persona** to limit results to people confirmed on individual photos.

![Albums matching the alias Anita in dark mode.](../../../assets/screenshots/android-search-dark.png)

8. **Search by what is in the photo.** Try `barco` under **Buscar → Etiquetas → Automáticas**. Each label shows how many photos the model suggests. Tap it to see them.

![Two synthetic photos under the automatic boat label in dark mode.](../../../assets/screenshots/android-visual-tags-dark.png)

The Compose walkthrough presses the real controls for sign-in, navigation, cover loading, saving without scrolling to the button, alias search and appearance. A separate launcher test opens the exported activity, signs in with its production encrypted preferences, visits an album, recreates the activity, closes it and starts a fresh activity. It follows **Continue in…** back to that album and signs out. This covers activity recreation and a fresh launch on the emulator; it does not simulate full process death or replace testing on a physical phone.

## Session protection

The app encrypts its saved family session with AES-GCM using a device key in [Android Keystore](https://developer.android.com/privacy-and-security/keystore). The encryption authenticates the NAS origin too. Existing saved sessions migrate on first launch; the old plaintext preference is removed after encryption. Session preferences remain excluded from backup and device transfer.

If the device key is unavailable or the saved envelope is damaged, request a new family code. The app does not fall back to plaintext storage. If saving a newly issued session fails, it warns you and lets you continue for that app instance. Signing out or session revocation clears the saved session and album shortcut. Server-side expiry and revocation still apply.

On an updated server, browsing over HTTPS renews your session for another 90 days, at most once every 24 hours. An expired or revoked session needs a new invitation. The app only asks for renewal on ordinary browsing requests.

This protects the saved value, not a compromised device or app process. It adds no biometric prompt, external service or NAS workload. Device-backed key creation and recovery still need a physical-device check. On the synthetic fixture, sign in, restart and check that the session resumes; sign out and verify that another code is needed. With a debug build and synthetic data only, inspect the app's preferences: `session_encrypted` should exist, with no `session` plaintext value. Repeat after an in-place upgrade, signed with the same key, from a build that saved the legacy `session` value. Never copy real session credentials into reports.

## Check the index

Open **Settings → Index status** (*Ajustes → Estado del índice*). It shows whether the latest scan is running, completed or failed, and the last successful index date supplied by the server. **Refresh status** (*Actualizar estado*) checks again; the screen does not poll in the background or open photos. With no scan history it says so, and a failed scan does not replace the last successful date.

### Owner panel

Open **Otras opciones → Administrar biblioteca** on the welcome screen or **Ajustes → Administrar biblioteca** inside the library. Connect to the private network or VPN, enter the owner's private HTTPS administration address in **Dirección HTTPS privada**, and enter the **Clave del propietario**. The app remembers the address. It discards the key when you close the panel or switch apps.

Confirm the address and tap **Verificar acceso**. **Buscar carpetas nuevas** starts an index scan after confirmation. Use **Actualizar estado** to check progress.

In **Biblioteca completa → Crear acceso para una persona**, enter a name and a limit of 1–10 devices. Tap **Compartir código** and send it privately to that person. The code allows registrations for 24 hours. Each device gets a renewable 90-day session. A one-use code valid for 15 minutes is also available.

![Registration for a synthetic family member with a limit of two devices.](../../../assets/screenshots/android-grant-light.png)

**Dispositivos y códigos pendientes → Revocar dispositivo** removes one device and closes enrollment for its grant. **Revocar acceso completo** removes all devices under that grant. **Historial de accesos** shows recent activity and denials.

With an active family session on the same origin, choose **Administrar lugares** to register places, confirm or remove pins and link albums. Removing a pin preserves the place.

![Private map with one synthetic marker in dark mode.](../../../assets/screenshots/android-map-dark.png)

To share one album, update to 0.5.0 or later and tap **Crear enlace de álbum**. Select the album and choose **Navegador sin VPN** if you have configured the [guest viewer](../reference/api.md#private-owner-dashboard-and-guest-links). **Solo red privada** gives access to originals with metadata on the private network. Enter a label in **Para quién**, set a lifetime, create the link and tap **Compartir enlace**. You can send it to multiple people. Anyone receiving a forwarded copy can also use it. Under **Compartir un álbum** you can see approximate last use and tap **Revocar**. Previously downloaded copies remain on the device.

![Creating a seven-day album link for a synthetic guest with no VPN.](../../../assets/screenshots/android-owner-link-light.png)

## Tag individual photos

1. Open a gallery and tap **Select photos** (*Seleccionar fotos*) or press and hold a photo. Select the photos on the current page.
2. Tap **Tag photos** (*Etiquetar fotos*). Choose **Add** (*Añadir*) or **Remove** (*Quitar*), then choose an existing person by name or alias, enter a one-word tag, or do both. Confirm to apply the change to the selection. Back exits selection before any change is saved.
3. Open **Search → People → Photos by person** (*Buscar → Personas → Fotos por persona*) and enter a name or alias. These results use confirmations recorded on individual photos. The album search still includes people linked to an album.

If you are unsure of the saved name, tap **Elegir persona** before searching to open the directory and see its aliases.

Open **Search → People** (*Buscar → Personas*) to browse the paged directory. Search by name or alias and tap a person to see their saved aliases and confirmed photos. **Linked albums** (*Álbumes vinculados*) opens albums linked to this person, including those whose individual photos have yet to be confirmed. Back returns to the same person and directory filter. Use **Clear filter** (*Borrar filtro*) to return to the first page of the full directory.

An administrator can choose **Add alias** (*Añadir alias*), verify an existing administrative chat token and save an alias. The credential stays in memory while the dialog is open. Closing it requires verification again. Choose **Correct** beside a saved alias to replace it. After administrative verification, enter the corrected alias and confirm the displayed change. **Remove alias** (*Retirar alias*) asks for a separate confirmation. If another administrator changes the alias while editing, choose **Reload aliases** (*Recargar alias*) to see the current list before trying again.

To narrow the confirmed photos, enter a one-word manual photo tag in **Etiqueta manual opcional**, then search. For example, use `Anita` and `romería`. Clear the tag field and search again to see all confirmed photos for that person. Changing the person or tag starts from the first results page. This combined filter requires the updated local service that supports `person` together with `tag`.

After the person search, use **Año del álbum** to narrow the results by year. Tap the active year to remove that filter.

Photo edits require curation permission. If an indexed photo changes during editing, refresh the gallery and select the photos again.

With thumbnails enabled, **Review photo by photo** (*Revisar foto a foto*) lets you choose one person for a pass through the current gallery page. Swipe right to mark a photo or left to skip it. The buttons do the same. Use **Undo last decision** (*Deshacer última decisión*) to go back one photo. **Save** applies the new links in one batch. Closing the review discards its draft. If a preview is unavailable, you can skip the photo.

The full flow on a current physical phone is pending. The native client in `android/` uses Kotlin and Jetpack Compose with Material 3. Archive access, permissions, indexing, and curation remain in the shared service.

## Build and install

### Download the verified release APK

Download `Chromantis.apk` and `SHA256SUMS.txt` from the [latest GitHub release](https://github.com/42Azul/chromantis/releases/latest). You can also get both files from the `chromantis-release-<commit>` artifact of a signed `main` run in the [Android verification workflow](https://github.com/42Azul/chromantis/actions/workflows/android.yml). Artifact downloads require a GitHub sign-in and expire after seven days. A run that warns that signing is not configured produces no APK artifact.

Verify the download before installing it:

```bash
sha256sum --check SHA256SUMS.txt
adb install -r Chromantis.apk
```

This is a non-debuggable release APK signed with the existing CI certificate. Previous APKs signed with that certificate can update in place. If your installed APK was signed with a different key, such as a local debug key, uninstall it before installing the release and sign in again.

### Build it locally

Build on a development computer with JDK 17 or 21, Gradle 8.13, Android SDK Platform 36 and Build Tools 36.0.0. Set `ANDROID_HOME` to the SDK directory. From the repository root:

```bash
gradle -p android spotlessCheck testDebugUnitTest assembleDebug lintDebug
adb install -r android/build/outputs/apk/debug/Chromantis-debug.apk
```

The debug APK is signed by the local debug key. Open it with a private HTTPS origin reachable by the device and a family code. For an HTTPS reverse proxy, follow the [private access settings](../start/private-access.md). Plain HTTP is disabled. The debug build also trusts certificates installed by the Android user for local fixtures. Release builds use the platform trust store. Run `gradle -p android spotlessApply` to format Kotlin with the pinned ktfmt version.

## Test Android Keystore

With a disposable Android emulator or test device connected through `adb`, run:

```bash
gradle -p android connectedDebugAndroidTest
```

Four instrumented tests exercise the actual Android Keystore provider: encrypted persistence with a non-exportable key, legacy preference migration, origin mismatch, and recovery after key deletion. Each test creates a random test-only key alias and preferences file and removes only those resources. No NAS, photos, family credentials or release signing keys are involved.

The [Android verification workflow](https://github.com/42Azul/chromantis/actions/workflows/android.yml) runs these tests on an API 36 emulator, alongside Kotlin formatting, JVM tests, APK builds and lint. With signing configured, successful runs on `main` verify the release APK's certificate, install and launch it on the emulator, and upload the release artifact. The workflow skips execution if the repository becomes private. The [physical-phone checks](#physical-phone-release-checks) are still needed.

### Native client over HTTPS

The CI suite also runs the Kotlin HTTP client against the real Python service with a disconnected synthetic archive. It checks one-time sign-in, encrypted session restoration, gallery paging, linking Ana, finding the album by alias, and rejection after sign-out. This is a client/service integration test; the visual interaction drill remains pending.

To reproduce it on a disposable emulator, create the temporary certificate shown below, then run this helper instead of the interactive fixture:

```bash
PYTHONPATH=src python tests/android_instrumentation_fixture.py \
  --cert "$fixture_dir/cert.pem" --key "$fixture_dir/key.pem" \
  --config android/src/androidTest/assets/fixture.json
```

In another terminal, run `gradle -p android connectedDebugAndroidTest`. Restart the helper before each run to issue a fresh one-time code. The helper binds only to host loopback and prepares an ignored asset for the test APK. Only the test process trusts that generated certificate; hostname verification stays enabled and the app's certificate rules are unchanged. Ctrl+C removes the asset and temporary fixture. Without the generated asset, the client and Compose tests are skipped; the four Keystore tests still run. Use only disposable emulators and synthetic credentials.


To export the synthetic screenshots on a disposable API 29+ emulator, add `-Pandroid.testInstrumentationRunnerArguments.captureScreenshots=true` to the Gradle command. The test writes only its generated PNGs to `Download/chromantis-compose/`; they survive test-app cleanup. Ordinary test runs do not write screenshots to shared storage. CI validates the PNG headers before exporting them, including the owner panel in light and dark mode.

## Sign a private release

For a private release APK, create a signing key once and keep it outside the repository. Copy `android/keystore.properties.example` to `android/keystore.properties`, use the absolute path to that key, and replace every placeholder. The local properties file, `.jks` files, and `.keystore` files are ignored by Git. Build and verify the signed artifact:

```bash
keytool -genkeypair -v -keystore /private/path/to/chromantis-release.jks \
  -alias chromantis -keyalg RSA -keysize 3072 -validity 10000
gradle -p android spotlessCheck testDebugUnitTest assembleRelease lintRelease
apksigner verify --verbose android/build/outputs/apk/release/Chromantis-release.apk
```

Back up the keystore and its passwords privately. Android updates must be signed with the same key. For CI or another trusted build host, leave `keystore.properties` absent and provide `CHROMANTIS_KEYSTORE_PATH`, `CHROMANTIS_KEYSTORE_PASSWORD`, `CHROMANTIS_KEY_ALIAS`, and `CHROMANTIS_KEY_PASSWORD` instead. If Gradle cannot find `assembleRelease`, check that all four signing values are set. Without them, the release variant is disabled and the general `assemble` command builds only the debug APK.

## Test with a synthetic archive

For a local emulator smoke test, install the existing thumbnails extra for Pillow. Generate a temporary certificate for the emulator's host alias and run the fixture without the NAS:

```bash
fixture_dir=$(mktemp -d)
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=Chromantis-Fixture \
  -addext 'subjectAltName=IP:10.0.2.2' \
  -keyout "$fixture_dir/key.pem" -out "$fixture_dir/cert.pem"
PYTHONPATH=src python tests/android_fixture.py \
  --cert "$fixture_dir/cert.pem" --key "$fixture_dir/key.pem"
```

Install the temporary certificate as a trusted user CA on the disposable emulator. Set the address to `https://10.0.2.2:8443` and use the fixture's printed one-time code. Open 2024, browse the second gallery page, open a photo, and rotate the device. Check that the same photo remains open and that going back returns to the second page. Relaunch the app to check the retained session.

To check the same fixture over HTTPS without opening the app, run `PYTHONPATH=src python -m unittest discover -s tests -p test_android_fixture.py -v`.

From **Organize**, swipe left on the first card, then use **Start again** (*Volver al principio*) at the end of the queue to revisit it. In **Folders**, open the 2024 beach album and choose **Tag this album**. Find `Anita`, select Ana, and save. Open **Search**, search `fotos de la playa con Anita antes de 2025` and check that the two filters appear. Remove the year with **×** and check that the person filter still applies.

On a fresh fixture with `--index-only`, swipe right on a suggested tag. The app shows the next suggestion for that album, or advances when all suggestions are decided. Open the tagged album from **Folders** and check the decision in **Tag this album**. Try the buttons and the swipes with the synthetic archive disconnected.

To check individual tagging, select photos 1 and 3 in the 2024 album and add Ana. Search for `Anita` under **Photos by person** and check that exactly those two appear.

Add the manual tag `romería` to photos 2 and 3. Search `Anita` with `ROMERIA` in the optional tag field and confirm that photo 3 is the only result: photo 1 has Ana but no tag, and photo 2 has the tag but no Ana. Change the tag to `unknown` and confirm the empty result. Clear the tag and search again to restore photos 1 and 3. Remove Ana from photo 1 and search again; only photo 3 should remain. Press Ctrl+C in the fixture terminal to remove its temporary SQLite index and photos.

To try reviewing by gesture, run a fresh fixture with the synthetic archive connected. In **Review photo by photo**, choose Ana, mark photo 1, skip photo 2, mark photo 3, undo and skip photo 3. Save and check that the confirmed search returns just photo 1. Repeat with the batch editor and compare time and missed or incorrect selections.

To check the folder trail, open the second gallery page in 2024 and open a photo. Tap the album in the trail to go back to page two, then tap **Folders** to reach the year list in one step. Close and reopen the app and tap **Continue in…** to return to page two. If a reindex removed that page, the shortcut opens the first available page instead.

To test revocation, run the command below in a second terminal using the fixture's printed **SQLite** path and **Family access ID**. Then open another year in the app and check that it asks for a new code.

```bash
SOURCE_TYPE=local SOURCE_ROOT=/tmp SQLITE_PATH=/tmp/chromantis-android-EXAMPLE/index.db \
  python scripts/family_access.py revoke 1
```

On Android 10 and newer, open a photo and choose **Guardar original** to save a copy under **Pictures/Chromantis**. The app downloads the original on demand, with a 32 MiB limit.

If an original exceeds 32 MiB, the viewer explains the limit. Go back and choose another photo.

In the photo viewer, choose **Compartir** to open Android's share sheet with the original. Select an app and confirm there when you want to send it. Sharing prepares a private temporary copy and supports originals up to 32 MiB.

In the gallery, choose **Seleccionar fotos** and mark up to ten photos. Tap **Compartir selección** to prepare their originals (32 MiB total) and open Android's share sheet. You can cancel preparation or change the selection and retry if it is too large.

On Android 10 and newer, **Guardar selección** saves the marked originals to **Pictures/Chromantis**. Each attempt handles up to ten photos and 32 MiB. If you cancel or a file fails, keep the same selection open and retry to save the remaining files.

## Recovering a temporary connection failure

If the server cannot be reached, check connectivity and, if you use a private network, check that it is available. Then select **Retry** on the current screen. You do not need to pair again for a temporary outage. A certificate error is reported separately; retrying does not bypass HTTPS checks. An expired or revoked session still requires a new invitation.

If the local photo archive is temporarily disconnected, folder browsing can continue using the index. When the archive returns, tap **Reintentar** in the photo viewer to reopen the original with the same session.

If Android says the server is temporarily unavailable, wait a moment and retry from the same screen. During pairing, use **Comprobar dirección** or **Entrar** again with the same address.

If a proxy temporarily rejects a request while you are signed in, choose **Retry**. Android keeps the current session and asks for a new invitation when the Chromantis service confirms that access has expired or been revoked.

## Physical-phone release checks

Use the same APK for every row and record its build or commit, the Android version, the device model and the date. Use a disposable family invitation and synthetic photos served on a private network. Keep addresses, codes and photo contents out of the results. Record **Pass**, **Fail** or **N/A** for each row and explain any N/A. Keep a required check open until it has been run.

| Check | Expected result | Result |
| --- | --- | --- |
| Redeem an invitation, then try it again in a separate session. | The first sign-in works and the second redemption is refused. | |
| Open gallery page two, rotate the phone and return from a photo. | The album and page are preserved. | |
| Open another app, terminate the background Chromantis process and start Chromantis from its launcher. Record whether the process was actually terminated. | The family session still works and **Continue in…** opens the saved gallery page. | |
| Revoke the test session and open a different year. | The next protected request asks for a new code. A new invitation restores access. | |
| Disconnect Wi-Fi or stop the fixture while opening an uncached preview, then restore it. | The failed request is visible and retry loads the preview. | |
| Deny local-network access where Android provides that control, then grant it. | The app recovers and can open a photo after access is restored. | |
| Browse the year with the two split-year branches with the fixture started using `--split-year`. | The two same-title albums open as separate galleries, including an album on a later page. | |
| Open a cover, save one original and a selection, and share a synthetic photo through the Android share sheet. | The cover appears, saved files open in the phone gallery, and the receiving app opens the shared photo. | |

For each failure, record the shortest reproduction, what appeared on screen and who will follow up. Leave any row unrun if the fixture or device cannot exercise it.

In Settings → Index, Search for new folders asks for a temporary owner credential and a separate confirmation. Refresh the status to see the result. The credential is discarded when closing the dialog.

If **Índice** says the archive returned an empty listing, your previous index is still available. The owner can check the mount or source settings, scan again and select **Actualizar estado** to check recovery.

If a scan is already active, choose **View status** to inspect it without starting another. Closing the dialog discards the temporary credential.

The owner can create a 15-minute pairing invitation in the [private dashboard](../../operate/maintenance/#open-the-private-owner-dashboard). Copy the full invitation and tap **Pegar y continuar**. The app reads the clipboard on that tap. Check the address before selecting **Entrar**. To paste into a field instead, select **Otras opciones → Pegar como texto**.

Under **Otras opciones → Tengo una dirección y un código**, type the address and select **Comprobar dirección**. This works even before you have a code. The HTTPS check verifies that the address protects the archive and that an empty sign-in request reaches Chromantis. It sends no invitation or session credentials. If the check fails on an otherwise working address, ask the owner to check that the proxy forwards sign-in POSTs with their original Origin header.

If the invitation is rejected, ask the owner for a new one. Tap **Volver**, copy the new invitation and choose **Pegar y continuar**. Check the address before tapping **Entrar**.

If the server is temporarily unavailable while signing in, wait a moment and tap **Entrar** again with the same code. A busy database leaves the invitation usable until its original expiry.

If connectivity fails while signing in, retry after restoring it. The server may already have redeemed the code before the reply was lost. If retry reports a rejected code, request a new invitation. This differs from a temporary outage during an existing session, which does not require pairing again.
