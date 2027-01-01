package org.chromantis.android

import androidx.compose.runtime.compositionLocalOf
import org.json.JSONObject

// Keep the query, not the pictures or a session, in saved navigation state.
internal enum class FeedKind {
    ALBUM,
    WORDS,
    AUTOMATIC,
    CONFIRMED,
}

internal data class PhotoFeed(
    val kind: FeedKind,
    val value: String,
    val person: String = "",
    val year: Int? = null,
) {
    suspend fun load(api: ChromantisApi, offset: Int): EntryPage =
        when (kind) {
            FeedKind.ALBUM -> api.photos(value, offset)
            FeedKind.WORDS -> api.searchPhotos(value, offset)
            FeedKind.AUTOMATIC -> api.visualPhotos(value, offset)
            FeedKind.CONFIRMED ->
                if (person.isEmpty()) api.taggedPhotos(value, offset, year)
                else api.confirmedPhotos(person, offset, value, year)
        }
}

internal data class PhotoPosition(val feed: PhotoFeed, val index: Int) {
    val offset
        get() = index - index % ChromantisApi.pageSize

    fun encode(): String =
        JSONObject()
            .put("kind", feed.kind.name)
            .put("value", feed.value)
            .put("person", feed.person)
            .put("year", feed.year)
            .put("index", index)
            .toString()

    companion object {
        fun decode(value: String): PhotoPosition? {
            if (value.isBlank()) return null
            val saved = JSONObject(value)
            return PhotoPosition(
                PhotoFeed(
                    FeedKind.valueOf(saved.getString("kind")),
                    saved.getString("value"),
                    saved.optString("person"),
                    if (saved.isNull("year")) null else saved.getInt("year"),
                ),
                saved.getInt("index"),
            )
        }
    }
}

internal val LocalPhotoReturn = compositionLocalOf<PhotoPosition?> { null }

internal data class PhotoGrid(
    val api: ChromantisApi,
    val feed: PhotoFeed,
    val onOpen: (Page, EntryPage) -> Unit,
    val onUnsupported: (() -> Unit)? = null,
) {
    suspend fun load(offset: Int): EntryPage {
        try {
            return feed.load(api, offset)
        } catch (e: ChromantisApi.HttpFailure) {
            if (onUnsupported == null || e.status !in setOf(403, 404)) throw e
            onUnsupported.invoke()
            return EntryPage(emptyList())
        }
    }
}
