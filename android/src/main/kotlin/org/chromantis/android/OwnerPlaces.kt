package org.chromantis.android

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import java.math.BigDecimal
import kotlinx.coroutines.launch

private enum class PlaceTask {
    CREATE,
    EDIT,
    ALBUM,
}

/** Place administration inside the signed-in owner panel's scrolling content. */
@Composable
internal fun OwnerPlaces(api: ChromantisApi, familyApi: ChromantisApi?, onDenied: () -> Unit) {
    Text(stringResource(R.string.owner_places), style = MaterialTheme.typography.titleLarge)
    if (familyApi == null || !api.canManagePlaces(familyApi)) {
        Text(stringResource(R.string.owner_place_same_origin))
        return
    }

    var task by remember(api, familyApi) { mutableStateOf<PlaceTask?>(null) }
    var place by remember(api, familyApi) { mutableStateOf<RegisteredPlace?>(null) }
    var album by remember(api, familyApi) { mutableStateOf<Entry?>(null) }
    var choosePlace by remember(api, familyApi) { mutableStateOf(false) }
    var busy by remember(api, familyApi) { mutableStateOf(false) }
    var feedback by remember(api, familyApi) { mutableStateOf<Int?>(null) }
    var error by remember(api, familyApi) { mutableStateOf<Int?>(null) }
    val scope = rememberCoroutineScope()
    val focus = LocalFocusManager.current

    fun start(next: PlaceTask?) {
        task = next
        album = null
        place = null
        choosePlace = next == PlaceTask.EDIT
        feedback = null
        error = null
    }

    fun save(success: Int, action: suspend () -> Unit) {
        if (busy) return
        focus.clearFocus()
        busy = true
        error = null
        scope.launch {
            attempt { action() }
                .onSuccess {
                    start(null)
                    feedback = success
                }
                .onFailure {
                    error =
                        when {
                            it.hasStatus(401) || it.hasStatus(403) -> R.string.owner_denied
                            it.hasStatus(400) || it.hasStatus(409) || it.hasStatus(422) ->
                                if (task == PlaceTask.CREATE) R.string.owner_place_create_rejected
                                else R.string.owner_place_write_rejected
                            it.hasStatus(404) -> R.string.owner_place_write_rejected
                            else -> R.string.owner_place_uncertain
                        }
                    if (it.hasStatus(401) || it.hasStatus(403)) onDenied()
                }
            busy = false
        }
    }

    feedback?.let {
        Text(
            stringResource(it),
            Modifier.semantics { liveRegion = LiveRegionMode.Polite },
            color = MaterialTheme.colorScheme.primary,
        )
    }
    error?.let {
        Text(
            stringResource(it),
            Modifier.semantics { liveRegion = LiveRegionMode.Polite },
            color = MaterialTheme.colorScheme.error,
        )
    }
    if (busy) LinearProgressIndicator(Modifier.fillMaxWidth())

    when (task) {
        null -> {
            Text(stringResource(R.string.owner_place_intro))
            Button(onClick = { start(PlaceTask.CREATE) }) {
                Text(stringResource(R.string.owner_place_create))
            }
            TextButton(onClick = { start(PlaceTask.EDIT) }) {
                Text(stringResource(R.string.owner_place_edit_pin))
            }
            TextButton(onClick = { start(PlaceTask.ALBUM) }) {
                Text(stringResource(R.string.owner_place_album_action))
            }
        }
        PlaceTask.CREATE -> {
            PlacePinForm(place = null, busy = busy) { name, pin ->
                save(R.string.owner_place_created) { api.createPlace(familyApi, name, pin) }
            }
        }
        PlaceTask.EDIT -> {
            val editing = place
            if (editing != null) {
                key(editing.id) {
                    PlacePinForm(
                        place = editing,
                        busy = busy,
                        clear = {
                            save(R.string.owner_place_pin_removed) {
                                api.updatePlacePin(familyApi, editing.id, null)
                            }
                        },
                    ) { _, pin ->
                        save(R.string.owner_place_pin_saved) {
                            api.updatePlacePin(familyApi, editing.id, pin)
                        }
                    }
                }
            } else {
                TextButton(onClick = { choosePlace = true }) {
                    Text(stringResource(R.string.owner_place_choose))
                }
            }
        }
        PlaceTask.ALBUM -> {
            val selected = album
            if (selected == null) {
                PlaceAlbumPicker(api, onDenied, select = { album = it })
            } else {
                AlbumPlaceForm(
                    album = selected,
                    place = place,
                    busy = busy,
                    choosePlace = { choosePlace = true },
                    changeAlbum = {
                        album = null
                        place = null
                        error = null
                    },
                    save = { target ->
                        val message =
                            if (target == null) R.string.owner_place_album_unlinked
                            else R.string.owner_place_album_linked
                        save(message) { api.setAlbumPlace(familyApi, selected.path, target?.id) }
                    },
                )
            }
        }
    }

    if (task != null) {
        TextButton(onClick = { start(null) }, enabled = !busy) {
            Text(stringResource(R.string.cancel))
        }
    }
    if (choosePlace) {
        RegisteredPlacePicker(
            title = R.string.owner_place_choose,
            owner = true,
            load = {
                try {
                    api.ownerPlaces(familyApi)
                } catch (failure: ChromantisApi.HttpFailure) {
                    if (failure.status == 403) onDenied()
                    throw failure
                }
            },
            onDenied = onDenied,
            onDismiss = { choosePlace = false },
            onSelect = {
                place = it
                choosePlace = false
                error = null
            },
        )
    }
}

