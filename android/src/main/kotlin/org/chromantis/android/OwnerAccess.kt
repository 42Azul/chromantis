package org.chromantis.android

import org.json.JSONObject

internal enum class GrantKind {
    INVITATION,
    DEVICE,
    ALBUM,
}

internal data class OwnerGrant(
    val id: Long,
    val kind: GrantKind,
    val label: String,
    val expiresAt: String,
    val lastSeen: String?,
    val album: String? = null,
    val public: Boolean = false,
)

internal data class OwnerDashboard(
    val albums: Int,
    val photos: Int,
    val index: IndexStatus,
    val thumbnails: Boolean,
    val publicOrigin: String?,
    val access: List<OwnerGrant>,
    val links: List<OwnerGrant>,
)

// Keep the one-time payload out of data-class logs, navigation and saved instance state.
internal class OwnerDelivery(val text: String, val expiresAt: String, val invitation: Boolean) {
    override fun toString() = "OwnerDelivery([redacted])"
}

private val linkKey = Regex("[A-Za-z0-9_-]{43}")

internal fun pairingDelivery(server: String, item: JSONObject): OwnerDelivery {
    val code = item.getString("code")
    require(linkKey.matches(code))
    val payload =
        JSONObject()
            .put("version", 1)
            .put("server", ChromantisApi(server).origin)
            .put("invitation", code)
    return OwnerDelivery(payload.toString(), item.getString("expires_at"), true)
}

internal fun albumDelivery(
    privateOrigin: String,
    publicOrigin: String?,
    item: JSONObject,
): OwnerDelivery {
    // Fail closed on old servers which could ignore the recipient or public flag.
    require(item.getString("recipient").isNotBlank())
    val path = item.getString("url")
    val token = path.removePrefix("/share/")
    require(path == "/share/$token" && linkKey.matches(token))
    val url =
        if (publicOrigin == null) {
            require(item.isNull("public_url"))
            privateOrigin + path
        } else {
            val expected = "${ChromantisApi(publicOrigin).origin}/share/#$token"
            require(item.getString("public_url") == expected)
            expected
        }
    return OwnerDelivery(url, item.getString("expires_at"), false)
}

internal fun decodeDashboard(item: JSONObject): OwnerDashboard {
    require(item.getString("health") == "ok")
    fun JSONObject.text(key: String) = if (isNull(key)) null else getString(key)
    fun grants(key: String): List<OwnerGrant> {
        val rows = item.getJSONArray(key)
        return List(rows.length()) { index ->
            val row = rows.getJSONObject(index)
            val album = key == "shares"
            val kind =
                if (album) GrantKind.ALBUM
                else if (row.getString("kind") == "invite") GrantKind.INVITATION
                else GrantKind.DEVICE
            OwnerGrant(
                row.getLong("id"),
                kind,
                if (album) row.text("recipient").orEmpty() else row.getString("label"),
                row.getString("expires_at"),
                row.text("last_seen_at"),
                if (album) row.text("title") ?: row.getString("path").substringAfterLast('/')
                else null,
                row.optBoolean("public"),
            )
        }
    }
    return OwnerDashboard(
        item.getInt("album_count"),
        item.getInt("photo_count"),
        indexStatus(JSONObject().put("item", item)),
        item.getBoolean("thumbnails"),
        item.text("public_origin")?.let { ChromantisApi(it).origin },
        grants("access"),
        grants("shares"),
    )
}
