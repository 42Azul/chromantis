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
- Keep the same task and labels across clients. In Search, start with a clear
  query field and **Tags**, distinguish photo results from albums, and use
  removable filters. Preserve position on return. Offer conversational refinement
  only where it helps the active search.

## Visual and interaction rules

- Give the library a readable hierarchy: app identity, page title, content, then actions.
- Show years as large, quiet tiles with real indexed album counts. Never fabricate totals.
- Use compact, rounded Material icons from one family, always paired with labels for destinations.
- Put the three phone destinations within thumb reach: Folders, Organize, Search.
- Show album covers only when entering an album list. Lazy visible cards request one
  small preview through the existing client and its bounded cache. The year library
  uses index metadata only. Missing previews fall back to a folder tile.
- Keep album names readable without changing their indexed names or paths. Show full
  paths in the gallery, and retain stable identities for edits.
- Treat people as selectable rows with initials, names and saved aliases. Do not
  introduce face identification into manual tagging.
- Present quick classification as one calm folder card. Explain the exact source
  of a suggestion, keep swipe gestures optional, and provide equally clear buttons
  for accepting, leaving pending and opening the full editor.
- Make search read like a short conversation: offer grounded example prompts, keep
  the current request visible, accept one refinement at a time, and show removable
  deterministic filters beside visual results. Do not imply that a model ran when
  the local rules handled the request.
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
  **Entrar** redeems a family invitation. Keep manual entry, address checks
  and owner access under **Otras opciones**. Authenticated family members
  return to their library. The gallery shortcut for creating links appears
  only after the owner has signed in on this device.
- In **Buscar → Etiquetas**, keep **Álbumes**, **Manuales** and **Automáticas**
  distinct. Automatic suggestions appear only when the server enables them.
  Keep the source visible when opening a grid of suggested matches.

The 81 synthetic baseline captures show the main opportunities: in light mode
the status icons are hard to see, the album gallery spends several rows on
text actions, and the original photo sits below its actions with unused space.
The album name, date or path, and real cover are the cues that help someone
choose an album. Keep those cues consistent across folder browsing and search.

- Set **Tu biblioteca** and the years in the Android system serif, with the
  app name and all controls in native Material sans. Use one quiet, neutral
  year tile with a forest folder badge and the indexed count. **Tal día como
  hoy** and **Continuar** belong with the library heading; show **Continuar**
  only when there is a saved album. The library still uses metadata alone.
- Give each album a larger real cover beside its name and date, with a matching
  folder fallback. Keep filtering and sorting immediately above the list.
  At normal phone widths the name field and filter action share one row; they
  wrap at compact widths or large type. Preserve the list, filter and page
  position on return.
- In the album, keep the full archive path and put tags on one swipeable row.
  Group shorter rows of actions around **Seleccionar fotos**. In selection
  mode, show the count, edit and export actions, and a check on each thumbnail.
  Keep filenames under the 4:3 browse previews. Open the complete photo fit
  inside a neutral canvas, with **Guardar original** and **Compartir** within
  thumb reach. Cropping a thumbnail never changes the original.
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

## References and tools reviewed

| Resource | Useful for | Boundary |
| --- | --- | --- |
| [Android layout and navigation patterns](https://developer.android.com/design/ui/mobile/guides/layout-and-content/layout-and-nav-patterns) | Native navigation, hierarchy, reachable actions | Phone layout comes first; validate wider and larger-text layouts separately |
| [Android UI kit and Theme Builder](https://developer.android.com/design/ui/mobile) | Type, spacing, palettes, Figma references | No runtime dependency on Figma or an online theme service |
| [Compose navigation bar](https://developer.android.com/develop/ui/compose/components/navigation-bar) and [edge-to-edge setup](https://developer.android.com/develop/ui/compose/system/setup-e2e) | Labeled top-level targets, selection indicators and system-bar contrast | Keep existing Compose navigation state and inset handling |
| [Compose accessibility defaults](https://developer.android.com/develop/ui/compose/accessibility/api-defaults) and [scalable content](https://developer.android.com/develop/ui/compose/accessibility/scalable-content) | 48 dp touch targets, accessible labels and layouts that reflow with font size | Check native TalkBack and large-text behavior; a static image cannot verify either |
| [Android adaptive Compose skill](https://github.com/android/skills/blob/main/jetpack-compose/adaptive/SKILL.md) and [adaptive icons](https://developer.android.com/develop/ui/compose/system/icon_design_adaptive) | Adapt the number of columns and preserve UI state; design the mark for launcher masking and theming | Use the applicable layout guidance with the existing Compose stack |
| [Ente Photos](https://ente.io/) and [Immich](https://immich.app/) | Photo-first browsing, albums, people and search | Learn interaction patterns; do not add their backup or AI services |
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