@Composable
private fun PlacePinForm(
    place: RegisteredPlace?,
    busy: Boolean,
    clear: (() -> Unit)? = null,
    save: (String, PlacePin?) -> Unit,
) {
    var name by remember { mutableStateOf(place?.name.orEmpty()) }
    var latitude by remember { mutableStateOf(place?.pin?.latitude.toCoordinateText()) }
    var longitude by remember { mutableStateOf(place?.pin?.longitude.toCoordinateText()) }
    var confirmClear by remember { mutableStateOf(false) }
    val neitherEntered = latitude.isBlank() && longitude.isBlank()
    val pin = parsePlacePin(latitude, longitude)
    val canSave =
        if (place == null) name.isNotBlank() && (neitherEntered || pin != null)
        else pin != null && pin != place.pin

    if (place == null) {
        OutlinedTextField(
            name,
            { if (it.codePointCount(0, it.length) <= 120) name = it },
            modifier = Modifier.fillMaxWidth(),
            label = { Text(stringResource(R.string.owner_place_name)) },
            singleLine = true,
            enabled = !busy,
        )
    } else {
        Text(place.name, style = MaterialTheme.typography.titleMedium)
    }
    Text(
        stringResource(
            if (place == null) R.string.owner_place_coordinates_optional
            else R.string.owner_place_coordinates
        )
    )
    OutlinedTextField(
        latitude,
        { latitude = it.take(40) },
        modifier = Modifier.fillMaxWidth(),
        label = { Text(stringResource(R.string.owner_place_latitude)) },
        singleLine = true,
        enabled = !busy,
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Next),
    )
    OutlinedTextField(
        longitude,
        { longitude = it.take(40) },
        modifier = Modifier.fillMaxWidth(),
        label = { Text(stringResource(R.string.owner_place_longitude)) },
        singleLine = true,
        enabled = !busy,
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
    )
    if (!neitherEntered && pin == null) {
        Text(
            stringResource(R.string.owner_place_coordinates_invalid),
            color = MaterialTheme.colorScheme.error,
        )
    }
    Button(onClick = { save(name.trim(), pin) }, enabled = !busy && canSave) {
        Text(
            stringResource(
                if (place == null) R.string.owner_place_create else R.string.owner_place_save_pin
            )
        )
    }
    if (place?.pin != null && clear != null) {
        TextButton(onClick = { confirmClear = true }, enabled = !busy) {
            Text(stringResource(R.string.owner_place_clear_pin))
        }
        if (confirmClear) {
            ConfirmPlaceAction(
                title = R.string.owner_place_clear_pin,
                detail = stringResource(R.string.owner_place_confirm_clear, place.name),
                dismiss = { confirmClear = false },
                confirm = {
                    confirmClear = false
                    clear()
                },
            )
        }
    }
}

