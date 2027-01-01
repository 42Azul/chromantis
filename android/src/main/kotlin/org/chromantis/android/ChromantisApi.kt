package org.chromantis.android

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.util.LruCache
import androidx.exifinterface.media.ExifInterface
import java.io.IOException
import java.io.InputStream
import java.net.URI
import java.net.URLEncoder
import java.util.Locale
import javax.net.ssl.HttpsURLConnection
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject

internal class AnniversaryUnsupported : IOException()

internal class FolderNameUnsupported : IOException()

internal class FolderOrderUnsupported : IOException()

internal class PlaceDirectoryUnsupported : IOException()

internal class GuestOffline : IOException()

internal enum class FamilyAddressStatus {
    READY,
    UNPROTECTED,
    UNEXPECTED,
}

internal data class Entry(
    val title: String,
    val path: String,
    val albumCount: Int? = null,
    val identity: String? = null,
    val eventDate: String? = null,
    val dateSource: String? = null,
    val coverPath: String? = null,
    val albumTitle: String? = null,
    val albumPath: String? = null,
    val matchSources: Set<String> = emptySet(),
    val place: String? = null,
)

internal data class EntryPage(
    val entries: List<Entry>,
    val nextOffset: Int? = null,
    val hasThumbnails: Boolean = false,
    val searchFilters: AlbumSearchFilters? = null,
)

internal data class Person(val id: Long, val name: String, val aliases: List<String>)

internal data class PlaceEntry(
    val name: String,
    val placeId: Long?,
    val albumCount: Int,
    val photoCount: Int,
    val coverPath: String,
    val firstYear: Int,
    val lastYear: Int,
)

internal data class PlacePage(val items: List<PlaceEntry>, val nextOffset: Int?)

internal data class TaggedPhoto(
    val path: String,
    val identity: String,
    val people: Set<Long>,
    val tags: Set<String>,
)

internal data class AlbumSearchFilters(val text: String, val active: List<AlbumFilter>)

internal data class AlbumFilter(val kind: String, val label: String, val without: String)

internal data class AlbumRefinement(val query: String?, val choices: List<Entry>)

internal data class Suggestion(
    val key: String,
    val label: String,
    val evidence: String,
    val state: String,
    val tag: String?,
)

internal data class ReviewAlbum(
    val id: Long,
    val path: String,
    val revision: Long,
    val title: String,
    val date: String?,
    val people: Set<Long>,
    val suggestions: List<Suggestion>,
)

