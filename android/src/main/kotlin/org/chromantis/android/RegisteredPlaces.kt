package org.chromantis.android

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import java.text.Normalizer
import java.util.Locale

internal data class PlacePin(val latitude: Double, val longitude: Double) {
    val isValid: Boolean
        get() = latitude in -90.0..90.0 && longitude in -180.0..180.0
}

internal data class RegisteredPlace(
    val id: Long,
    val name: String,
    val pin: PlacePin?,
    val albumCount: Int,
)

@Composable
internal fun RegisteredPlacePicker(
    title: Int,
    load: suspend () -> List<RegisteredPlace>,
    onDenied: () -> Unit,
    onDismiss: () -> Unit,
    onSelect: (RegisteredPlace) -> Unit,
    owner: Boolean = false,
) {
    var query by remember { mutableStateOf("") }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(stringResource(title)) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                LoadContent(
                    onExpired = onDenied,
                    load = load,
                    failureLabel = if (owner) ::ownerPlaceReadError else ::errorLabel,
                ) { places ->
                    val sorted = remember(places) { places.sortedBy { placeSearchKey(it.name) } }
                    val matching =
                        remember(sorted, query) {
                            val needle = placeSearchKey(query.trim())
                            sorted.filter { placeSearchKey(it.name).contains(needle) }
                        }
                    if (places.size > 6) {
                        OutlinedTextField(
                            query,
                            { query = it.take(120) },
                            modifier = Modifier.fillMaxWidth(),
                            label = { Text(stringResource(R.string.place_filter_name)) },
                            singleLine = true,
                        )
                    }
                    if (matching.isEmpty()) {
                        Text(stringResource(R.string.place_filter_empty))
                    } else {
                        LazyColumn(
                            Modifier.fillMaxWidth().heightIn(max = 300.dp),
                            verticalArrangement = Arrangement.spacedBy(4.dp),
                        ) {
                            items(matching, key = { it.id }) { place ->
                                Surface(
                                    onClick = { onSelect(place) },
                                    shape = MaterialTheme.shapes.small,
                                    color = MaterialTheme.colorScheme.surfaceContainerHigh,
                                ) {
                                    Column(Modifier.fillMaxWidth().padding(12.dp)) {
                                        Text(
                                            place.name,
                                            style = MaterialTheme.typography.titleSmall,
                                        )
                                        val details =
                                            if (owner && place.pin == null)
                                                stringResource(R.string.place_without_pin)
                                            else
                                                pluralStringResource(
                                                    R.plurals.album_count,
                                                    place.albumCount,
                                                    place.albumCount,
                                                )
                                        Text(details, style = MaterialTheme.typography.bodySmall)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        },
        confirmButton = {
            TextButton(onClick = onDismiss) { Text(stringResource(R.string.owner_close)) }
        },
    )
}

internal fun ownerPlaceReadError(failure: Throwable): Int =
    if (failure.hasStatus(403)) R.string.owner_denied else errorLabel(failure)

private val accentMarks = Regex("\\p{M}+")

private fun placeSearchKey(name: String): String =
    Normalizer.normalize(name.lowercase(Locale.ROOT), Normalizer.Form.NFD).replace(accentMarks, "")
