package org.chromantis.android

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

@Composable
internal fun AlbumSearch(
    api: ChromantisApi,
    onExpired: () -> Unit,
    onOpenPhoto: (Page, EntryPage) -> Unit,
    onOpen: (Entry) -> Unit,
    tag: String? = null,
    onPeople: () -> Unit = {},
    onPlaces: () -> Unit = {},
    onMap: () -> Unit = {},
    onPlace: (PlaceEntry) -> Unit = {},
    focusSearch: Boolean = false,
    onSearchFocused: () -> Unit = {},
    photoSearchBookmarks: List<PhotoSearchBookmark> = emptyList(),
    onSavePhotoSearch: ((PhotoSearchBookmark, Boolean) -> Unit)? = null,
) {
    var draft by rememberSaveable { mutableStateOf("") }
    var query by rememberSaveable { mutableStateOf<String?>(if (tag == null) null else "") }
    var refinement by rememberSaveable { mutableStateOf("") }
    var refining by rememberSaveable { mutableStateOf(false) }
    var showingPhotos by rememberSaveable { mutableStateOf(tag == null) }
    var supportsPhotos by rememberSaveable { mutableStateOf(true) }
    var catalog by rememberSaveable { mutableStateOf<TagSource?>(null) }
    var firstTag by rememberSaveable { mutableStateOf<String?>(null) }
    var visualPage by remember(api) { mutableStateOf<TagCatalogPage?>(null) }
    var choices by remember { mutableStateOf(emptyList<Entry>()) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<Int?>(null) }
    val scope = rememberCoroutineScope()
    val focus = LocalFocusManager.current

    fun start(text: String) {
        focus.clearFocus()
        draft = text
        query = text.takeIf { it.isNotBlank() }
        showingPhotos = supportsPhotos
        refining = false
        refinement = ""
        error = null
    }

    fun refine(text: String) {
        if (busy || text.isBlank()) return
        focus.clearFocus()
        busy = true
        error = null
        scope.launch {
            attempt { api.refineAlbums(query.orEmpty(), text.trim(), tag) }
                .onSuccess { result ->
                    choices = result.choices
                    result.query?.let {
                        query = it
                        refinement = ""
                    }
                    refining = false
                }
                .onFailure {
                    if (it.hasStatus(401)) onExpired()
                    else
                        error =
                            if (it.hasStatus(400)) R.string.invalid_refinement else errorLabel(it)
                }
            busy = false
        }
    }

    val initialCatalog = catalog
    BackHandler(enabled = tag == null && query != null && initialCatalog == null && !busy) {
        start("")
    }
    if (initialCatalog != null && !focusSearch) {
        TagSearch(
            api,
            onExpired,
            onOpen,
            onOpenPhoto,
            photoSearchBookmarks,
            onSavePhotoSearch,
            initialCatalog,
            firstTag,
            visualPage,
        ) {
            catalog = null
            firstTag = null
        }
        return
    }
    val active = query
    Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        if (tag != null) {
            Text(
                stringResource(R.string.exact_tag_results, albumTagLabel(tag)),
                style = MaterialTheme.typography.titleLarge,
            )
            SearchField(
                refinement,
                { refinement = it },
                true,
                !busy,
                onSubmit = { refine(refinement) },
            )
        } else {
            val searchField = remember { FocusRequester() }
            LaunchedEffect(focusSearch) {
                if (focusSearch) {
                    catalog = null
                    firstTag = null
                    searchField.requestFocus()
                    onSearchFocused()
                }
            }
            SearchField(
                draft,
                {
                    if (it != draft) {
                        draft = it
                        query = null
                        error = null
                    }
                },
                false,
                !busy,
                modifier = Modifier.focusRequester(searchField),
                onClear = { start("") },
                onSubmit = { start(draft.trim()) },
            )
        }
        if (busy) LinearProgressIndicator(Modifier.fillMaxWidth())
        if (!refining)
            error?.let { Text(stringResource(it), color = MaterialTheme.colorScheme.error) }
        if (active == null) {
            Discover(
                api,
                onExpired,
                onPeople = {
                    focus.clearFocus()
                    onPeople()
                },
                visualPage = visualPage,
                onVisualPage = { visualPage = it },
                onTags = { source, label ->
                    focus.clearFocus()
                    firstTag = label
                    catalog = source
                },
                onPlaces = {
                    focus.clearFocus()
                    onPlaces()
                },
                onMap = {
                    focus.clearFocus()
                    onMap()
                },
                onPlace = {
                    focus.clearFocus()
                    onPlace(it)
                },
            )
        } else {
            if (tag == null) {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (supportsPhotos) {
                        FilterChip(
                            selected = showingPhotos,
                            onClick = { showingPhotos = true },
                            label = { Text(stringResource(R.string.search_photos)) },
                        )
                    }
                    FilterChip(
                        selected = !showingPhotos,
                        onClick = { showingPhotos = false },
                        label = { Text(stringResource(R.string.album_tag_catalog)) },
                    )
                    TextButton(
                        onClick = {
                            refining = true
                            error = null
                        },
                        enabled = !busy,
                    ) {
                        Text(stringResource(R.string.refine))
                    }
                }
            }
            val photos = tag == null && showingPhotos
            // Each result type keeps its own page and scroll state when switching tabs.
            key(active) {
                val views = rememberSaveableStateHolder()
                Box(Modifier.weight(1f)) {
                    views.SaveableStateProvider(if (photos) "photos" else "albums") {
                        EntryScreen(
                            folderApi = api.takeUnless { photos },
                            photos =
                                if (photos)
                                    PhotoGrid(api, PhotoFeed(FeedKind.WORDS, active), onOpenPhoto) {
                                        supportsPhotos = false
                                        showingPhotos = false
                                    }
                                else null,
                            allowExportSelection = photos,
                            load =
                                if (photos) null
                                else
                                    ({ offset ->
                                        api.albums(
                                            active,
                                            offset,
                                            includeFilters = true,
                                            tag = tag.orEmpty(),
                                        )
                                    }),
                            onExpired = onExpired,
                            onOpen = onOpen,
                            emptyMessage =
                                if (tag != null) null
                                else
                                    stringResource(
                                        if (photos) R.string.search_no_photos
                                        else R.string.search_no_albums,
                                        draft,
                                    ),
                            header = { page ->
                                page.searchFilters?.let { filters ->
                                    AlbumFilterChips(filters.active, enabled = !busy) { filter ->
                                        query =
                                            filter.without.takeIf { tag != null || it.isNotBlank() }
                                        draft = filters.text
                                        refinement = ""
                                        error = null
                                    }
                                }
                            },
                        )
                    }
                }
            }
        }
    }
    if (refining) {
        val close = {
            refining = false
            refinement = ""
            error = null
        }
        AlertDialog(
            onDismissRequest = { if (!busy) close() },
            title = { Text(stringResource(R.string.refine_hint)) },
            text = {
                Column(
                    Modifier.verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Text(stringResource(R.string.refine_search_help))
                    SearchField(
                        refinement,
                        { refinement = it },
                        true,
                        !busy,
                        onSubmit = { refine(refinement) },
                    )
                    error?.let { Text(stringResource(it), color = MaterialTheme.colorScheme.error) }
                }
            },
            confirmButton = {
                TextButton(onClick = close, enabled = !busy) {
                    Text(stringResource(R.string.cancel))
                }
            },
        )
    }
    if (choices.isNotEmpty()) {
        AlbumChoiceDialog(choices, { choices = emptyList() }) { album ->
            choices = emptyList()
            refine("álbum ${album.path}")
        }
    }
}