internal class ChromantisApi(
    address: String,
    val secret: String? = null,
    private val adminToken: String? = null,
) {
    val origin = parseOrigin(address)
    private val thumbnailRequests = Semaphore(2)
    private val viewerRequests = Semaphore(1)
    private val thumbnails =
        object : LruCache<Pair<String, String?>, Bitmap>(4 * 1024 * 1024) {
            override fun sizeOf(key: Pair<String, String?>, value: Bitmap) =
                value.allocationByteCount
        }

    suspend fun signIn(code: String, deviceLabel: String? = null): ChromantisApi =
        withContext(Dispatchers.IO) {
            check(secret == null && adminToken == null)
            val body = JSONObject().put("code", code)
            deviceLabel?.let {
                require(validAccessLabel(it))
                body.put("device_label", it.trim())
            }
            request("POST", "/family/session", body) { connection ->
                val session =
                    connection.headerFields.entries
                        .asSequence()
                        .filter { "Set-Cookie".equals(it.key, ignoreCase = true) }
                        .flatMap { it.value.asSequence() }
                        .mapNotNull { sessionCookie.find(it)?.groupValues?.get(1) }
                        .firstOrNull() ?: throw IOException("Missing family session cookie.")
                ChromantisApi(origin, session)
            }
        }

    suspend fun checkFamilyAddress(): FamilyAddressStatus =
        withContext(Dispatchers.IO) {
            check(secret == null && adminToken == null)
            val health = request("GET", "/health") { it.readBytes(256).decodeToString() }
            if (!health.matchesField("status", "ok"))
                return@withContext FamilyAddressStatus.UNEXPECTED
            val access =
                request("GET", "/archive-status", allowedStatus = 401) { connection ->
                    when {
                        connection.responseCode == 200 -> FamilyAddressStatus.UNPROTECTED
                        connection.matchesError("Unauthorized") -> FamilyAddressStatus.READY
                        else -> FamilyAddressStatus.UNEXPECTED
                    }
                }
            if (access != FamilyAddressStatus.READY) return@withContext access

            // An empty request checks routing and Origin without redeeming any invitation.
            request("POST", "/family/session", JSONObject(), allowedStatus = 401) { connection ->
                if (
                    connection.responseCode == 401 &&
                        connection.matchesError(
                            "El código es incorrecto, ya se usó o ha caducado.",
                            "La invitación de un solo uso no es válida, se usó o caducó.",
                        )
                )
                    FamilyAddressStatus.READY
                else FamilyAddressStatus.UNEXPECTED
            }
        }

    suspend fun signOut() {
        try {
            withContext(Dispatchers.IO) { request("DELETE", "/family/session") { Unit } }
        } finally {
            thumbnails.evictAll()
        }
    }

    suspend fun administrativeClient(token: String): ChromantisApi {
        val client = ChromantisApi(origin, adminToken = token.trim())
        val role = client.json("/auth/me").getJSONObject("item").getString("role")
        if (role != "owner" && role != "admin") throw HttpFailure(403)
        return client
    }

    suspend fun ownerClient(token: String): ChromantisApi {
        val client = privateOwner(origin, token.trim())
        val role = client.json("/auth/me").getJSONObject("item").getString("role")
        if (role != "owner") throw HttpFailure(403)
        return client
    }

    suspend fun ownerDashboard(): OwnerDashboard {
        check(adminToken != null && secret == null)
        return decodeDashboard(json("/owner/dashboard").getJSONObject("item"))
    }

    suspend fun ownerAlbums(name: String, offset: Int): EntryPage {
        check(adminToken != null && secret == null)
        val result = json("/owner/albums?name=${encode(name.trim())}&offset=$offset")
        val albums =
            result.getJSONArray("items").mapObjects {
                Entry(it.getString("title"), it.getString("path"))
            }
        return EntryPage(albums, result.optInt("next_offset", -1).takeIf { it > offset })
    }

    suspend fun inviteDevice(label: String, familyAddress: String): OwnerDelivery {
        val server = parseOrigin(familyAddress)
        if (ChromantisApi(server).checkFamilyAddress() != FamilyAddressStatus.READY)
            throw IllegalArgumentException("Invalid family route.")
        val item = ownerWrite("POST", "/owner/invitations", JSONObject().put("label", label.trim()))
        return pairingDelivery(server, item.getJSONObject("item"), label.trim())
    }

    suspend fun createLibraryGrant(label: String, maxDevices: Int): OwnerDelivery {
        require(validAccessLabel(label) && maxDevices in 1..10)
        val body = JSONObject().put("label", label.trim()).put("max_devices", maxDevices)
        val item = ownerWrite("POST", "/owner/grants", body).getJSONObject("item")
        return libraryDelivery(origin, item)
    }

    suspend fun revokeLibraryGrant(id: Long) {
        require(id > 0)
        check(ownerWrite("DELETE", "/owner/grants/$id").getBoolean("deleted"))
    }

    suspend fun ownerActivity(before: Long? = null): OwnerActivityPage {
        check(adminToken != null && secret == null)
        require(before == null || before > 0)
        val route = if (before == null) "/owner/activity" else "/owner/activity?before=$before"
        return decodeOwnerActivity(json(route))
    }

    suspend fun shareAlbum(
        album: Entry,
        label: String,
        days: Int,
        publicOrigin: String?,
    ): OwnerDelivery {
        // Check the configured guest route without sending owner credentials, paths or names.
        if (publicOrigin != null) {
            val status = attempt { ChromantisApi(publicOrigin).json("/guest/status") }.getOrNull()
            if (status?.optString("service") != "chromantis-guest") throw GuestOffline()
        }
        val body =
            JSONObject()
                .put("path", album.path)
                .put("recipient", label.trim())
                .put("ttl_days", days)
                .put("public", publicOrigin != null)
                .put("link_version", 2)
        val item = ownerWrite("POST", "/album-shares", body).getJSONObject("item")
        return albumDelivery(origin, publicOrigin, item)
    }

    suspend fun revokeAccess(grant: OwnerGrant) {
        require(grant.id > 0)
        val route = if (grant.kind == GrantKind.ALBUM) "/album-shares" else "/owner/access"
        ownerWrite("DELETE", "$route/${grant.id}")
    }

    private suspend fun ownerWrite(
        method: String,
        route: String,
        body: JSONObject? = null,
    ): JSONObject =
        withContext(Dispatchers.IO) {
            check(adminToken != null && secret == null)
            request(method, route, body) { JSONObject(it.readBytes(1 shl 16).decodeToString()) }
        }

    suspend fun startIndexScan(): Long =
        withContext(Dispatchers.IO) {
            request("POST", "/sync/runs") { connection ->
                JSONObject(connection.inputStream.bufferedReader().use { it.readText() })
                    .getJSONObject("item")
                    .getLong("id")
            }
        }

    suspend fun addAlias(id: String, alias: String) {
        withContext(Dispatchers.IO) {
            request(
                "POST",
                "/admin/people/${encode(id)}/aliases",
                JSONObject().put("alias", alias.trim()),
            ) {
                Unit
            }
        }
    }

    suspend fun correctAlias(id: String, alias: String, replacement: String) {
        withContext(Dispatchers.IO) {
            request(
                "PATCH",
                "/admin/people/${encode(id)}/aliases",
                JSONObject().put("alias", alias).put("replacement", replacement.trim()),
            ) {
                Unit
            }
        }
    }

    suspend fun removeAlias(id: String, alias: String) {
        withContext(Dispatchers.IO) {
            request("DELETE", "/admin/people/${encode(id)}/aliases?alias=${encode(alias)}") { Unit }
        }
    }

    suspend fun years() =
        EntryPage(json("/years?covers=1").getJSONArray("items").mapObjects(::yearEntry))

    suspend fun places(name: String, offset: Int): PlacePage {
        val response =
            try {
                json("/album-places?name=${encode(name)}&limit=$pageSize&offset=$offset")
            } catch (failure: HttpFailure) {
                if (failure.status in setOf(403, 404)) throw PlaceDirectoryUnsupported()
                throw failure
            }
        return PlacePage(
            response.getJSONArray("items").mapObjects {
                PlaceEntry(
                    it.getString("name"),
                    if (it.isNull("place_id")) null else it.getLong("place_id"),
                    it.getInt("album_count"),
                    it.getInt("photo_count"),
                    it.getString("cover_path"),
                    it.getInt("first_year"),
                    it.getInt("last_year"),
                )
            },
            response.optInt("next_offset", -1).takeIf { it > offset },
        )
    }

    fun canManagePlaces(familyApi: ChromantisApi?): Boolean =
        !adminToken.isNullOrBlank() &&
            secret == null &&
            familyApi?.secret != null &&
            familyApi.adminToken == null &&
            origin == familyApi.origin

    suspend fun mapPlaces(): List<RegisteredPlace> {
        check(secret != null && adminToken == null)
        return registeredPlaces("/places")
    }

    suspend fun ownerPlaces(familyApi: ChromantisApi): List<RegisteredPlace> {
        check(canManagePlaces(familyApi))
        return registeredPlaces("/owner/places")
    }

    suspend fun createPlace(familyApi: ChromantisApi, name: String, pin: PlacePin?) {
        check(canManagePlaces(familyApi))
        ownerWrite("POST", "/owner/places", pinBody(pin).put("name", name))
            .getJSONObject("item")
            .getLong("id")
    }

    suspend fun updatePlacePin(familyApi: ChromantisApi, id: Long, pin: PlacePin?) {
        check(canManagePlaces(familyApi))
        require(id > 0)
        val response = ownerWrite("PATCH", "/owner/places/$id", pinBody(pin))
        if (!response.optBoolean("ok")) throw IOException("Missing place update confirmation.")
    }

    suspend fun setAlbumPlace(familyApi: ChromantisApi, path: String, id: Long?) {
        check(canManagePlaces(familyApi))
        require(path.isNotBlank() && (id == null || id > 0))
        val body = JSONObject().put("path", path).put("place_id", id ?: JSONObject.NULL)
        val response = ownerWrite("POST", "/owner/album-place", body)
        if (!response.optBoolean("ok")) throw IOException("Missing album place confirmation.")
    }

    private fun pinBody(pin: PlacePin?): JSONObject {
        require(pin == null || pin.isValid)
        return JSONObject()
            .put("latitude", pin?.latitude ?: JSONObject.NULL)
            .put("longitude", pin?.longitude ?: JSONObject.NULL)
    }

    private suspend fun registeredPlaces(route: String): List<RegisteredPlace> {
        val places = mutableListOf<RegisteredPlace>()
        var after = 0L
        do {
            val cursor = if (after == 0L) "" else "&after=$after"
            val result = json("$route?limit=100$cursor")
            val page =
                result.getJSONArray("items").mapObjects { item ->
                    val latitude = item.optDouble("latitude")
                    val longitude = item.optDouble("longitude")
                    val pin = PlacePin(latitude, longitude).takeIf { it.isValid }
                    RegisteredPlace(
                        item.getLong("id"),
                        item.getString("name"),
                        pin,
                        item.getInt("album_count"),
                    )
                }
            if (
                page.zipWithNext().any { (first, second) -> first.id >= second.id } ||
                    page.firstOrNull()?.let { it.id <= after } == true
            ) {
                throw IOException("Invalid place page order.")
            }
            places.addAll(page)
            if (result.isNull("next_after")) break
            val next = result.getLong("next_after")
            if (next != page.lastOrNull()?.id) throw IOException("Invalid place cursor.")
            after = next
        } while (true)
        return places
    }

    suspend fun refineAlbums(query: String, text: String, tag: String? = null): AlbumRefinement =
        withContext(Dispatchers.IO) {
            val body = JSONObject().put("q", query).put("text", text).put("tag", tag)
            request("POST", "/refine", body) {
                albumRefinement(JSONObject(it.readBytes(1 shl 20).decodeToString()))
            }
        }

    suspend fun albums(
        query: String,
        offset: Int,
        includeFilters: Boolean = false,
        tag: String = "",
        monthDay: String? = null,
        name: String = "",
        order: String = "",
        placeId: Long? = null,
        placeLabel: String? = null,
    ): EntryPage {
        require(placeId == null || placeLabel == null)
        val filters = if (includeFilters) "&filters=1" else ""
        val tagFilter = if (tag.isBlank()) "" else "&tag=${encode(tag)}"
        val nameFilter = if (name.isBlank()) "" else "&name=${encode(name)}"
        val sort = if (order.isEmpty()) "" else "&sort=${encode(order)}"
        val showDate = monthDay != null || order == "timeline"
        val anniversary = monthDay?.let { "&sort=timeline&month_day=${encode(it)}" }.orEmpty()
        val place =
            when {
                placeId != null -> "&place_id=$placeId"
                placeLabel != null -> "&place_label=${encode(placeLabel)}"
                else -> ""
            }
        val response =
            json(
                "/folders?q=${encode(query)}&limit=${pageSize + 1}&offset=$offset$filters$tagFilter$anniversary$nameFilter$sort$place"
            )
        if (monthDay != null && response.optionalString("month_day") != monthDay)
            throw AnniversaryUnsupported()
        if (nameFilter.isNotEmpty() && response.optionalString("name") != name)
            throw FolderNameUnsupported()
        if (order.isNotEmpty() && response.optionalString("sort") != order)
            throw FolderOrderUnsupported()
        if (
            placeId != null && response.optLong("place_id", -1L) != placeId ||
                placeLabel != null && response.optionalString("place_label") != placeLabel
        )
            throw PlaceDirectoryUnsupported()
        val entries =
            response.getJSONArray("items").mapObjects {
                Entry(
                    it.getString("title"),
                    it.getString("path"),
                    eventDate = it.optionalString("event_date"),
                    dateSource = if (showDate) it.optionalString("event_date_source") else null,
                    place = it.optionalString("place"),
                )
            }
        return EntryPage(
            entries.take(pageSize),
            (offset + pageSize).takeIf { entries.size > pageSize },
            searchFilters = albumSearchFilters(response),
        )
    }

    suspend fun tagCatalog(source: TagSource, name: String, offset: Int): TagCatalogPage {
        return decodeTagCatalog(
            json("${source.route}?name=${encode(name.trim())}&limit=$pageSize&offset=$offset")
        )
    }

    suspend fun albumTags(path: String): List<String> {
        val query = encode("album:" + JSONObject.quote(path))
        val items = json("/folders?q=$query&limit=1").getJSONArray("items")
        val item = items.optJSONObject(0) ?: return emptyList()
        if (item.optString("path") != path) return emptyList()
        val tags = item.optJSONArray("tags") ?: return emptyList()
        return (0 until tags.length()).map(tags::getString)
    }

    suspend fun taggedPhotos(tag: String, offset: Int, year: Int? = null): EntryPage =
        imagePage("/confirmed-images?tag=${encode(tag)}${photoYearParameter(year)}", offset)

    suspend fun visualPhotos(tag: String, offset: Int): EntryPage =
        imagePage("/visual-images?tag=${encode(tag)}", offset)

    suspend fun searchPhotos(query: String, offset: Int): EntryPage =
        imagePage("/photo-search?q=${encode(query)}", offset)

    suspend fun photos(path: String, offset: Int): EntryPage {
        return imagePage("/album-images?path=${encode(path)}", offset)
    }

    suspend fun confirmedPhotos(
        person: String,
        offset: Int,
        tag: String = "",
        year: Int? = null,
    ): EntryPage {
        val filter = if (tag.isBlank()) "" else "&tag=${encode(tag.trim())}"
        return imagePage(
            "/confirmed-images?person=${encode(person)}$filter${photoYearParameter(year)}",
            offset,
        )
    }

    private fun photoYearParameter(year: Int?): String = if (year == null) "" else "&year=$year"

    private suspend fun imagePage(route: String, offset: Int): EntryPage {
        val response = json("$route&limit=$pageSize&offset=$offset")
        return EntryPage(
            response.getJSONArray("items").mapObjects(::photoEntry),
            if (response.isNull("next_offset")) null else response.getInt("next_offset"),
            thumbnailsEnabled(),
            searchFilters = albumSearchFilters(response),
        )
    }

    suspend fun review(path: String?, after: Long): ReviewAlbum? {
        val query = if (path == null) "after=$after" else "path=${encode(path)}"
        val item = json("/album-review?$query").optJSONObject("item") ?: return null
        val suggestions = item.getJSONObject("suggestions")
        return ReviewAlbum(
            item.getLong("id"),
            item.getString("path"),
            item.getLong("revision"),
            item.getString("title"),
            albumDate(item),
            item.getJSONArray("person_ids").let { ids ->
                (0 until ids.length()).map(ids::getLong).toSet()
            },
            suggestions
                .keys()
                .asSequence()
                .sorted()
                .map { key ->
                    val suggestion = suggestions.getJSONObject(key)
                    Suggestion(
                        key,
                        suggestion.getString("label"),
                        suggestion.getString("evidence"),
                        suggestion.getString("state"),
                        suggestion.optionalString("tag"),
                    )
                }
                .toList(),
        )
    }

    suspend fun peoplePage(name: String, offset: Int): EntryPage {
        val response = json("/people?name=${encode(name.trim())}&limit=$pageSize&offset=$offset")
        return EntryPage(
            response.getJSONArray("items").mapObjects {
                val displayName = it.getString("display_name")
                Entry(displayName, displayName, identity = it.getLong("id").toString())
            },
            if (response.isNull("next_offset")) null else response.getInt("next_offset"),
        )
    }

    suspend fun personAliases(id: String): List<String> {
        val response = json("/album-review/people/${encode(id)}")
        val aliases = response.getJSONObject("item").getJSONArray("aliases")
        return (0 until aliases.length()).map(aliases::getString)
    }

    suspend fun people() =
        json("/album-review/people").getJSONArray("items").mapObjects {
            Person(
                it.getLong("id"),
                it.getString("display_name"),
                it.getJSONArray("aliases").let { aliases ->
                    (0 until aliases.length()).map(aliases::getString)
                },
            )
        }

    suspend fun reviewPhotos(path: String) =
        EntryPage(
            json("/album-review/photos?path=${encode(path)}")
                .getJSONArray("items")
                .mapObjects(::photoEntry),
            hasThumbnails = thumbnailsEnabled(),
        )

    suspend fun photoTags(paths: List<String>): List<TaggedPhoto> {
        val query = paths.joinToString("&") { "path=${encode(it)}" }
        return json("/photo-tags?$query").getJSONArray("items").mapObjects(::taggedPhoto)
    }

    suspend fun savePhotoTags(
        photos: List<TaggedPhoto>,
        person: Long?,
        tag: String,
        remove: Boolean,
    ) =
        withContext(Dispatchers.IO) {
            request("PATCH", "/photo-tags", photoTagEdit(photos, person, tag, remove)) { Unit }
        }

    suspend fun saveReview(
        album: ReviewAlbum,
        selectedPeople: Set<Long>,
        newPerson: String,
        decisions: Map<String, String?>,
    ) =
        withContext(Dispatchers.IO) {
            val changes = JSONObject()
            decisions.forEach { (key, value) -> changes.put(key, value ?: JSONObject.NULL) }
            val body =
                JSONObject()
                    .put("id", album.id)
                    .put("revision", album.revision)
                    .put("path", album.path)
                    .put("add_people", JSONArray((selectedPeople - album.people).sorted()))
                    .put("remove_people", JSONArray((album.people - selectedPeople).sorted()))
                    .put("decisions", changes)
            if (newPerson.isNotBlank()) body.put("new_person", newPerson.trim())
            request("POST", "/album-review", body) { Unit }
        }

    suspend fun thumbnail(path: String, identity: String? = null): Bitmap =
        thumbnailRequests.withPermit {
            val key = path to identity
            if (identity == null) photo(path, preview = true)
            else thumbnails.get(key) ?: photo(path, preview = true).also { thumbnails.put(key, it) }
        }

    suspend fun albumCover(path: String): Bitmap? {
        try {
            return thumbnailRequests.withPermit { readPhoto("/album-cover", path, preview = true) }
        } catch (error: HttpFailure) {
            if (error.status !in setOf(403, 404)) throw error
        }
        val page = photos(path, 0)
        if (!page.hasThumbnails) return null
        return page.entries.firstOrNull()?.let { thumbnail(it.path, it.identity) }
    }

    fun cachedThumbnail(entry: Entry): Bitmap? =
        entry.identity?.let { thumbnails.get(entry.path to it) }

    suspend fun photo(path: String, preview: Boolean = false): Bitmap =
        if (preview) readPhoto("/thumbnail", path, true)
        else viewerRequests.withPermit { readPhoto("/image", path, false) }

    suspend fun originalBytes(path: String, limit: Int = 32 shl 20): ByteArray =
        withContext(Dispatchers.IO) {
            request("GET", "/image?path=${encode(path)}") { it.readBytes(limit) }
        }

    private suspend fun readPhoto(route: String, path: String, preview: Boolean): Bitmap =
        withContext(Dispatchers.IO) {
            request("GET", "$route?path=${encode(path)}") { connection ->
                val data = connection.readBytes(if (preview) 1 shl 20 else 32 shl 20)
                val options = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                BitmapFactory.decodeByteArray(data, 0, data.size, options)
                val limit = if (preview) 480 else 2048
                options.inSampleSize = 1
                while (maxOf(options.outWidth, options.outHeight) / options.inSampleSize > limit) {
                    options.inSampleSize *= 2
                }
                options.inJustDecodeBounds = false
                val bitmap =
                    BitmapFactory.decodeByteArray(data, 0, data.size, options)
                        ?: throw IOException("Invalid image data.")
                // Server previews are already upright. Original bytes stay unchanged for export.
                if (preview) bitmap else uprightPhoto(bitmap, data)
            }
        }

    suspend fun indexStatus(): IndexStatus = indexStatus(json("/archive-status"))

    private suspend fun thumbnailsEnabled() =
        json("/archive-status").getJSONObject("item").optBoolean("thumbnails")

    private suspend fun json(route: String): JSONObject =
        withContext(Dispatchers.IO) {
            request("GET", route) { JSONObject(it.readBytes(1 shl 20).decodeToString()) }
        }

    private fun <T> request(
        method: String,
        route: String,
        body: JSONObject? = null,
        allowedStatus: Int? = null,
        ownerRouteCheck: Boolean = false,
        read: (HttpsURLConnection) -> T,
    ): T {
        val connection =
            URI.create("$origin/api/v1$route").toURL().openConnection() as HttpsURLConnection
        try {
            connection.instanceFollowRedirects = false
            connection.connectTimeout = 6000
            connection.readTimeout = 8000
            connection.useCaches = false
            connection.requestMethod = method
            secret?.let {
                connection.setRequestProperty("Cookie", "chromantis_family=$it")
                if (method == "GET")
                    connection.setRequestProperty("X-Chromantis-Session-Renewal", "1")
            }
            adminToken?.let { connection.setRequestProperty("Authorization", "Bearer $it") }
            if (ownerRouteCheck) {
                connection.setRequestProperty("Authorization", "Chromantis-Owner-Route-Check")
            }
            if (method != "GET") connection.setRequestProperty("Origin", origin)
            body?.let {
                val bytes = it.toString().encodeToByteArray()
                connection.setRequestProperty("Content-Type", "application/json")
                connection.doOutput = true
                connection.setFixedLengthStreamingMode(bytes.size)
                connection.outputStream.use { output -> output.write(bytes) }
            }
            val status = connection.responseCode
            if (status == 401) {
                if (secret != null && !connection.confirmsExpiredFamilySession()) {
                    throw UnexpectedFamilyAuthorization()
                }
                thumbnails.evictAll()
            }
            if (status !in 200..299 && status != allowedStatus) throw HttpFailure(status)
            return read(connection)
        } finally {
            connection.disconnect()
        }
    }

    internal class HttpFailure(val status: Int) : IOException("Chromantis returned HTTP $status")

    companion object {
        const val pageSize = 30
        private val sessionCookie = Regex("^chromantis_family=([A-Za-z0-9_-]{43})(?:;|$)")

        suspend fun privateOwner(address: String, token: String): ChromantisApi {
            val uncredentialed = ChromantisApi(address)
            // The guest and family-only listeners reject any Authorization header.
            // The private listener can answer health without a real credential.
            withContext(Dispatchers.IO) {
                uncredentialed.request<Unit>("GET", "/health", ownerRouteCheck = true) {
                    if (!it.readBytes(256).decodeToString().matchesField("status", "ok"))
                        throw HttpFailure(403)
                }
            }
            return ChromantisApi(uncredentialed.origin, adminToken = token)
        }

        private fun encode(value: String) = URLEncoder.encode(value, "UTF-8")

        fun parseOrigin(value: String): String {
            val uri =
                try {
                    URI(value.trim())
                } catch (error: java.net.URISyntaxException) {
                    throw IllegalArgumentException("Invalid server address.", error)
                }
            require(
                "https".equals(uri.scheme, ignoreCase = true) &&
                    uri.host != null &&
                    (uri.port == -1 || uri.port in 1..65535) &&
                    uri.rawUserInfo == null &&
                    uri.rawQuery == null &&
                    uri.rawFragment == null &&
                    uri.rawPath in setOf("", "/")
            ) {
                "Expected a private HTTPS server address."
            }
            val port = if (uri.port == -1 || uri.port == 443) "" else ":${uri.port}"
            return "https://${uri.host.lowercase(Locale.ROOT)}$port"
        }
    }
}

