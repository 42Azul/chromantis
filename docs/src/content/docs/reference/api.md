---
title: Local API
description: Authentication, search, album review, and photo tagging endpoints.
---

## Place directory and map search

- `GET /api/v1/places` returns reusable places as `items` with `id`, `name`, `latitude`, `longitude` and `album_count`. Unpinned places have null coordinates. It requires a configured API credential or an active family session; an album-share link does not grant access.
- `GET /api/v1/places?bbox=-5,39,-2,42` returns pins within `west,south,east,north` in degrees. West greater than east crosses the antimeridian. Use `limit` (1–100) and the returned `next_after` as `after` for another page.
- `GET /api/v1/folders?place_id=1&sort=timeline` searches for albums linked to that exact place. It can be combined with the existing year query, date filters, and pagination. `place=Madrid` is still a separate text search and includes older unlinked labels. Pins are not included in album-share responses.

Use the [place CLI](../operate/maintenance.md#curate-places-and-map-pins) to create records and confirm coordinates. Neither the folder search nor the map API reads the archive or sends requests to an external map provider.

The browser, bot, and Android client share the application service. Use this HTTP API from a trusted local client.

Available read-only endpoints:

- `GET /api/v1/health`
- `GET /api/v1/stats`
- `GET /api/v1/years?from=2019&to=2021`
- `GET /api/v1/folders?q=city&limit=10`
- `GET /api/v1/images?q=city&limit=10`
- `GET /api/v1/album-images?path=<indexed-album-path>&limit=30&offset=0`
- `GET /api/v1/random?q=city&count=3`
- `GET /api/v1/people`

For paged people lookup, send `GET /api/v1/people?name=Anita&limit=20&offset=0`. The optional `name` matches part of a name or alias, ignoring case and accents. The response adds `next_offset`. Each item includes the person ID, display name, and alias and album counts. Family sessions can read this list. Person detail and editing still require their existing API credentials.

Use `Authorization: Bearer <token>` or `X-API-Token: <token>` on the private API. `/api/v1/health` is public. Family sessions and album links have their own access rules. `API_TOKEN` keeps its existing read-only access to search. Chat tokens use the current Telegram role and stop working while their chat is unauthorized.

Family sessions can use `/api/v1/years`, `/api/v1/folders` and `/api/v1/album-images` to browse the index. The album-images route takes the exact, URL-encoded path returned by folder search and returns `{"items": [...], "next_offset": ...}` in file-path order. The page size is capped at 50, and `next_offset` is null on the last page. These requests read SQLite metadata only. A client can request thumbnails separately when needed.

### Photo search and browsing by place

Use an active family session or API read credential. Album links only grant access to the shared album.

- `GET /api/v1/years?covers=1` adds `cover_path` and `cover_identity` when thumbnails are enabled and the year has a nonempty album. Request `/api/v1/thumbnail?path=…` as cards become visible.
- `GET /api/v1/album-places?name=malaga&limit=30&offset=0` matches place names regardless of case and accents. Each item includes `name`, `place_id`, `album_count`, `photo_count`, `cover_path` (an album path), `first_year` and `last_year`. The response contains `items` and `next_offset`. Omit `name` to start with places from the most recent albums.
- Use `/api/v1/folders?place_id=1&sort=timeline` for a registered place. For a null `place_id`, use `place_label` with the URL-encoded **exact name**. Each filter echoes the applied selector. Provide only one selector. Unlinked labels remain separate from registered places even when their names match.
- `GET /api/v1/photo-search?q=barcos%20en%20M%C3%A1laga` returns `items`, `filters` and `next_offset`. It accepts `limit` (default 30, maximum 50) and `offset`. Use up to 32 words and people. Searches handle Spanish accents, common plurals, dates, seasons, aliases and places. All terms missing from album context must occur on the same photo. Photo-specific matches come first.
- `match_sources` distinguishes `album` (album context), `person` (confirmed on the photo), `manual` (manual tag), `visual` (enabled, current classifier suggestion) and `filename`. Family discovery excludes machine captions and OCR. Use `/api/v1/confirmed-images` to require photo-level confirmation.

Image results also include an opaque `identity` for the indexed revision. Use `(path, identity)` for private, session-scoped thumbnail reuse; never treat it as authorization. A replaced photo receives a new identity after indexing. If an older server omits the field, fetch the preview again. See [preview configuration and cache limits](../operate/configuration.md#missing-photo-previews).

To configure an owner token, set `TELEGRAM_ADMIN_CHAT_ALLOWLIST` to the owner chat ID and put a separate token for that ID in `API_CHAT_TOKENS`. Generate one token per chat with `python -c 'import secrets; print(secrets.token_urlsafe(32))'` and restart the API after changing the configuration.

```dotenv
TELEGRAM_ADMIN_CHAT_ALLOWLIST=123456789
API_CHAT_TOKENS={"123456789":"replace-with-generated-token"}
```

| Method and path | JSON input | Success response | Access |
| --- | --- | --- | --- |
| `GET /api/v1/auth/me` | | `{"item": principal}` | Any authorized chat token |
| `GET /api/v1/admin/chats` | | `{"items": [principal]}` | Admin or owner |
| `PATCH /api/v1/admin/chats/{chat_id}` | `{"role":"viewer"}` | `{"item": principal}` | Owner, dynamic chats |
| `DELETE /api/v1/admin/chats/{chat_id}` | | `{"revoked":true}` | Admin for viewers, owner for any dynamic chat |
| `GET /api/v1/admin/invites` | | `{"items": [invite]}` | Admin for active viewer invites, owner for all active invites |
| `POST /api/v1/admin/invites` | `{"role":"viewer","ttl_days":7}` | `201 {"item": invite}` | Admin for viewer invitations, owner for admin invitations |
| `POST /api/v1/admin/invites/revoke` | `{"code":"…"}` | `{"revoked":true}` | Admin for viewer invitations, owner for admin invitations |

A principal contains `chat_id`, `role`, `username`, `first_name`, and `auth_mode` (`static_owner`, `static_viewer`, or `dynamic`). An invite contains `code`, `role`, `created_by_chat_id`, `max_uses`, `used_count`, `expires_at`, `revoked_at`, and `created_at`. New invites have one use. TTL defaults to seven days and accepts 1–30 days. Errors contain `error`, with `code` for role and state errors. Role changes, chat revocations, and invite changes are recorded with the acting chat ID.

## Query and browse API

| Method and path | Request | Success response |
| --- | --- | --- |
| `GET /api/v1/people/{id}` | Numeric ID from the people list | `{"item": person}` |
| `POST /api/v1/interpret` | `{"text":"show me 3 beach photos from 2021"}` | `{"item":{"action":"images","query":"beach 2021","count":3,"needs_clarification":false}}` |
| `GET /api/v1/image` | URL-encoded `?path=<indexed-image-path>` | Original image bytes, up to 32 MiB. Larger originals return 413. |
| `GET /api/v1/browse` | Chat token | Active browse batch |
| `POST /api/v1/browse` | Chat token and `{"action":"search","q":"beach 2021","count":3}` | Updated browse batch |
| `GET /api/v1/searches` | Chat token, optional `pinned=true`, `limit`, and `offset` | `{"items": [search]}` |
| `PATCH /api/v1/searches/{id}` | Chat token and `{"pinned":true}` | `{"item": search}` |

A person detail has `id`, `display_name`, `aliases`, and `folder_paths`. Browse batches have `items`, `scope`, `q`, `count`, `folders`, `years`, and `can_go_back`. Each image result includes its indexed path, title, year, folder, and match reason. Stats also expose a single-object `item` envelope alongside their original top-level fields. List endpoints return an `items` array.

Browse actions are `search`, `random`, `more`, `open_folder`, `open_year`, `same_folder`, `same_year`, `related`, and `back`. `q` is optional for `search` and `random`. An optional `count` accepts 1–50. When a batch spans several folders or years, supply `folder` and/or `year` to select the context for `same_folder`, `same_year`, or `related`. A missing context returns 409. Use `open_folder` with `folder` or `open_year` with `year` to start a fresh batch in that context. Exhausted continuations return an empty `items` array and keep the last available batch. Sessions persist in SQLite per chat and are independent of Telegram browse history. Recent and pinned searches are shared across API and Telegram for the same chat. A search entry contains `id`, `kind`, `query`, `count`, `searched_at`, and `pinned`.

Admins and owners can curate people with these routes. Each successful write returns the updated person as `{"item": person}`.

| Method and path | Data |
| --- | --- |
| `POST /api/v1/admin/people` | `{"display_name":"Ana"}` |
| `PATCH /api/v1/admin/people/{id}` | `{"display_name":"Anita"}` |
| `POST /api/v1/admin/people/{id}/aliases` | `{"alias":"Anni"}` |
| `PATCH /api/v1/admin/people/{id}/aliases` | `{"alias":"Anni","replacement":"Anita"}` |
| `DELETE /api/v1/admin/people/{id}/aliases?alias=Anni` | Admin only, idempotent removal |
| `POST /api/v1/admin/people/{id}/folders` | `{"path":"2021/2021-08-15_city_trip"}` |
| `DELETE /api/v1/admin/people/{id}/folders` | URL-encoded `?path=<folder-path>` |

## Manual photo tagging API

| Method and path | Request | Access |
| --- | --- | --- |
| `GET /api/v1/photo-tags` | Repeat the URL-encoded `path` parameter for 1–50 indexed photos | Existing album curators |
| `PATCH /api/v1/photo-tags` | Photo identities and a shared set of changes | Existing album curators |
| `GET /api/v1/confirmed-images` | `person` (name or alias) or `person_id`, and/or `tag` (exact manual photo tag), plus optional `year` (effective album year), `limit` and `offset` | Search readers and active family sessions |
| `GET /api/v1/visual-tags` | Optional `name`, `limit` and `offset`. Returns automatic Spanish labels with photo counts. | Authenticated readers and family sessions with visual search enabled |
| `GET /api/v1/visual-images` | One exact `tag`, optional `limit` and `offset`. | Same as visual tags |

The tagging routes return `{"items": [...]}` in selection order. Each item has `path`, `identity`, `people` entries with `person_id` and `origin`, and `manual_tags` entries with `tag` and `origin`. Use existing person IDs from `GET /api/v1/album-review/people`. Use each `path` from the gallery and copy its `identity` from the tagging response when saving.

```json
{
  "photos": [
    {"path": "2024/2024-03-16_picnic/synthetic.jpg", "identity": "0123456789abcdef0123456789abcdef"}
  ],
  "add_people": [7],
  "remove_people": [],
  "manual_add": ["family"],
  "manual_remove": []
}
```

Edits apply atomically to the selection and can be retried. The existing 16 KiB request body limit returns 413 for larger payloads. Clients can split long selections into smaller requests, each saved atomically. A missing or changed photo during a save returns 409 so the client can reload the selection. Tags follow the album tagging rule of one word up to 40 letters. Actual additions and removals use the existing audit log with manual origin and the acting chat or family session. Ordinary readers can search. Reading or editing the tagging selection requires curation permission. Family-session writes use the same-origin JSON request used by album curation.

Confirmed image search returns `{"items": [...], "next_offset": ...}` for explicit photo links or manual photo tags, with a default page size of 30 and a maximum of 50. A missing person or tag gives an empty result. The `tag` parameter uses the same one-word rule and normalization as manual photo tagging. Album and indexed tags are outside this filter. Existing person searches in `/api/v1/folders` and `/api/v1/images` still use album links and their existing text matching. Manual photo tags can also match image keywords in `/api/v1/images`.

An indexed photo keeps its identity and decisions across scans while its path, configured root, size and modification time stay the same. If the archive listing omits size or modification time, the index retains the last known values for identity checks. A conflicting comparable value, removal, or a root change clears its active decisions. A replacement with identical observed metadata shares the previous identity. Curation and search use SQLite metadata, and indexing opens no originals for this feature.

Run the synthetic regression suite with `python -m unittest tests.test_photo_tags -v`.

Combine `person=Ana&tag=romeria` to require both confirmed evidence and the manual tag on the same photo. A person linked only to the album does not satisfy this query.

Set `ENRICHMENT_SEARCH=true` to make local model suggestions available to family clients. Tag catalogues then include `visual_tags: true`. Both visual endpoints return `items` and `next_offset` (20 by default, up to 50). For example, `/api/v1/visual-tags?name=rio` finds `río`, and `/api/v1/visual-images?tag=rio` returns its photos. Only labels from the current classifier on matching file revisions are included. Deferred photos, captions, OCR and confirmed people stay out of these results. The guest viewer has no search routes.

## Private owner dashboard and guest links

Keep machine-specific settings in `.env.local` with mode `0600`. The process environment wins over this file, then `.env`. Bind the private API to `127.0.0.1`. For Tailscale Serve, set `API_TRUST_LOCAL_PROXY=true`, `OWNER_PRIVATE_ORIGIN` to the private HTTPS origin, `OWNER_VPN_LOGIN` to the owner's Tailscale login and optionally `OWNER_VPN_IPS` to the phone's comma-separated Tailscale addresses. These checks rely on Serve replacing external identity and forwarding headers. They apply to API credentials on the private listener. The family-only listener rejects them.

Run `python scripts/run_guest.py --check` after the private API has migrated SQLite. Start `python scripts/run_guest.py` behind a **different** HTTPS origin that preserves Host and sends `X-Forwarded-Proto: https`. With Tailscale you can keep Serve on 443 and use `tailscale funnel --bg --https=8443 http://127.0.0.1:8790` for the guest viewer only, after enabling Funnel for that node. Set `PUBLIC_SHARE_ORIGIN` to its provider-issued HTTPS address including the port. No domain purchase is needed. Stop just this route with `tailscale funnel --https=8443 off`. `GET /api/v1/guest/status` checks routing without a key. The viewer reads only the granted album, serving re-encoded JPEGs up to 1920 pixels without camera metadata. It has no family, original-file or management routes.

Use an owner chat token or set `OWNER_MOBILE_TOKEN` in the server's untracked `.env.local`, then restart the private API. Generate a separate random value with `python -c 'import secrets; print(secrets.token_urlsafe(32))'`. The mobile token requires `API_TOKEN` or `API_CHAT_TOKENS` to protect the archive. It needs no Telegram account and only authorizes the following operations. The family-only listener rejects token authentication.

- `GET /api/v1/owner/dashboard` returns `item` with `health`, `indexed_at`, `sync_status`, `thumbnails`, `photo_count`, `album_count`, `public_origin`, `private_enrollment`, `grants`, `access` and `shares`. Devices registered under a named grant include `grant_id` and `grant_label`.
- `POST /api/v1/owner/grants` with `{"label":"Ana","max_devices":3}` returns a named grant and its code once. It requires the private HTTPS origin set in `OWNER_PRIVATE_ORIGIN`. Send `{"version":2,"server":"https://family.example.org","grant":"…"}` privately. The grant allows 1–10 total registrations within 24 hours. Each device posts `{"code":"…","device_label":"Tablet"}` to `/api/v1/family/session` with the same `Origin` and gets its own renewable 90-day session. The family-only listener rejects named grants and their sessions.
- `DELETE /api/v1/owner/access/{id}` revokes one device and closes enrollment for its grant. Other devices remain active. `DELETE /api/v1/owner/grants/{id}` revokes every session under that grant.
- `GET /api/v1/owner/activity?limit=50` lists recent events, newest first. Pass `next_before` as `before` for the next page. This owner-only history keeps up to 1,000 rows per group and aggregates previews per minute. High load may suppress reads and denials. A separate digest lookup can attribute retired credentials for up to seven days.
- To manage places use `GET /api/v1/owner/places`, `POST /api/v1/owner/places` with `name`, `latitude` and `longitude`, or `PATCH /api/v1/owner/places/{id}` with both coordinates. Two `null` coordinates clear the pin. `POST /api/v1/owner/album-place` with `path` and `place_id` links an album, or unlinks it if `place_id` is `null`. Only enter confirmed coordinates.
- `GET /api/v1/owner/albums?name=playa&offset=0` finds matching titles and indexed paths, 20 per page. Continue with `next_offset`. The mobile owner may also request an incremental scan with `POST /api/v1/sync/runs`.
- `POST /api/v1/owner/invitations` with `{"label":"Ana's phone"}` returns `201` with `item.id`, `item.code` and `item.expires_at`. The code works once for 15 minutes. `DELETE /api/v1/owner/access/{id}` withdraws an invitation or revokes the paired device.
- `POST /api/v1/album-shares` with `{"path":"2021/trip","recipient":"Ana","ttl_days":7,"public":true,"link_version":2}` creates a guest link. Use an exact indexed path, a printable label of 1–80 characters and 1–90 whole days. Mobile owners must send all five fields. Upgrade Android to 0.5.0 before creating links. Configure `PUBLIC_SHARE_ORIGIN` and the separate guest viewer before issuing public links.
- The `201` response includes `item.url` (`/share/#{secret}` for guests or `/share/private/#{secret}` on the private network). Send guests `item.public_url` (`https://guest.example.org/share/#{secret}`). The browser removes the fragment and sends the secret in `X-Chromantis-Share` without cookies. Anyone who receives a copy may use it until expiry or revocation. The recipient label is private and cannot verify identity.
- Private links can open originals with metadata and have `public_url: null`. `GET /api/v1/album-shares` and dashboard `shares` list the issuing owner's active links with `id`, `path`, `title`, `recipient`, `public`, `created_at`, `expires_at` and `last_seen_at`. The mobile owner manages its own links separately from each chat owner. `DELETE /api/v1/album-shares/{id}` revokes one link.

Lists never repeat codes or secret URLs. Last use is approximate, in 15-minute intervals, and can be null or delayed while SQLite is busy. Guest activity never extends a link.

## Album review, sharing, and maintenance

| Method and path | Purpose |
| --- | --- |
| `GET /api/v1/album-review` | Next pending album by `after` ID or a specific indexed `path` |
| `GET /api/v1/album-review/people` | People directory for curators, including aliases |
| `GET /api/v1/album-review/photos` | Up to three indexed photos for an exact album path |
| `POST /api/v1/album-review` | Save album changes against its current revision |
| `GET/POST /api/v1/album-review/batch` | Review repeated suggestions and save up to 50 decisions atomically |
| `GET/POST /api/v1/album-shares` | List or create grants as owner |
| `DELETE /api/v1/album-shares/{id}` | Revoke a grant as owner |
| `GET /api/v1/shared` | Supply a private grant in `X-Chromantis-Share`. Use the same header with `/api/v1/shared/image?id=…` or `/api/v1/shared/thumbnail?id=…` and the `identity` returned by the album. |
| `GET /api/v1/sync/runs?limit=10` | Recent index runs and item counts |
| `POST /api/v1/sync/runs` | Start a background incremental scan as owner |
| `GET /api/v1/archive-status` | Latest successful index and thumbnail status. `sync_failure` is `empty_archive` when the last scan failed because the listing was empty, or `null` otherwise. |
| `GET /api/v1/image-dates?path=<indexed-image-path>` | Distinct album, camera, and file dates |

Start a scan with an empty request body or `{}` and an owner token. A `202` response returns the new run ID in `item.id`. Read its status in the run history. An active scan returns `409`. The source and index location come from the server configuration.

`GET /api/v1/folders` accepts `sort=timeline`, `place`, `date_from`, and `date_to` alongside the usual `q`, `offset`, and `limit`. Date bounds are inclusive. Use `month_day=06-30` to match dated albums on that month and day across years. The filter uses the effective album date and retains `event_date_source`. Undated albums are excluded. `POST /api/v1/refine` takes `{"q":"beach","text":"before 2020"}` and returns a refined query or choices when the request is ambiguous.

Use `name` for a literal substring of the display or indexed album title. It ignores case, accents, and differences between spaces, hyphens and underscores. The filter applies before pagination, composes with the year in `q`, and the response echoes `name`.

For alphabetical order across pages, pass `sort=name`. Titles are compared without case, accents, or a leading full date shown separately in Android. For newest albums first, use `sort=timeline` with the effective album date. Both use the indexed path to break ties and echo the requested `sort`.

For a combined Spanish request, set `q` to `fotos de la playa con Ana antes de 2020`. The year is exclusive, and the person must be linked to the album. Use the original `q` for refinements. An unknown name or alias returns 400 with `code: person`. Person lists such as `Ana y Luis` or `Ana, Luis` resolve all names or reject the request with `code: person`; all resolved people must have album links. A complete saved alias takes precedence over separators. The same syntax works in a `with`/`con` refinement.

Add `filters=1` to `GET /api/v1/folders` to receive `filters.q` (the query for follow-ups), `filters.text` (search text) and `filters.active`. Each active filter reports its `kind`, `label`, and the next `q` to use if removed (`without`). This lists the explicit refinements and the person and year from a combined request.

Owner collections use `GET/POST /api/v1/collections`, `GET/DELETE /api/v1/collections/{id}`, `POST /api/v1/collections/{id}/entries`, and `DELETE /api/v1/collections/{id}/entries/{entry-id}`. Creation accepts a `name` and optional `entry`. Each entry contains `kind` (`folder` or `image`) and its exact indexed `path`.

Rename a collection with `PATCH /api/v1/collections/{id}` and a `name` field. The collection ID and entries stay the same. Names must be unique for that owner after case and accent normalization.

To save a selection in one request, send an `entries` array of 1–30 objects when creating a collection or adding entries. Use either the batch or the single-entry format. If any entry is invalid, the entire request is rolled back. Adding the same indexed item again leaves its existing entry in place.

Send `POST /api/v1/photo-export` with a JSON body such as `{"paths":["indexed/photo.jpg"]}` to download a ZIP of selected originals. Use the same credentials as for originals, or a same-origin family session. The server deduplicates paths, accepts up to 20 entries and caps original data at 16 MiB. It serves one export at a time, with no disk staging. Oversized selections return 413. Missing files and archive failures return an error instead of a partial ZIP.

Add `"format":"multipart"` to a paths request to receive the originals as repeated `photo` file parts in a `multipart/form-data` response. Parts follow the deduplicated path order. The caller can recover filenames from those paths. The same access checks, size limits and all-or-error behavior apply.

To export a whole album, send an `album` string containing its indexed path instead of `paths`. The usual 20-photo and 16 MiB limits still apply. After explicit confirmation, send the same request with `"large":true` for up to 100 indexed photos, 64 MiB of originals in total, and 16 MiB per photo. The server stages one temporary ZIP using its system temporary directory, streams the completed ZIP, and closes the temporary file on success or failure. Allow space for the original bytes plus ZIP overhead. Browser cancellation ends the request, and the server may finish bounded staging before detecting the disconnect.
