package org.chromantis.android

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.grid.rememberLazyGridState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun PlaceDirectory(
    api: ChromantisApi,
    onExpired: () -> Unit,
    onOpen: (String, Long?) -> Unit,
    startOnMap: Boolean = false,
) {
    var showMap by rememberSaveable { mutableStateOf(startOnMap) }
    val screens = rememberSaveableStateHolder()
    val focus = LocalFocusManager.current
    Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(
                selected = !showMap,
                onClick = { showMap = false },
                label = { Text(stringResource(R.string.place_list_view)) },
            )
            FilterChip(
                selected = showMap,
                onClick = {
                    focus.clearFocus()
                    showMap = true
                },
                label = { Text(stringResource(R.string.place_map_view)) },
            )
        }
        Box(Modifier.weight(1f).fillMaxWidth()) {
            if (showMap) {
                screens.SaveableStateProvider("map") {
                    PlaceMap(api, onExpired) { onOpen(it.name, it.id) }
                }
            } else {
                screens.SaveableStateProvider("list") {
                    PlaceList(api, onExpired) { onOpen(it.name, it.placeId) }
                }
            }
        }
    }
}

@Composable
private fun PlaceList(api: ChromantisApi, onExpired: () -> Unit, onOpen: (PlaceEntry) -> Unit) {
    var draft by rememberSaveable { mutableStateOf("") }
    var name by rememberSaveable { mutableStateOf("") }
    var offset by rememberSaveable { mutableIntStateOf(0) }
    val focus = LocalFocusManager.current
    val filter = draft.trim()

    fun applyFilter(value: String) {
        if (value != name) {
            name = value
            offset = 0
        }
    }

    LaunchedEffect(filter) {
        if (filter != name) {
            delay(300)
            applyFilter(filter)
        }
    }

    Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        OutlinedTextField(
            value = draft,
            onValueChange = { if (it.codePointCount(0, it.length) <= 120) draft = it },
            modifier = Modifier.fillMaxWidth(),
            label = { Text(stringResource(R.string.place_filter_name)) },
            leadingIcon = { LibraryIcon(R.drawable.ic_search, Modifier.size(20.dp)) },
            trailingIcon = {
                if (draft.isNotEmpty()) {
                    IconButton(
                        onClick = {
                            draft = ""
                            applyFilter("")
                        }
                    ) {
                        Icon(
                            painterResource(R.drawable.ic_close),
                            contentDescription = stringResource(R.string.clear_folder_name),
                        )
                    }
                }
            },
            singleLine = true,
            shape = RoundedCornerShape(16.dp),
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions =
                KeyboardActions(
                    onSearch = {
                        applyFilter(filter)
                        focus.clearFocus()
                    }
                ),
        )

        key(name, offset) {
            // Register the saveable grid before loading so Back restores the page and scroll
            // together.
            val grid = rememberLazyGridState()
            val visibleKeys by
                remember(grid) {
                    derivedStateOf { grid.layoutInfo.visibleItemsInfo.map { it.key }.toSet() }
                }
            LoadContent(onExpired, load = { api.places(name, offset) }) { page ->
                if (page.items.isEmpty()) {
                    Box(Modifier.weight(1f).fillMaxWidth(), contentAlignment = Alignment.Center) {
                        Text(
                            stringResource(
                                if (name.isEmpty()) R.string.place_directory_empty
                                else R.string.place_filter_empty
                            ),
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            style = MaterialTheme.typography.bodyLarge,
                        )
                    }
                } else {
                    val minWidth = 144.dp * LocalDensity.current.fontScale.coerceAtLeast(1f)
                    LazyVerticalGrid(
                        columns = GridCells.Adaptive(minWidth),
                        state = grid,
                        modifier = Modifier.weight(1f),
                        contentPadding = PaddingValues(bottom = 12.dp),
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                        verticalArrangement = Arrangement.spacedBy(20.dp),
                    ) {
                        items(page.items, key = { it.directoryKey }) { place ->
                            PlaceTile(place, api, place.directoryKey in visibleKeys, onExpired) {
                                focus.clearFocus()
                                onOpen(place)
                            }
                        }
                    }
                }
                if (offset > 0 || page.nextOffset != null) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                        if (offset > 0) {
                            TextButton(onClick = { offset -= ChromantisApi.pageSize }) {
                                Text(stringResource(R.string.previous))
                            }
                        }
                        page.nextOffset?.let { next ->
                            TextButton(onClick = { offset = next }) {
                                Text(stringResource(R.string.next))
                            }
                        }
                    }
                }
            }
        }
    }
}

private val PlaceEntry.directoryKey: String
    get() = placeId?.let { "place:$it" } ?: "label:$name"

@Composable
internal fun PlaceTile(
    place: PlaceEntry,
    api: ChromantisApi,
    visible: Boolean,
    onExpired: () -> Unit,
    modifier: Modifier = Modifier,
    compact: Boolean = false,
    onOpen: () -> Unit,
) {
    var cover by remember(api, place.coverPath) { mutableStateOf<Bitmap?>(null) }
    LaunchedEffect(api, place.coverPath, visible) {
        if (visible && cover == null) {
            attempt { api.albumCover(place.coverPath) }
                .onSuccess { cover = it }
                .onFailure { if (it.hasStatus(401)) onExpired() }
        }
    }

    val shape = RoundedCornerShape(8.dp)
    val colors = MaterialTheme.colorScheme
    Column(
        modifier.fillMaxWidth().clip(shape).clickable(role = Role.Button, onClick = onOpen),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Box(
            Modifier.fillMaxWidth()
                .aspectRatio(4f / 3f)
                .clip(shape)
                .background(colors.primaryContainer),
            contentAlignment = Alignment.Center,
        ) {
            val image = cover
            if (image != null) {
                Image(
                    image.asImageBitmap(),
                    contentDescription = null,
                    modifier = Modifier.fillMaxSize().testTag("place-cover:${place.coverPath}"),
                    contentScale = ContentScale.Crop,
                )
            } else {
                Icon(
                    painterResource(R.drawable.ic_folder),
                    contentDescription = null,
                    modifier = Modifier.size(32.dp),
                    tint = colors.onPrimaryContainer,
                )
            }
        }
        Text(
            place.name,
            modifier = Modifier.padding(top = 4.dp),
            maxLines = if (compact) 2 else Int.MAX_VALUE,
            overflow = TextOverflow.Ellipsis,
            style =
                (if (compact) MaterialTheme.typography.bodyMedium
                    else MaterialTheme.typography.titleMedium)
                    .copy(lineBreak = LineBreak.Heading),
            fontWeight = FontWeight.SemiBold,
        )
        if (compact) return@Column
        val albums = pluralStringResource(R.plurals.album_count, place.albumCount, place.albumCount)
        val photos =
            pluralStringResource(R.plurals.place_photo_count, place.photoCount, place.photoCount)
        Text(
            stringResource(R.string.place_counts, albums, photos),
            style = MaterialTheme.typography.bodySmall,
            color = colors.onSurfaceVariant,
        )
        Text(
            if (place.firstYear == place.lastYear) place.firstYear.toString()
            else stringResource(R.string.place_year_range, place.firstYear, place.lastYear),
            style = MaterialTheme.typography.bodySmall,
            color = colors.onSurfaceVariant,
        )
    }
}