internal class ResponseTooLarge : IOException("Response is too large.")

internal class UnexpectedFamilyAuthorization : IOException("The proxy rejected a family request.")

private fun HttpsURLConnection.confirmsExpiredFamilySession(): Boolean =
    try {
        matchesError("La sesión familiar ha caducado.")
    } catch (_: IOException) {
        false
    }

private fun HttpsURLConnection.matchesError(vararg messages: String): Boolean {
    val response = errorStream?.use { it.readBoundedBytes(256).decodeToString() } ?: return false
    return messages.any { response.matchesField("error", it) }
}

private fun String.matchesField(name: String, expected: String): Boolean =
    try {
        val response = JSONObject(this)
        response.length() == 1 && response.opt(name) == expected
    } catch (_: JSONException) {
        false
    }

internal fun HttpsURLConnection.readBytes(limit: Int): ByteArray {
    if (contentLengthLong > limit) throw ResponseTooLarge()
    return inputStream.use { it.readBoundedBytes(limit) }
}

private fun InputStream.readBoundedBytes(limit: Int): ByteArray {
    val output = java.io.ByteArrayOutputStream()
    val buffer = ByteArray(minOf(limit + 1, 16 * 1024))
    while (true) {
        val count = read(buffer)
        if (count == -1) break
        if (output.size() + count > limit) throw ResponseTooLarge()
        output.write(buffer, 0, count)
    }
    return output.toByteArray()
}

