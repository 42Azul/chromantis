package org.chromantis.android

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.rememberTransformableState
import androidx.compose.foundation.gestures.transformable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

private const val pageSize = ChromantisApi.pageSize

@Composable
internal fun FamilyViewer(
    api: ChromantisApi,
    screen: Page,
    grid: EntryPage?,
    onExpired: () -> Unit,
    onClose: () -> Unit,
    albumTitle: String?,
    onPhoto: (Page, EntryPage) -> Unit,
    onTag: (String) -> Unit,
    onAlbum: (Entry) -> Unit,
) {
    val start = remember { requireNotNull(screen.photo) }
    val opened = remember { screen.path }
    val feed = start.feed
    val pages = remember {
        mutableStateMapOf<Int, EntryPage>().apply {
            if (
                grid?.entries?.getOrNull(start.index - start.offset)?.path == opened && grid != null
            )
                put(start.offset, grid)
        }
    }
    val errors = remember { mutableStateMapOf<Int, Int>() }
    var revision by remember { mutableIntStateOf(0) }
    val scope = rememberCoroutineScope()
    val pager =
        rememberPagerState(initialPage = start.index) {
            val last = pages.maxByOrNull { it.key }
            if (last == null) start.index + 1
            else last.key + last.value.entries.size + (if (last.value.nextOffset != null) 1 else 0)
        }
    val current = pager.settledPage
    val offset = current - current % pageSize
    val page = pages[offset]
    val entry = page?.entries?.getOrNull(current - offset)
    val stationary = !pager.isScrollInProgress
    var zoom by remember(current) { mutableFloatStateOf(1f) }
    var ready by remember(current) { mutableStateOf(false) }
    var transferring by remember(current) { mutableStateOf(false) }
    val canNavigate = stationary && pages.isNotEmpty() && !transferring
    val total =
        pages
            .maxByOrNull { it.key }
            ?.takeIf { it.value.nextOffset == null }
            ?.let { it.key + it.value.entries.size }

    // Load only nearby metadata. The large image is requested for the settled page alone.
    val requested =
        when {
            page == null -> offset
            current - offset < 2 && offset > 0 -> offset - pageSize
            current - offset >= page.entries.size - 2 -> page.nextOffset
            else -> null
        }
    LaunchedEffect(requested, revision) {
        if (requested == null || requested in pages || requested in errors) return@LaunchedEffect
        attempt { feed.load(api, requested) }
            .onSuccess { batch ->
                // A reordered search after recreation must never quietly open a different photo.
                if (
                    batch.entries.isEmpty() ||
                        pages.isEmpty() &&
                            batch.entries.getOrNull(start.index - start.offset)?.path != opened
                ) {
                    errors[requested] = R.string.content_unavailable
                } else {
                    pages[requested] = batch
                    pages.keys
                        .filter { kotlin.math.abs(it - offset) > pageSize }
                        .forEach { pages.remove(it) }
                }
            }
            .onFailure {
                if (it.hasStatus(401)) onExpired() else errors[requested] = errorLabel(it)
            }
    }
    LaunchedEffect(current, entry) {
        if (entry != null && page != null && current != screen.photo?.index) {
            onPhoto(
                Page(Level.ORIGINAL, entry.title, entry.path, PhotoPosition(feed, current)),
                page,
            )
        }
    }
    val tags =
        if (entry == null) emptyList()
        else
            rememberTags(api, entry.path, onExpired) {
                api.photoTags(listOf(entry.path)).singleOrNull()?.tags.orEmpty().sorted()
            }
    fun go(index: Int) {
        zoom = 1f
        scope.launch { pager.animateScrollToPage(index) }
    }
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val short = maxHeight < 420.dp && maxWidth >= 540.dp
        val controlsHeight = maxHeight * .42f
        val controls: @Composable () -> Unit = {
            Column(
                Modifier.fillMaxWidth().verticalScroll(rememberScrollState()),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceEvenly,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    IconButton(
                        enabled = canNavigate && current > 0,
                        onClick = { go(current - 1) },
                    ) {
                        Icon(
                            painterResource(R.drawable.ic_back),
                            stringResource(R.string.gallery_previous),
                        )
                    }
                    Text(
                        if (total == null) stringResource(R.string.gallery_position, current + 1)
                        else stringResource(R.string.guest_position, current + 1, total),
                        style = MaterialTheme.typography.labelLarge,
                    )
                    IconButton(
                        enabled = canNavigate && current < pager.pageCount - 1,
                        onClick = { go(current + 1) },
                    ) {
                        Icon(
                            painterResource(R.drawable.ic_back),
                            stringResource(R.string.gallery_next),
                            Modifier.rotate(180f),
                        )
                    }
                }
                if (entry != null) {
                    MatchDetails(entry)
                    key(entry.path) {
                        TagShortcuts(
                            tags,
                            R.string.search_photo_by_tag,
                            enabled = canNavigate,
                            onOpen = onTag,
                        )
                    }
                    Box(Modifier.heightIn(min = 60.dp)) {
                        if (ready)
                            OriginalActions(
                                api,
                                entry.path,
                                onExpired,
                                enabled = stationary,
                                onTransfer = { transferring = it },
                            )
                    }
                }
            }
        }
        val pictures: @Composable (Modifier) -> Unit = { modifier ->
            HorizontalPager(
                state = pager,
                modifier =
                    modifier
                        .clip(RoundedCornerShape(10.dp))
                        .background(MaterialTheme.colorScheme.surfaceContainer)
                        .testTag("family-pager"),
                userScrollEnabled = zoom <= 1f && pages.isNotEmpty() && !transferring,
            ) { index ->
                val base = index - index % pageSize
                val item = pages[base]?.entries?.getOrNull(index - base)
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    when {
                        item == null -> {
                            val error = errors[base]
                            if (error == null) CircularProgressIndicator()
                            else
                                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                    Text(stringResource(error))
                                    TextButton(
                                        onClick = {
                                            errors.remove(base)
                                            revision++
                                        }
                                    ) {
                                        Text(stringResource(R.string.retry))
                                    }
                                }
                        }
                        index != current -> {
                            if (pages[base]?.hasThumbnails == true)
                                Thumbnail(
                                    api,
                                    item,
                                    onExpired,
                                    Modifier.fillMaxSize(),
                                    ContentScale.Fit,
                                )
                        }
                        else ->
                            key(item.path) {
                                ViewerPhoto(api, item, onExpired, zoom, { zoom = it }) {
                                    ready = true
                                }
                            }
                    }
                }
            }
        }
        Column(Modifier.fillMaxSize()) {
            Row(
                Modifier.fillMaxWidth().padding(vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                BackButton(onClose)
                Column(Modifier.weight(1f)) {
                    val title = albumTitle ?: entry?.albumTitle
                    if (title != null) {
                        val parent = entry?.albumPath
                        val open =
                            stringResource(R.string.gallery_open_album, albumDisplayTitle(title))
                        TextButton(
                            enabled = canNavigate && (albumTitle != null || parent != null),
                            onClick = {
                                if (albumTitle != null) onClose()
                                else if (parent != null) onAlbum(Entry(title, parent))
                            },
                            contentPadding = PaddingValues(horizontal = 4.dp),
                        ) {
                            Text(
                                if (albumTitle != null) albumDisplayTitle(title) else open,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        }
                    }
                    Text(
                        entry?.title ?: stringResource(R.string.gallery_position, current + 1),
                        Modifier.padding(horizontal = 4.dp).semantics { heading() },
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        style = MaterialTheme.typography.titleMedium,
                    )
                }
                PhotoZoomControl(zoom, stationary && ready) { zoom = it }
            }
            if (short) {
                Row(Modifier.fillMaxSize(), verticalAlignment = Alignment.CenterVertically) {
                    pictures(Modifier.weight(1f).fillMaxHeight())
                    Box(Modifier.width(216.dp)) { controls() }
                }
            } else {
                pictures(Modifier.weight(1f).fillMaxWidth())
                Box(Modifier.heightIn(max = controlsHeight)) { controls() }
            }
        }
    }
}

