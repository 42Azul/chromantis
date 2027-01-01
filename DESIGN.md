# Chromantis interface direction

Chromantis is a family photo library for finding and classifying an existing archive.
The Android client uses Kotlin, Compose and Material 3. Code stays in English; the
family interface is Spanish. Use the same service, people and permission model.

## Shared family identity

- Give Android and the family web one Chromantis identity. Use the same wordmark,
  label vocabulary, icon family, spacing roles and semantic color roles. Use native
  Compose and web implementations and document the light/dark palette together.
- Explore an original mantis silhouette with a small spectrum accent around the
  eyes or wings. It should read at launcher size and in one color. Use the mark
  in the launcher and compact brand area. A larger illustration may help one
  intentional empty state when it supports a real action.
- Let photographs provide most of the color. Use the spectrum accent sparingly and
  keep text, focus, selection and errors distinct in both themes. Pair color with
  labels or shapes for state.
- Give the start screen direct access to Folders, Search and Organize. Show a
  resume action when there is a real last location. Use one primary action per
  context. Keep collages in search results or selected photos, and tag discovery
  within Search. Skip hero copy, ornamental cards, sticker-like mascots on every
  screen and repeated shortcuts.
- In **Buscar**, start with an editable query and shortcuts to **Lugares**,
  **Personas** and **Etiquetas**. Show **Fotos** and **Álbumes** as distinct
  results. Keep their return positions independently. Put **Afinar** beside
  the active search and make each filter removable.

## Visual and interaction rules

- Give the library a readable hierarchy: app identity, page title, content, then actions.
- Show years as large, quiet tiles with real indexed album counts. Never fabricate totals.
- Use compact, rounded Material icons from one family, always paired with labels for destinations.
- Put the three phone destinations within thumb reach: Folders, Organize, Search.
- Let lazy year, place and album cards request a small preview. The server
  chooses a real indexed image for each year. Missing previews fall back to
  the corresponding folder tile; never use an unrelated stock image.
- Keep album names readable without changing their indexed names or paths. Show full
  paths in the gallery, and retain stable identities for edits.
- Treat people as selectable rows with initials, names and saved aliases. Do not
  introduce face identification into manual tagging.
- Present quick classification as one calm folder card. Explain the exact source
  of a suggestion, keep swipe gestures optional, and provide equally clear buttons
  for accepting, leaving pending and opening the full editor.
- Use examples the local index can answer. Show where a match came from when
  opening a result. An album link can explain a photo result without confirming
  the presence of that person in the photo.
- Keep Save visible outside the scrolling review form, including conflict feedback.
- Use warm neutral surfaces, forest-green actions and restrained clay accents. Dark
  mode must preserve the same hierarchy. Avoid gradients, arbitrary arrows, emoji
  controls, decorative dashboards and promotional copy.
- Prefer grouping and spacing over divider lines. Touch controls need meaningful
  labels and adequate targets. Do not shrink text to squeeze in more controls.

## Android family browsing

- At first launch, **Pegar y continuar** reads a single text item only when
  tapped. The next screen shows the destination before any network request.
  **Ver álbum** opens a guest gallery with no family or owner controls.
  **Registrar dispositivo** pairs a named device with private library access;
  **Entrar** redeems a one-time invitation. Keep manual entry, address checks
  and owner access under **Otras opciones**. Authenticated family members
  return to their library. The gallery shortcut for creating links appears
  only after the owner has signed in on this device.
- In **Buscar → Etiquetas**, keep **Álbumes**, **Manuales** and **Automáticas**
  distinct. Automatic suggestions appear only when the server enables them.
  Keep the source visible when opening a grid of suggested matches.

- Set **Tu biblioteca** and the years in the Android system serif, with the
  app name and all controls in native Material sans. Give each year a real
  cover with its year and count below the image. **Tal día como hoy** and
  **Continuar** belong with the library heading; show **Continuar** only
  when there is a saved album. The date picker accepts 29 February and
  compares the same month and day across years.
- Use the library search shortcut to open **Buscar** ready for typing. The
  bottom tab opens the discovery view with the keyboard closed. Show places
  with covers, names, album and photo counts, and the year range. Keep exact
  unlinked labels and registered places distinct even if their names match.
  **Lista** includes locations without coordinates. **Mapa** draws bundled
  outlines locally and shows only explicit pins. Offer **Elegir marcador**
  as an alternative to touch. Preserve text labels when removing a link.
  Never geocode, infer coordinates or load external map tiles.
- Give each album a larger real cover beside its name and date, with a matching
  folder fallback. Keep filtering and sorting immediately above the list.
  At normal phone widths the name field and filter action share one row; they
  wrap at compact widths or large type. Preserve the list, filter and page
  position on return.
- In the album, keep the full archive path and put tags on one swipeable row.
  Put review tools in **Más opciones del álbum** beside **Seleccionar fotos**. In selection
  mode, show the count, edit and export actions, and a check on each thumbnail.
  Keep filenames under the 4:3 browse previews. Open the complete photo fit
  inside a neutral canvas, with **Guardar original** and **Compartir** within
  thumb reach. Swiping crosses page boundaries. Double-tap or pinch to zoom;
  include visible controls for zooming, fitting and stepping between photos.
  A one-finger drag pans an enlarged photo. At 1×, a left swipe advances
  and a right swipe goes back. Lifting a finger after a pinch must never
  advance the gallery. Apply the same rules in both guest viewers.
  Keep the title, tags and transfer actions bound to the displayed file. Back
  returns to its grid position. Cropping a thumbnail never changes the original.