private inline fun <T> JSONArray.mapObjects(read: (JSONObject) -> T): List<T> =
    List(length()) { read(getJSONObject(it)) }

private fun JSONObject.optionalString(key: String): String? =
    if (isNull(key)) null else getString(key)

internal fun albumSearchFilters(response: JSONObject): AlbumSearchFilters? =
    response.optJSONObject("filters")?.let { filters ->
        AlbumSearchFilters(
            filters.getString("text"),
            filters.getJSONArray("active").mapObjects {
                AlbumFilter(it.getString("kind"), it.getString("label"), it.getString("without"))
            },
        )
    }

internal fun albumRefinement(response: JSONObject) =
    AlbumRefinement(
        response.optionalString("q"),
        response.getJSONArray("choices").mapObjects {
            Entry(it.getString("title"), it.getString("path"))
        },
    )

private fun uprightPhoto(bitmap: Bitmap, data: ByteArray): Bitmap {
    val orientation =
        try {
            ExifInterface(data.inputStream()).getAttributeInt(ExifInterface.TAG_ORIENTATION, 1)
        } catch (_: IOException) {
            return bitmap
        }
    val transform = Matrix()
    when (orientation) {
        ExifInterface.ORIENTATION_FLIP_HORIZONTAL -> transform.setScale(-1f, 1f)
        ExifInterface.ORIENTATION_ROTATE_180 -> transform.setRotate(180f)
        ExifInterface.ORIENTATION_FLIP_VERTICAL -> transform.setScale(1f, -1f)
        ExifInterface.ORIENTATION_TRANSPOSE -> {
            transform.setRotate(90f)
            transform.postScale(-1f, 1f)
        }
        ExifInterface.ORIENTATION_ROTATE_90 -> transform.setRotate(90f)
        ExifInterface.ORIENTATION_TRANSVERSE -> {
            transform.setRotate(-90f)
            transform.postScale(-1f, 1f)
        }
        ExifInterface.ORIENTATION_ROTATE_270 -> transform.setRotate(-90f)
        else -> return bitmap
    }
    return Bitmap.createBitmap(bitmap, 0, 0, bitmap.width, bitmap.height, transform, true)
}

