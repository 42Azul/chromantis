package org.chromantis.android

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import java.io.IOException
import java.net.URI
import javax.net.ssl.HttpsURLConnection
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import org.json.JSONObject

internal class GuestPage(
    val title: String,
    val total: Int,
    val photos: List<String>,
    val next: Int?,
)

/** Separate from the family client: a guest can only read one share and its JPEG copies. */
internal class GuestLink private constructor(val origin: String, private val key: String) {
    private val slots = Semaphore(2)

    override fun toString() = "GuestLink([redacted])"

    companion object {
        private val link = Regex("""(https://[^/@?#\s\\]+)/share/#([A-Za-z0-9_-]{43})""")
        private val photoId = Regex("[a-f0-9]{32}")

        fun parse(text: String): GuestLink {
            require(text.length <= 4096)
            val match = requireNotNull(link.matchEntire(text.trim()))
            return GuestLink(ChromantisApi(match.groupValues[1]).origin, match.groupValues[2])
        }

        fun decodePage(item: JSONObject, offset: Int): GuestPage {
            val ids = item.getJSONArray("photos")
            val count = item.getInt("count")
            val next = if (item.isNull("next")) null else item.getInt("next")
            require(count >= 0 && offset in 0..count && ids.length() <= 24)
            require(ids.length() == minOf(count - offset, 24))
            require(next == (offset + ids.length()).takeIf { it < count })
            val photos =
                List(ids.length()) { ids.getString(it).also { id -> require(photoId.matches(id)) } }
            require(photos.distinct().size == photos.size)
            return GuestPage(item.getString("title").take(255), count, photos, next)
        }
    }

    suspend fun page(offset: Int): GuestPage {
        require(offset in 0..999999999)
        val bytes = read("album?offset=$offset", "application/json", 64 * 1024)
        return decodePage(JSONObject(bytes.decodeToString()), offset)
    }

    suspend fun photo(id: String, preview: Boolean): Bitmap =
        withContext(Dispatchers.IO) {
            require(photoId.matches(id))
            val route = if (preview) "preview" else "photo"
            val edge = if (preview) 480 else 1920
            val bytes = read("$route/$id", "image/jpeg", if (preview) 192 * 1024 else 3 shl 20)
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
            require(
                bounds.outMimeType == "image/jpeg" &&
                    bounds.outWidth in 1..edge &&
                    bounds.outHeight in 1..edge
            )
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
                ?: throw IOException("Invalid preview.")
        }

    private suspend fun read(path: String, type: String, limit: Int): ByteArray =
        slots.withPermit {
            withContext(Dispatchers.IO) {
                val connection =
                    URI.create("$origin/share/$path").toURL().openConnection() as HttpsURLConnection
                try {
                    connection.instanceFollowRedirects = false
                    connection.useCaches = false
                    connection.connectTimeout = 8000
                    connection.readTimeout = 15000
                    connection.setRequestProperty("X-Chromantis-Share", key)
                    val status = connection.responseCode
                    if (status != 200) throw ChromantisApi.HttpFailure(status)
                    require(connection.contentType?.substringBefore(';') == type)
                    connection.readBytes(limit)
                } finally {
                    connection.disconnect()
                }
            }
        }
}