- Keep the labeled **Carpetas**, **Clasificar** and **Buscar** destinations in
  the Material bar, with a shaped selection indicator. Nested screens use a
  48 dp back button and retain the clickable folder ancestors. Use the same
  action labels, path identities and photo selection semantics as before.
  Year and gallery grids reduce columns at larger font scales; controls wrap
  and the gallery toolbar can scroll independently when space runs short.
- Keep the current semantic palette: cream `#F8F7F3`, ink `#19211D`, and
  forest `#315C4C`; at night the corresponding colors are charcoal `#151A18`,
  soft white `#E6ECE7`, and mint `#A5D4BF`. Use dark system icons on cream and
  light icons on charcoal. Android's system appearance selects the starting
  window theme; the activity applies the family's saved appearance as it opens
  and after each change in **Ajustes**.
- The original vector mantis uses angled antennae, folded forelegs and a
  tapered body. Clay and teal eye accents are confined to the mark. The outline
  reads without those colors, including in the monochrome adaptive launcher
  layer. Reuse the same artwork at sign-in and beside the wordmark.

## One shared album

The owner chooses **Navegador sin VPN** or **Solo red privada** before creating
a link when both are available. Explain forwarding and expiry next to this
choice. The recipient label stays private. Keep owner actions out of guest
screens. A browser link goes straight to the cover, title, expiry and photos.
Use **Descargar foto** for a JPEG copy. Keep keyboard, touch and visible
navigation controls available and restore focus after the viewer closes.
Support pinch, double-tap and wheel zoom around the pointer. Scrub the
link fragment from the address bar and use the original message to reopen.

## Private access on the phone

Separate **Compartir un álbum**, **Biblioteca completa** and **Dispositivos y
códigos pendientes**. Show enrollment time, device limit and session lifetime
separately. Before revocation, state whose device or grant will close and
whether new registrations will stop. Put the optional 15-minute code after
the named access action. In **Historial de accesos**, show the result in words,
the time and available labels, including an album title where safe. Keep
requests, credentials, file paths and coordinates out of the history.

## References and tools reviewed

| Resource | Useful for | Boundary |
| --- | --- | --- |
| [Android layout and navigation patterns](https://developer.android.com/design/ui/mobile/guides/layout-and-content/layout-and-nav-patterns) | Native navigation, hierarchy, reachable actions | Phone layout comes first; validate wider and larger-text layouts separately |
| [Android UI kit and Theme Builder](https://developer.android.com/design/ui/mobile) | Type, spacing, palettes, Figma references | No runtime dependency on Figma or an online theme service |
| [Compose navigation bar](https://developer.android.com/develop/ui/compose/components/navigation-bar) and [edge-to-edge setup](https://developer.android.com/develop/ui/compose/system/setup-e2e) | Labeled top-level targets, selection indicators and system-bar contrast | Keep existing Compose navigation state and inset handling |
| [Compose accessibility defaults](https://developer.android.com/develop/ui/compose/accessibility/api-defaults) and [scalable content](https://developer.android.com/develop/ui/compose/accessibility/scalable-content) | 48 dp touch targets, accessible labels and layouts that reflow with font size | Check native TalkBack and large-text behavior; a static image cannot verify either |
| [Android adaptive Compose skill](https://github.com/android/skills/blob/main/jetpack-compose/adaptive/SKILL.md) and [adaptive icons](https://developer.android.com/develop/ui/compose/system/icon_design_adaptive) | Adapt the number of columns and preserve UI state; design the mark for launcher masking and theming | Use the applicable layout guidance with the existing Compose stack |
| [Ente Photos](https://ente.io/) and [Immich](https://immich.app/) | Photo-first browsing, albums, people and search | Learn interaction patterns; do not add their backup or AI services |
| [Google Fotos: búsqueda clásica](https://support.google.com/photos/answer/15235862?hl=es), [Ente places](https://ente.com/help/photos/features/search-and-discovery/map-and-location) and [Immich search](https://docs.immich.app/features/searching) | One phrase for a topic and a place, browsing by location and narrowing a search | Keep local matches explainable and automatic suggestions separate from family annotations |
| [UI/UX Pro Max Compose checklist](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/src/ui-ux-pro-max/data/stacks/jetpack-compose.csv) | Review state restoration, accessible semantics and lazy layout | Reviewed as a resource, not installed as a project dependency |
| [Android Studio MCP connections](https://developer.android.com/studio/gemini/add-mcp-server) and [Figma MCP Server Guide](https://github.com/figma/mcp-server-guide) | Options for working from a designed Figma file in an IDE | The current design source is the native UI and synthetic screenshots; no MCP server or external design-file access was needed |
| [Impeccable](https://impeccable.style/designing/) | Critique, hierarchy, consistency and iteration | Primarily a frontend workflow; adapt principles to Compose rather than generating web UI |
| [Mobbin](https://mobbin.com/) | References from shipped screens and flows | Optional research resource; no subscription required by Chromantis |

## Review loop

Run the existing synthetic Compose flow and inspect its exported light, dark,
album-cover, gallery and curation screens. The integration fixture keeps its offline
HTTP-client archive separate from its visual archive. Assert that Ana can still be
selected, saved and found by alias, and that Save is visible without scrolling.
Inspect the year grid, filtered album list, gallery, selection, original and
centered launcher mark together. Compare a compact window and larger font scale,
including action wrapping and returning to a scrolled second results page.

Screenshots of production composables in a test host are not proof of launcher
cold-start recovery, system-bar appearance or physical-device behavior. Check the
real activity with opposite system and in-app appearance settings as well. Keep
those checks explicit in PLANNING.md. Use synthetic content for all published
screenshots and comparisons.