internal fun yearEntry(item: JSONObject): Entry {
    val year = item.getInt("year").toString()
    return Entry(
        year,
        year,
        albumCount = item.getInt("folders"),
        coverPath = item.optionalString("cover_path"),
        identity = item.optionalString("cover_identity"),
    )
}

internal fun albumDate(item: JSONObject): String? =
    item.optionalString("event_date")
        ?: if (item.isNull("year")) null else item.getInt("year").toString()

internal fun photoEntry(item: JSONObject): Entry {
    val path = item.getString("path")
    val filename = path.substringAfterLast('/')
    val matched = item.optJSONArray("match_sources")
    val sources =
        if (matched == null) emptySet()
        else (0 until matched.length()).map(matched::getString).toSet()
    return Entry(
        filename,
        path,
        identity = item.optionalString("identity"),
        matchSources = sources,
        albumTitle = item.optionalString("title")?.removeSuffix(" / $filename"),
        albumPath = item.optionalString("folder_path"),
        eventDate = albumDate(item),
        place = item.optionalString("place"),
    )
}

internal fun taggedPhoto(item: JSONObject) =
    TaggedPhoto(
        item.getString("path"),
        item.getString("identity"),
        item.getJSONArray("people").mapObjects { it.getLong("person_id") }.toSet(),
        item.getJSONArray("manual_tags").mapObjects { it.getString("tag") }.toSet(),
    )