@Composable
private fun SearchField(
    value: String,
    onChange: (String) -> Unit,
    refine: Boolean,
    enabled: Boolean,
    modifier: Modifier = Modifier,
    onClear: (() -> Unit)? = null,
    onSubmit: () -> Unit,
) {
    val action = stringResource(if (refine) R.string.refine else R.string.search)
    OutlinedTextField(
        value = value,
        onValueChange = { if (it.length <= 200) onChange(it) },
        label = {
            Text(stringResource(if (refine) R.string.refine_hint else R.string.search_hint))
        },
        supportingText =
            if (!refine && value.isBlank()) ({ Text(stringResource(R.string.search_example)) })
            else null,
        singleLine = true,
        enabled = enabled,
        shape = RoundedCornerShape(24.dp),
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
        keyboardActions = KeyboardActions(onSearch = { if (value.isNotBlank()) onSubmit() }),
        modifier = modifier.fillMaxWidth(),
        trailingIcon = {
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (onClear != null && value.isNotEmpty()) {
                    IconButton(onClick = onClear, enabled = enabled) {
                        Icon(
                            painterResource(R.drawable.ic_close),
                            stringResource(R.string.new_search),
                        )
                    }
                }
                IconButton(onClick = onSubmit, enabled = enabled && value.isNotBlank()) {
                    Icon(painterResource(R.drawable.ic_search), action)
                }
            }
        },
    )
}