@Composable
private fun ViewerPhoto(
    api: ChromantisApi,
    item: Entry,
    onExpired: () -> Unit,
    zoom: Float,
    onZoom: (Float) -> Unit,
    onReady: () -> Unit,
) {
    var revision by remember { mutableIntStateOf(0) }
    var result by remember(revision) { mutableStateOf<Result<Bitmap>?>(null) }
    LaunchedEffect(revision) {
        val loaded = attempt { api.photo(item.path) }
        if (loaded.exceptionOrNull()?.hasStatus(401) == true) {
            onExpired()
            return@LaunchedEffect
        }
        result = loaded
        if (loaded.isSuccess) onReady()
    }
    val current = result
    if (current == null) {
        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            val preview = remember { api.cachedThumbnail(item) }
            if (preview != null) {
                Image(
                    preview.asImageBitmap(),
                    item.title,
                    Modifier.fillMaxSize(),
                    contentScale = ContentScale.Fit,
                )
                LinearProgressIndicator(Modifier.fillMaxWidth().align(Alignment.BottomCenter))
            } else CircularProgressIndicator()
        }
    } else
        current.fold(
            onSuccess = { ZoomablePhoto(it, item.title, zoom, onZoom) },
            onFailure = {
                val message = originalErrorLabel(it)
                Column(
                    Modifier.verticalScroll(rememberScrollState()).padding(16.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Text(stringResource(message))
                    if (message != R.string.original_size_limit) {
                        TextButton(onClick = { revision++ }) {
                            Text(stringResource(R.string.retry))
                        }
                    }
                }
            },
        )
}

