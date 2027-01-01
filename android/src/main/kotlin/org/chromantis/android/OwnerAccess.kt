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
    val grantId: Long? = null,
    val grantLabel: String? = null,
)

internal data class OwnerLibraryGrant(
    val id: Long,
    val label: String,
    val expiresAt: String,
    val maxDevices: Int,
    val issuedDevices: Int,
    val activeDevices: Int,
    val enrollmentOpen: Boolean,
)

internal data class OwnerDashboard(
    val albums: Int,
    val photos: Int,
    val index: IndexStatus,
    val thumbnails: Boolean,
    val publicOrigin: String?,
    val access: List<OwnerGrant>,
    val links: List<OwnerGrant>,
    val grants: List<OwnerLibraryGrant>? = null,
    val privateEnrollment: Boolean = false,
)

// Keep secret payloads out of data-class logs and saved instance state.
internal class OwnerDelivery(
    val text: String,
    val expiresAt: String,
    val invitation: Boolean,
    val registration: Boolean = false,
    val label: String? = null,
) {
    override fun toString() = "OwnerDelivery([redacted])"
}

private val linkKey = Regex("[A-Za-z0-9_-]{43}")

internal fun pairingDelivery(
    server: String,
    item: JSONObject,
    label: String? = null,
): OwnerDelivery {
    val code = item.getString("code")
    require(linkKey.matches(code))
    val payload =
        JSONObject()
            .put("version", 1)
            .put("server", ChromantisApi.parseOrigin(server))
            .put("invitation", code)
    return OwnerDelivery(payload.toString(), item.getString("expires_at"), true, label = label)
}

internal fun libraryDelivery(server: String, item: JSONObject): OwnerDelivery {
    val code = item.getString("code")
    require(familySetupCode.matches(code))
    val payload =
        JSONObject()
            .put("version", 2)
            .put("server", ChromantisApi.parseOrigin(server))
            .put("grant", code)
    return OwnerDelivery(
        payload.toString(),
        item.getString("expires_at"),
        invitation = false,
        registration = true,
        label = item.getString("label"),
    )
}

internal fun albumDelivery(
    privateOrigin: String,
    publicOrigin: String?,
    item: JSONObject,
): OwnerDelivery {
    // Fail closed on old servers which could ignore the recipient or public flag.
    require(item.getString("recipient").isNotBlank())
    val path = item.getString("url")
    require(item.get("public") == (publicOrigin != null))
    val prefix = if (publicOrigin == null) "/share/private/#" else "/share/#"
    require(path.startsWith(prefix) && linkKey.matches(path.removePrefix(prefix)))
    val url =
        if (publicOrigin == null) {
            require(item.isNull("public_url"))
            ChromantisApi.parseOrigin(privateOrigin) + path
        } else {
            val guest = ChromantisApi.parseOrigin(publicOrigin)
            require(guest != ChromantisApi.parseOrigin(privateOrigin))
            val expected = guest + path
            require(item.getString("public_url") == expected)
            expected
        }
    return OwnerDelivery(
        url,
        item.getString("expires_at"),
        false,
        label = item.getString("recipient"),
    )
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
                if (row.isNull("grant_id")) null else row.getLong("grant_id"),
                row.text("grant_label"),
            )
        }
    }
    return OwnerDashboard(
        item.getInt("album_count"),
        item.getInt("photo_count"),
        indexStatus(JSONObject().put("item", item)),
        item.getBoolean("thumbnails"),
        item.text("public_origin")?.let { ChromantisApi.parseOrigin(it) },
        grants("access"),
        grants("shares"),
        item.optJSONArray("grants")?.let { rows ->
            List(rows.length()) { index ->
                val row = rows.getJSONObject(index)
                OwnerLibraryGrant(
                    row.getLong("id"),
                    row.getString("label"),
                    row.getString("expires_at"),
                    row.getInt("max_devices"),
                    row.getInt("issued_devices"),
                    row.getInt("active_devices"),
                    row.getBoolean("enrollment_open"),
                )
            }
        },
        item.optBoolean("private_enrollment"),
    )
}