internal fun photoTagEdit(
    photos: List<TaggedPhoto>,
    person: Long?,
    tag: String,
    remove: Boolean,
): JSONObject {
    val payload =
        JSONObject()
            .put(
                "photos",
                JSONArray(
                    photos.map { JSONObject().put("path", it.path).put("identity", it.identity) }
                ),
            )
    if (person != null)
        payload.put(if (remove) "remove_people" else "add_people", JSONArray(listOf(person)))
    if (tag.isNotBlank())
        payload.put(if (remove) "manual_remove" else "manual_add", JSONArray(listOf(tag.trim())))
    return payload
}

internal data class CatalogTag(val label: String, val count: Int)

internal enum class TagSource(val route: String) {
    ALBUM("/album-tags"),
    MANUAL("/photo-tag-catalog"),
    VISUAL("/visual-tags"),
}

internal data class TagCatalogPage(
    val items: List<CatalogTag>,
    val nextOffset: Int?,
    val visualAvailable: Boolean = false,
)

internal fun decodeTagCatalog(response: JSONObject): TagCatalogPage =
    TagCatalogPage(
        response.getJSONArray("items").mapObjects {
            CatalogTag(it.getString("tag"), it.getInt("count"))
        },
        if (response.isNull("next_offset")) null else response.getInt("next_offset"),
        response.optBoolean("visual_tags"),
    )