@Composable
private fun MatchDetails(entry: Entry) {
    if (entry.matchSources.isEmpty()) return
    val sources = buildList {
        if ("person" in entry.matchSources) add(stringResource(R.string.search_by_person))
        if ("manual" in entry.matchSources) add(stringResource(R.string.search_by_manual_tag))
        if ("visual" in entry.matchSources) add(stringResource(R.string.search_by_visual_tag))
        if ("filename" in entry.matchSources) add(stringResource(R.string.search_by_filename))
        if ("album" in entry.matchSources) add(stringResource(R.string.search_album_context))
    }
    Text(
        (listOfNotNull(entry.eventDate?.let(::readableDate), entry.place) + sources).joinToString(
            " · "
        ),
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

@Composable
internal fun PhotoZoomControl(zoom: Float, enabled: Boolean, onZoom: (Float) -> Unit) {
    IconButton(enabled = enabled, onClick = { onZoom(if (zoom > 1f) 1f else 2f) }) {
        Icon(
            painterResource(if (zoom > 1f) R.drawable.ic_fit else R.drawable.ic_zoom),
            stringResource(if (zoom > 1f) R.string.gallery_fit else R.string.gallery_zoom),
        )
    }
}

@Composable
internal fun ZoomablePhoto(bitmap: Bitmap, label: String, zoom: Float, onZoom: (Float) -> Unit) {
    var pan by remember(bitmap) { mutableStateOf(Offset.Zero) }
    var viewport by remember { mutableStateOf(IntSize.Zero) }
    fun bounded(target: Offset, scale: Float): Offset {
        val fit =
            minOf(
                viewport.width.toFloat() / bitmap.width,
                viewport.height.toFloat() / bitmap.height,
            )
        val dx = ((bitmap.width * fit * scale - viewport.width) / 2f).coerceAtLeast(0f)
        val dy = ((bitmap.height * fit * scale - viewport.height) / 2f).coerceAtLeast(0f)
        return Offset(target.x.coerceIn(-dx, dx), target.y.coerceIn(-dy, dy))
    }
    val gesture = rememberTransformableState { magnification, movement, _ ->
        val target = (zoom * magnification).coerceIn(1f, 4f)
        pan = bounded(pan + movement, target)
        onZoom(target)
    }
    LaunchedEffect(zoom) { if (zoom <= 1f) pan = Offset.Zero }
    Image(
        bitmap.asImageBitmap(),
        label,
        Modifier.fillMaxSize()
            .onSizeChanged { viewport = it }
            .transformable(gesture, canPan = { zoom > 1f })
            .pointerInput(bitmap, zoom > 1f) {
                detectTapGestures(
                    onDoubleTap = { point ->
                        val target = if (zoom > 1f) 1f else 2f
                        pan = bounded(Offset(size.width / 2f, size.height / 2f) - point, target)
                        onZoom(target)
                    }
                )
            }
            .graphicsLayer {
                scaleX = zoom
                scaleY = zoom
                translationX = pan.x
                translationY = pan.y
            },
        contentScale = ContentScale.Fit,
    )
}
