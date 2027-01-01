package org.chromantis.android

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

@Composable
internal fun LibraryGrantForm(origin: String, busy: Boolean, issue: (String, Int) -> Unit) {
    var label by remember { mutableStateOf("") }
    var limit by remember { mutableStateOf("3") }
    val maxDevices = limit.toIntOrNull()?.takeIf { it in 1..10 }

    OwnerTitle(stringResource(R.string.owner_library))
    Text(stringResource(R.string.owner_library_scope))
    Text(stringResource(R.string.owner_library_registration))
    Text(stringResource(R.string.owner_library_sessions))
    Text(stringResource(R.string.owner_library_forwarding))
    Text(stringResource(R.string.owner_library_origin, origin))
    OutlinedTextField(
        value = label,
        onValueChange = { if (it.codePointCount(0, it.length) <= 80) label = it },
        label = { Text(stringResource(R.string.owner_library_label)) },
        supportingText = { Text(stringResource(R.string.owner_library_label_help)) },
        isError = label.isNotEmpty() && !validAccessLabel(label),
        singleLine = true,
        modifier = Modifier.fillMaxWidth(),
        enabled = !busy,
    )
    OutlinedTextField(
        value = limit,
        onValueChange = { if (it.length <= 2 && it.all { digit -> digit in '0'..'9' }) limit = it },
        label = { Text(stringResource(R.string.owner_library_max_devices)) },
        supportingText = { Text(stringResource(R.string.owner_library_max_help)) },
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
        isError = limit.isNotBlank() && maxDevices == null,
        singleLine = true,
        modifier = Modifier.fillMaxWidth(),
        enabled = !busy,
    )
    Button(
        onClick = { maxDevices?.let { issue(label, it) } },
        enabled = !busy && maxDevices != null && validAccessLabel(label),
    ) {
        Text(stringResource(R.string.owner_library_create))
    }
}

@Composable
internal fun InviteDevice(origin: String, busy: Boolean, issue: (String, String) -> Unit) {
    var address by remember { mutableStateOf(origin) }
    var label by remember { mutableStateOf("") }
    OwnerTitle(stringResource(R.string.owner_invite))
    Text(stringResource(R.string.owner_invite_help))
    OutlinedTextField(
        value = label,
        onValueChange = { if (it.length <= 80) label = it },
        label = { Text(stringResource(R.string.owner_device_label)) },
        singleLine = true,
        modifier = Modifier.fillMaxWidth(),
        enabled = !busy,
    )
    OutlinedTextField(
        value = address,
        onValueChange = { if (it.length <= 512) address = it },
        label = { Text(stringResource(R.string.owner_family_address)) },
        singleLine = true,
        modifier = Modifier.fillMaxWidth(),
        enabled = !busy,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
    )
    Button(
        onClick = { issue(label, address) },
        enabled = !busy && address.isNotBlank() && validAccessLabel(label),
    ) {
        Text(stringResource(R.string.owner_issue))
    }
}