@Composable
private fun Discover(
    api: ChromantisApi,
    onExpired: () -> Unit,
    onPeople: () -> Unit,
    visualPage: TagCatalogPage?,
    onVisualPage: (TagCatalogPage) -> Unit,
    onTags: (TagSource, String?) -> Unit,
    onPlaces: () -> Unit,
    onMap: () -> Unit,
    onPlace: (PlaceEntry) -> Unit,
) {
    var places by remember(api) { mutableStateOf<List<PlaceEntry>>(emptyList()) }
    var available by remember(api) { mutableStateOf(true) }
    LaunchedEffect(api) {
        // The optional catalog is absent on older servers and when visual search is disabled.
        if (visualPage == null) {
            attempt { api.tagCatalog(TagSource.VISUAL, "", 0) }
                .onSuccess(onVisualPage)
                .onFailure { if (it.hasStatus(401)) onExpired() }
        }
    }
    LaunchedEffect(api) {
        attempt { api.places("", 0) }
            .onSuccess { places = it.items.take(3) }
            .onFailure {
                if (it.hasStatus(401)) onExpired()
                if (it is PlaceDirectoryUnsupported) available = false
            }
    }
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(bottom = 16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        if (available) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                DiscoveryLink(
                    R.drawable.ic_place,
                    R.string.places,
                    onPlaces,
                    Modifier.weight(1f),
                    more =
                        if (places.isNotEmpty() && LocalDensity.current.fontScale <= 1.2f)
                            R.string.places_show_all
                        else null,
                )
                Spacer(Modifier.width(10.dp))
                FilledTonalButton(
                    onClick = onMap,
                    contentPadding = PaddingValues(horizontal = 16.dp),
                ) {
                    Text(stringResource(R.string.place_map_view))
                }
            }
            if (places.isNotEmpty()) {
                Row(
                    Modifier.fillMaxWidth()
                        .horizontalScroll(rememberScrollState())
                        .padding(bottom = 8.dp),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    places.forEach { place ->
                        PlaceTile(
                            place,
                            api,
                            visible = true,
                            onExpired = onExpired,
                            compact = true,
                            modifier =
                                Modifier.width(
                                    146.dp * LocalDensity.current.fontScale.coerceIn(1f, 1.4f)
                                ),
                        ) {
                            onPlace(place)
                        }
                    }
                }
            }
        }
        FlowRow(
            Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
            maxItemsInEachRow = if (LocalDensity.current.fontScale > 1.2f) 1 else 2,
        ) {
            DiscoveryButton(
                R.drawable.ic_people,
                R.string.people_directory,
                Modifier.weight(1f),
                onPeople,
            )
            DiscoveryButton(R.drawable.ic_tag, R.string.search_tags, Modifier.weight(1f)) {
                onTags(TagSource.ALBUM, null)
            }
        }
        if (visualPage?.visualAvailable == true && visualPage.items.isNotEmpty()) {
            Column {
                DiscoveryLink(
                    R.drawable.ic_photo,
                    R.string.discover_visual_tags,
                    { onTags(TagSource.VISUAL, null) },
                    more = R.string.show_all_tags,
                )
                Text(
                    stringResource(R.string.visual_tag_help),
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    style = MaterialTheme.typography.bodyMedium,
                )
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    for (item in visualPage.items.sortedByDescending { it.count }.take(5)) {
                        AssistChip(
                            onClick = { onTags(TagSource.VISUAL, item.label) },
                            label = { Text(item.label.replaceFirstChar { it.titlecase() }) },
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun DiscoveryButton(icon: Int, title: Int, modifier: Modifier, onClick: () -> Unit) {
    Surface(
        onClick = onClick,
        modifier = modifier,
        shape = MaterialTheme.shapes.large,
        color = MaterialTheme.colorScheme.surfaceContainer,
    ) {
        Row(
            Modifier.heightIn(min = 60.dp).padding(horizontal = 12.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(painterResource(icon), null, tint = MaterialTheme.colorScheme.primary)
            Text(stringResource(title), style = MaterialTheme.typography.titleMedium)
        }
    }
}

@Composable
private fun DiscoveryLink(
    icon: Int,
    title: Int,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    more: Int? = null,
) {
    Row(
        modifier
            .fillMaxWidth()
            .heightIn(min = 56.dp)
            .clickable(role = Role.Button, onClick = onClick)
            .padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Icon(painterResource(icon), null, tint = MaterialTheme.colorScheme.primary)
        Text(
            stringResource(title),
            Modifier.weight(1f),
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold,
        )
        if (more != null)
            Text(
                stringResource(more),
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.primary,
            )
    }
}

@Composable
private fun AlbumChoiceDialog(
    choices: List<Entry>,
    onDismiss: () -> Unit,
    onChoose: (Entry) -> Unit,
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(stringResource(R.string.choose_album)) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                choices.forEach { album ->
                    TextButton(modifier = Modifier.fillMaxWidth(), onClick = { onChoose(album) }) {
                        Column(Modifier.weight(1f)) {
                            Text(albumDisplayTitle(album.title), fontWeight = FontWeight.SemiBold)
                            Text(
                                album.path,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text(stringResource(R.string.back)) } },
    )
}

@Composable
private fun AlbumFilterChips(
    filters: List<AlbumFilter>,
    enabled: Boolean,
    onRemove: (AlbumFilter) -> Unit,
) {
    if (filters.isEmpty()) return
    Row(
        Modifier.horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        filters.forEach { filter ->
            val label =
                when (filter.kind) {
                    "year" -> stringResource(R.string.filter_year, filter.label)
                    "person" -> stringResource(R.string.filter_person, filter.label)
                    "album" -> stringResource(R.string.filter_album, filter.label)
                    else -> filter.label
                }
            val description = stringResource(R.string.remove_search_filter, label)
            AssistChip(
                onClick = { onRemove(filter) },
                label = {
                    Text(
                        label,
                        Modifier.widthIn(max = 220.dp),
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                },
                trailingIcon = { LibraryIcon(R.drawable.ic_close, Modifier.size(16.dp)) },
                enabled = enabled,
                modifier = Modifier.semantics { contentDescription = description },
            )
        }
    }
}
