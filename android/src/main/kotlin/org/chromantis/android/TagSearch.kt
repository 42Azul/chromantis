package org.chromantis.android

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp

@Composable
internal fun TagSearch(
    api: ChromantisApi,
    onExpired: () -> Unit,
    onOpenAlbum: (Entry) -> Unit,
    onOpenPhoto: (Page, EntryPage) -> Unit,
    bookmarks: List<PhotoSearchBookmark>,
    onSaveBookmark: ((PhotoSearchBookmark, Boolean) -> Unit)?,
    initialSource: TagSource,
    initialTag: String?,
    visualPage: TagCatalogPage?,
    onExit: () -> Unit,
) {
    var source by rememberSaveable { mutableStateOf(initialSource) }
    var visualAvailable by rememberSaveable {
        mutableStateOf(visualPage?.visualAvailable == true || initialSource == TagSource.VISUAL)
    }
    var draft by rememberSaveable { mutableStateOf("") }
    var name by rememberSaveable { mutableStateOf("") }
    var selected by rememberSaveable { mutableStateOf(initialTag) }
    var reopened by rememberSaveable { mutableStateOf<String?>(null) }
    val tag = selected
    // Keep the current catalog page and scroll position when returning from exact results.
    val catalogState = key(source, name) { rememberSaveableStateHolder() }
    val focus = LocalFocusManager.current
    fun applyFilter() {
        focus.clearFocus()
        name = draft.trim()
    }
    val back = { if (tag == null) onExit() else selected = null }
    BackHandler(onBack = back)
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val filterHeight = maxHeight * .64f
        Column(Modifier.fillMaxSize()) {
            Row(
                Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                TextButton(onClick = back) {
                    LibraryIcon(R.drawable.ic_back)
                    Text(stringResource(R.string.back))
                }
                if (tag == null)
                    Text(
                        stringResource(R.string.search_tags),
                        style = MaterialTheme.typography.titleLarge,
                    )
            }
            if (tag == null) {
                Column(
                    Modifier.fillMaxWidth()
                        .heightIn(max = filterHeight)
                        .verticalScroll(rememberScrollState())
                ) {
                    bookmarks.forEach { bookmark ->
                        Row(
                            Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            TextButton(
                                modifier = Modifier.weight(1f),
                                onClick = {
                                    source = TagSource.MANUAL
                                    reopened = bookmark.encode()
                                    selected = bookmark.tag
                                },
                            ) {
                                Column {
                                    val title =
                                        if (bookmark.personFirst) bookmark.person else bookmark.tag
                                    Text(stringResource(R.string.reopen_photo_search, title))
                                    val otherFilter =
                                        if (bookmark.personFirst) bookmark.tag else bookmark.person
                                    val filters =
                                        listOfNotNull(
                                            otherFilter.takeIf { it.isNotBlank() },
                                            bookmark.year?.toString(),
                                        )
                                    if (filters.isNotEmpty()) Text(filters.joinToString(" · "))
                                }
                            }
                            if (onSaveBookmark != null) {
                                TextButton(onClick = { onSaveBookmark(bookmark, true) }) {
                                    Text(stringResource(R.string.forget_photo_search))
                                }
                            }
                        }
                    }
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        for (choice in TagSource.entries) {
                            if (choice == TagSource.VISUAL && !visualAvailable) continue
                            val label =
                                when (choice) {
                                    TagSource.ALBUM -> R.string.album_tag_catalog
                                    TagSource.MANUAL -> R.string.photo_tag_catalog
                                    TagSource.VISUAL -> R.string.visual_tag_catalog
                                }
                            FilterChip(
                                selected = source == choice,
                                onClick = {
                                    if (source != choice) {
                                        focus.clearFocus()
                                        source = choice
                                        draft = ""
                                        name = ""
                                    }
                                },
                                label = { Text(stringResource(label)) },
                            )
                        }
                    }
                    if (source != TagSource.ALBUM) {
                        Text(
                            stringResource(
                                if (source == TagSource.VISUAL) R.string.visual_tag_help
                                else R.string.manual_tag_help
                            ),
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            style = MaterialTheme.typography.bodyMedium,
                        )
                    }
                    OutlinedTextField(
                        value = draft,
                        onValueChange = { if (it.length <= 80) draft = it },
                        label = { Text(stringResource(R.string.tag_name_filter)) },
                        shape = RoundedCornerShape(18.dp),
                        trailingIcon = {
                            TextButton(
                                onClick = ::applyFilter,
                                modifier = Modifier.padding(end = 4.dp),
                            ) {
                                Text(stringResource(R.string.filter_tags))
                            }
                        },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                        keyboardActions = KeyboardActions(onSearch = { applyFilter() }),
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }
            Box(Modifier.weight(1f)) {
                key(source, name, tag) {
                    if (tag == null) {
                        catalogState.SaveableStateProvider("catalog") {
                            EntryScreen(
                                load = { offset ->
                                    val page =
                                        if (
                                            source == TagSource.VISUAL &&
                                                name.isEmpty() &&
                                                offset == 0 &&
                                                visualPage != null
                                        )
                                            visualPage
                                        else api.tagCatalog(source, name, offset)
                                    visualAvailable = page.visualAvailable
                                    EntryPage(
                                        page.items.map {
                                            val label =
                                                if (source == TagSource.ALBUM)
                                                    albumTagLabel(it.label)
                                                else it.label
                                            Entry("$label · ${it.count}", it.label)
                                        },
                                        page.nextOffset,
                                    )
                                },
                                onExpired = onExpired,
                                onOpen = {
                                    reopened = null
                                    selected = it.path
                                },
                                tagList = true,
                            )
                        }
                    } else if (source == TagSource.VISUAL) {
                        Column(
                            Modifier.fillMaxSize(),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            Text(
                                stringResource(R.string.visual_tag_results, tag),
                                style = MaterialTheme.typography.titleLarge,
                            )
                            EntryScreen(
                                photos =
                                    PhotoGrid(api, PhotoFeed(FeedKind.AUTOMATIC, tag), onOpenPhoto),
                                onExpired = onExpired,
                                allowExportSelection = true,
                            )
                        }
                    } else if (source == TagSource.MANUAL) {
                        Column(Modifier.fillMaxSize()) {
                            val bookmark = PhotoSearchBookmark.decode(reopened)
                            ConfirmedPhotoSearch(
                                api,
                                onExpired,
                                exactTag = tag.takeUnless { bookmark?.personFirst == true },
                                initialBookmark = bookmark,
                                onSaveBookmark =
                                    onSaveBookmark?.let { save ->
                                        { bookmark -> save(bookmark, false) }
                                    },
                                onOpen = onOpenPhoto,
                            )
                        }
                    } else {
                        AlbumSearch(
                            api = api,
                            onExpired = onExpired,
                            onOpenPhoto = onOpenPhoto,
                            onOpen = onOpenAlbum,
                            tag = tag,
                        )
                    }
                }
            }
        }
    }
}