private enum class AlbumLinkAccess {
    BROWSER,
    PRIVATE_NETWORK,
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun ShareAlbumForm(
    api: ChromantisApi,
    initialAlbum: Entry?,
    dashboard: OwnerDashboard,
    busy: Boolean,
    issue: (Entry, String, Int, String?) -> Unit,
) {
    var selected by remember { mutableStateOf(initialAlbum) }
    var label by remember { mutableStateOf("") }
    var days by remember { mutableIntStateOf(7) }
    val album = selected
    val publicOrigin = dashboard.publicOrigin
    var chosenAccess by
        remember(album?.path, publicOrigin) { mutableStateOf<AlbumLinkAccess?>(null) }
    if (album == null) {
        PickOwnerAlbum(api) { selected = it }
        return
    }
    val access = if (publicOrigin == null) AlbumLinkAccess.PRIVATE_NETWORK else chosenAccess
    OwnerTitle(albumDisplayTitle(album.title))
    Text(album.path, style = MaterialTheme.typography.bodyMedium)
    TextButton(onClick = { selected = null }, enabled = !busy) {
        Text(stringResource(R.string.owner_change_album))
    }
    if (publicOrigin != null) {
        OwnerTitle(stringResource(R.string.owner_link_access_question))
        Column(Modifier.selectableGroup(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            AlbumAccessOption(
                title = stringResource(R.string.owner_link_browser),
                description = stringResource(R.string.owner_link_browser_requirement),
                selected = access == AlbumLinkAccess.BROWSER,
                enabled = !busy,
                onClick = { chosenAccess = AlbumLinkAccess.BROWSER },
            )
            AlbumAccessOption(
                title = stringResource(R.string.owner_link_private_network),
                description = stringResource(R.string.owner_link_private_requirement),
                selected = access == AlbumLinkAccess.PRIVATE_NETWORK,
                enabled = !busy,
                onClick = { chosenAccess = AlbumLinkAccess.PRIVATE_NETWORK },
            )
        }
    } else {
        OwnerTitle(stringResource(R.string.owner_link_private_network))
        Text(stringResource(R.string.owner_link_browser_unavailable))
    }
    val accessDetails =
        when (access) {
            AlbumLinkAccess.BROWSER -> R.string.owner_link_browser_details
            AlbumLinkAccess.PRIVATE_NETWORK -> R.string.owner_link_private_details
            null -> null
        }
    accessDetails?.let {
        Text(
            stringResource(it),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
    OutlinedTextField(
        value = label,
        onValueChange = { if (it.length <= 80) label = it },
        label = { Text(stringResource(R.string.owner_recipient)) },
        supportingText = { Text(stringResource(R.string.owner_link_recipient_note)) },
        singleLine = true,
        modifier = Modifier.fillMaxWidth(),
        enabled = !busy,
    )
    val names =
        (dashboard.grants.orEmpty().map { it.label } +
                dashboard.access.filter { it.grantId == null }.map { it.label })
            .distinct()
    if (names.isNotEmpty() && label.isEmpty()) {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            names.take(5).forEach { name ->
                AssistChip(onClick = { label = name }, enabled = !busy, label = { Text(name) })
            }
        }
    }
    OwnerTitle(stringResource(R.string.owner_link_expiration))
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        listOf(1, 7, 30).forEach { duration ->
            FilterChip(
                selected = days == duration,
                onClick = { days = duration },
                enabled = !busy,
                label = {
                    Text(
                        if (duration == 1) stringResource(R.string.owner_one_day)
                        else stringResource(R.string.owner_days, duration)
                    )
                },
            )
        }
    }
    val createLabel =
        when (access) {
            AlbumLinkAccess.BROWSER -> R.string.owner_link_create_browser
            AlbumLinkAccess.PRIVATE_NETWORK -> R.string.owner_link_create_private
            null -> R.string.owner_create_link
        }
    Button(
        onClick = {
            val linkOrigin = publicOrigin.takeIf { access == AlbumLinkAccess.BROWSER }
            issue(album, label, days, linkOrigin)
        },
        enabled = !busy && label.isNotBlank() && access != null,
    ) {
        Text(stringResource(createLabel))
    }
}

@Composable
private fun AlbumAccessOption(
    title: String,
    description: String,
    selected: Boolean,
    enabled: Boolean,
    onClick: () -> Unit,
) {
    val colors = MaterialTheme.colorScheme
    Surface(
        shape = MaterialTheme.shapes.medium,
        color = if (selected) colors.primaryContainer else colors.surfaceContainer,
        contentColor = if (selected) colors.onPrimaryContainer else colors.onSurface,
        border = BorderStroke(1.dp, if (selected) colors.primary else colors.outlineVariant),
    ) {
        Row(
            Modifier.fillMaxWidth()
                .selectable(selected, enabled = enabled, role = Role.RadioButton, onClick = onClick)
                .padding(12.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            RadioButton(selected = selected, onClick = null, enabled = enabled)
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(title, style = MaterialTheme.typography.titleSmall)
                Text(description, style = MaterialTheme.typography.bodyMedium)
            }
        }
    }
}

@Composable
private fun PickOwnerAlbum(api: ChromantisApi, select: (Entry) -> Unit) {
    var name by remember { mutableStateOf("") }
    var results by remember { mutableStateOf<EntryPage?>(null) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<Int?>(null) }
    val scope = rememberCoroutineScope()
    fun find(offset: Int) {
        if (busy) return
        busy = true
        error = null
        scope.launch {
            attempt { api.ownerAlbums(name, offset) }
                .onSuccess { page ->
                    val previous = if (offset > 0) results?.entries.orEmpty() else emptyList()
                    results = page.copy(entries = previous + page.entries)
                }
                .onFailure { error = errorLabel(it) }
            busy = false
        }
    }
    OwnerTitle(stringResource(R.string.owner_choose_album))
    OutlinedTextField(
        value = name,
        onValueChange = {
            if (it.length <= 120) {
                name = it
                results = null
            }
        },
        label = { Text(stringResource(R.string.owner_album_label)) },
        singleLine = true,
        modifier = Modifier.fillMaxWidth(),
        enabled = !busy,
    )
    Button(onClick = { find(0) }, enabled = !busy && name.isNotBlank()) {
        Text(stringResource(R.string.owner_find))
    }
    if (busy) LinearProgressIndicator(Modifier.fillMaxWidth())
    error?.let { Text(stringResource(it), color = MaterialTheme.colorScheme.error) }
    results?.let { page ->
        if (page.entries.isEmpty()) Text(stringResource(R.string.owner_no_albums))
        page.entries.forEach { album ->
            Surface(
                onClick = { select(album) },
                enabled = !busy,
                color = MaterialTheme.colorScheme.surfaceContainer,
                shape = MaterialTheme.shapes.medium,
            ) {
                Column(Modifier.fillMaxWidth().padding(16.dp)) {
                    Text(
                        albumDisplayTitle(album.title),
                        style = MaterialTheme.typography.titleMedium,
                    )
                    Text(album.path, style = MaterialTheme.typography.bodyMedium)
                }
            }
        }
        page.nextOffset?.let { offset ->
            TextButton(onClick = { find(offset) }, enabled = !busy) {
                Text(stringResource(R.string.owner_more))
            }
        }
    }
}