@Composable
private fun PlaceAlbumPicker(api: ChromantisApi, onDenied: () -> Unit, select: (Entry) -> Unit) {
    var query by remember { mutableStateOf("") }
    var offset by remember { mutableStateOf(0) }
    var page by remember { mutableStateOf<EntryPage?>(null) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<Int?>(null) }
    val scope = rememberCoroutineScope()
    val focus = LocalFocusManager.current
    fun search(start: Int) {
        if (busy || query.isBlank()) return
        focus.clearFocus()
        busy = true
        error = null
        scope.launch {
            attempt { api.ownerAlbums(query.trim(), start) }
                .onSuccess {
                    page = it
                    offset = start
                }
                .onFailure {
                    if (it.hasStatus(401) || it.hasStatus(403)) onDenied()
                    else error = ownerPlaceReadError(it)
                }
            busy = false
        }
    }
    OutlinedTextField(
        query,
        {
            if (it.codePointCount(0, it.length) <= 120) {
                query = it
                page = null
                offset = 0
                error = null
            }
        },
        modifier = Modifier.fillMaxWidth(),
        label = { Text(stringResource(R.string.owner_album_label)) },
        singleLine = true,
        enabled = !busy,
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
        keyboardActions = KeyboardActions(onSearch = { search(0) }),
    )
    Button(onClick = { search(0) }, enabled = !busy && query.isNotBlank()) {
        Text(stringResource(R.string.owner_find))
    }
    if (busy) LinearProgressIndicator(Modifier.fillMaxWidth())
    error?.let { Text(stringResource(it), color = MaterialTheme.colorScheme.error) }
    page?.let { result ->
        if (result.entries.isEmpty()) Text(stringResource(R.string.owner_no_albums))
        if (offset > 0) {
            TextButton(onClick = { search(0) }, enabled = !busy) {
                Text(stringResource(R.string.owner_place_first_albums))
            }
        }
        result.entries.forEach { album ->
            Surface(
                onClick = { select(album) },
                enabled = !busy,
                shape = MaterialTheme.shapes.medium,
                color = MaterialTheme.colorScheme.surfaceContainer,
            ) {
                Column(
                    Modifier.fillMaxWidth().padding(12.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    Text(
                        albumDisplayTitle(album.title),
                        style = MaterialTheme.typography.titleMedium,
                    )
                    Text(album.path)
                }
            }
        }
        result.nextOffset?.let { next ->
            TextButton(onClick = { search(next) }, enabled = !busy) {
                Text(stringResource(R.string.next))
            }
        }
    }
}

@Composable
private fun AlbumPlaceForm(
    album: Entry,
    place: RegisteredPlace?,
    busy: Boolean,
    choosePlace: () -> Unit,
    changeAlbum: () -> Unit,
    save: (RegisteredPlace?) -> Unit,
) {
    var confirmUnlink by remember(album.path) { mutableStateOf(false) }
    Text(albumDisplayTitle(album.title), style = MaterialTheme.typography.titleMedium)
    Text(album.path)
    TextButton(onClick = changeAlbum, enabled = !busy) {
        Text(stringResource(R.string.owner_place_change_album))
    }
    Text(stringResource(R.string.owner_place_album_help))
    if (place != null) {
        Text(
            stringResource(R.string.owner_place_target, place.name),
            style = MaterialTheme.typography.titleMedium,
        )
    }
    TextButton(onClick = choosePlace, enabled = !busy) {
        Text(stringResource(R.string.owner_place_choose))
    }
    if (place != null) {
        Button(onClick = { save(place) }, enabled = !busy) {
            Text(stringResource(R.string.owner_place_link_album))
        }
    }
    TextButton(onClick = { confirmUnlink = true }, enabled = !busy) {
        Text(stringResource(R.string.owner_place_unlink_album))
    }
    if (confirmUnlink) {
        ConfirmPlaceAction(
            title = R.string.owner_place_unlink_album,
            detail = stringResource(R.string.owner_place_confirm_unlink, album.path),
            dismiss = { confirmUnlink = false },
            confirm = {
                confirmUnlink = false
                save(null)
            },
        )
    }
}

@Composable
private fun ConfirmPlaceAction(
    title: Int,
    detail: String,
    dismiss: () -> Unit,
    confirm: () -> Unit,
) {
    AlertDialog(
        onDismissRequest = dismiss,
        title = { Text(stringResource(title)) },
        text = { Text(detail) },
        dismissButton = { TextButton(onClick = dismiss) { Text(stringResource(R.string.cancel)) } },
        confirmButton = { TextButton(onClick = confirm) { Text(stringResource(title)) } },
    )
}

private val decimalCoordinate = Regex("[+-]?(?:[0-9]+(?:[.,][0-9]+)?|[.,][0-9]+)")

private fun parsePlacePin(latitude: String, longitude: String): PlacePin? {
    fun number(text: String): Double? {
        val value = text.trim().replace('−', '-')
        return if (decimalCoordinate.matches(value)) value.replace(',', '.').toDoubleOrNull()
        else null
    }
    return PlacePin(number(latitude) ?: return null, number(longitude) ?: return null).takeIf {
        it.isValid
    }
}

private fun Double?.toCoordinateText() =
    this?.let { BigDecimal.valueOf(it).stripTrailingZeros().toPlainString() }.orEmpty()
