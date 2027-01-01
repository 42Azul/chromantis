package org.chromantis.android

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import org.json.JSONObject

internal data class OwnerActivityEvent(
    val id: Long?,
    val createdAt: String?,
    val action: String?,
    val outcome: String?,
    val actor: String?,
    val grantId: Long?,
    val deviceId: Long?,
    val shareId: Long?,
    val label: String?,
    val resource: Long?,
    val albumTitle: String? = null,
    val grantLabel: String? = null,
    val shareLabel: String? = null,
)

internal data class OwnerActivityPage(val items: List<OwnerActivityEvent>, val nextBefore: Long?)

internal fun decodeOwnerActivity(response: JSONObject): OwnerActivityPage {
    fun JSONObject.text(key: String) = if (isNull(key)) null else getString(key)
    fun JSONObject.id(key: String) = optLong(key).takeIf { it > 0 }
    val items = response.getJSONArray("items")
    return OwnerActivityPage(
        List(items.length()) { index ->
            val row = items.getJSONObject(index)
            OwnerActivityEvent(
                row.id("id"),
                row.text("created_at"),
                row.text("action"),
                row.text("outcome"),
                row.text("actor"),
                row.id("grant_id"),
                row.id("device_id"),
                row.id("share_id"),
                row.text("label"),
                row.id("resource"),
                row.text("album_title"),
                row.text("grant_label"),
                row.text("share_label"),
            )
        },
        response.id("next_before"),
    )
}

@Composable
internal fun OwnerActivity(
    page: OwnerActivityPage?,
    before: Long?,
    busy: Boolean,
    load: (Long?) -> Unit,
) {
    OwnerTitle(stringResource(R.string.owner_activity))
    Text(stringResource(R.string.owner_activity_help))
    if (page == null) {
        if (!busy) TextButton(onClick = { load(null) }) { Text(stringResource(R.string.retry)) }
        return
    }
    if (before != null) {
        TextButton(onClick = { load(null) }, enabled = !busy) {
            Text(stringResource(R.string.owner_activity_latest))
        }
    }
    if (page.items.isEmpty()) Text(stringResource(R.string.owner_activity_empty))
    page.items.forEach { event -> OwnerActivityRow(event) }
    page.nextBefore?.let { cursor ->
        TextButton(onClick = { load(cursor) }, enabled = !busy) {
            Text(stringResource(R.string.owner_activity_older))
        }
    }
    if (before != null && page.nextBefore == null) Text(stringResource(R.string.owner_activity_end))
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun OwnerActivityRow(event: OwnerActivityEvent) {
    val result =
        when (event.outcome) {
            "ok",
            "success",
            "allowed" -> R.string.owner_activity_ok
            "denied",
            "forbidden",
            "rejected" -> R.string.owner_activity_denied
            "failed",
            "error" -> R.string.owner_activity_failed
            "expired" -> R.string.owner_activity_expired
            null -> null
            else -> R.string.owner_activity_unknown_result
        }
    val actor =
        when (event.actor) {
            "owner" -> R.string.owner_account
            "device",
            "family",
            "session" -> R.string.owner_activity_family
            "guest",
            "public",
            "private_guest" -> R.string.owner_activity_guest
            "chat" -> R.string.owner_activity_chat
            "api" -> R.string.owner_activity_api
            "system" -> R.string.owner_activity_system
            "anonymous" -> R.string.owner_activity_anonymous
            else -> null
        }
    Surface(
        shape = MaterialTheme.shapes.medium,
        color = MaterialTheme.colorScheme.surfaceContainer,
    ) {
        Column(
            Modifier.fillMaxWidth().padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            Text(
                stringResource(ownerActivityAction(event.action)),
                style = MaterialTheme.typography.titleMedium,
            )
            val labels =
                listOfNotNull(event.grantLabel, event.shareLabel, event.label)
                    .filter { it.isNotBlank() }
                    .distinct()
            if (labels.isNotEmpty()) Text(labels.joinToString(" · "))
            event.albumTitle?.let { Text(stringResource(R.string.owner_activity_album, it)) }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                event.createdAt?.let {
                    Text(indexDate(it), style = MaterialTheme.typography.bodyMedium)
                }
                result?.let {
                    Text(stringResource(it), style = MaterialTheme.typography.bodyMedium)
                }
                actor?.let { Text(stringResource(it), style = MaterialTheme.typography.bodyMedium) }
            }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                val refs =
                    listOf(
                        R.string.owner_activity_grant_id to event.grantId,
                        R.string.owner_activity_device_id to event.deviceId,
                        R.string.owner_activity_share_id to event.shareId,
                        R.string.owner_activity_resource_id to event.resource,
                    )
                refs.forEach { (text, id) ->
                    id?.let {
                        Text(stringResource(text, it), style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
        }
    }
}

private fun ownerActivityAction(action: String?) =
    when (action) {
        "grant_create" -> R.string.owner_activity_grant_create
        "grant_redeem" -> R.string.owner_activity_grant_redeem
        "grant_revoke" -> R.string.owner_activity_grant_revoke
        "invite_create" -> R.string.owner_activity_invite_create
        "invite_redeem" -> R.string.owner_activity_invite_redeem
        "invite_revoke" -> R.string.owner_activity_invite_revoke
        "device_revoke" -> R.string.owner_activity_device_revoke
        "device_signout" -> R.string.owner_activity_device_signout
        "device_renew" -> R.string.owner_activity_device_renew
        "library_open" -> R.string.owner_activity_library_access
        "library_browse" -> R.string.owner_activity_library_browse
        "library_search" -> R.string.owner_activity_library_search
        "people_view" -> R.string.owner_activity_people_view
        "places_view" -> R.string.owner_activity_places_view
        "album_open" -> R.string.owner_activity_album_open
        "album_cover" -> R.string.owner_activity_album_cover
        "album_edit" -> R.string.owner_activity_album_edit
        "photo_open" -> R.string.owner_activity_photo_open
        "photo_preview" -> R.string.owner_activity_photo_preview
        "photo_edit" -> R.string.owner_activity_photo_edit
        "photo_export" -> R.string.owner_activity_photo_export
        "share_create" -> R.string.owner_activity_share_create
        "share_revoke" -> R.string.owner_activity_share_revoke
        "share_open" -> R.string.owner_activity_share_access
        "share_photo" -> R.string.owner_activity_photo_access
        "share_preview" -> R.string.owner_activity_share_preview
        "share_list" -> R.string.owner_activity_share_list
        "owner_dashboard" -> R.string.owner_activity_dashboard
        "owner_access",
        "admin_view",
        "admin_action" -> R.string.owner_activity_admin
        "activity_view" -> R.string.owner_activity_audit_view
        "place_create" -> R.string.owner_activity_place_create
        "place_link" -> R.string.owner_activity_place_link
        "place_pin" -> R.string.owner_activity_place_pin
        "index_status" -> R.string.owner_activity_index_status
        "index_scan" -> R.string.owner_activity_index_scan
        else -> R.string.owner_activity_other
    }
