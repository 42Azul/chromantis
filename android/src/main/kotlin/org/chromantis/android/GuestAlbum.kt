package org.chromantis.android

import android.graphics.Bitmap
import android.os.Build
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.itemsIndexed
import androidx.compose.foundation.lazy.grid.rememberLazyGridState
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import java.io.ByteArrayOutputStream
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private val Throwable.guestDenied: Boolean
    get() = hasStatus(401) || hasStatus(403) || hasStatus(404)

@Composable
internal fun GuestAlbum(link: GuestLink, onClose: () -> Unit) {
    var title by remember { mutableStateOf("") }
    var total by remember { mutableIntStateOf(0) }
    var photos by remember { mutableStateOf(emptyList<String>()) }
    var next by remember { mutableStateOf<Int?>(0) }
    var loading by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    var open by remember { mutableStateOf<Int?>(null) }
    var revoked by remember { mutableStateOf(false) }
    val grid = rememberLazyGridState()
    val scope = rememberCoroutineScope()
    fun more() {
        val offset = next ?: return
        if (loading || revoked) return
        loading = true
        failed = false
        scope.launch {
            attempt { link.page(offset) }
                .onSuccess {
                    title = albumDisplayTitle(it.title)
                    total = it.total
                    photos = photos + it.photos
                    next = it.next
                }
                .onFailure { if (it.guestDenied) revoked = true else failed = true }
            loading = false
        }
    }
    LaunchedEffect(link) { more() }
    val index = open
    BackHandler(onBack = onClose)
    if (revoked) {
        Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.Center) {
            Text(stringResource(R.string.guest_closed))
            TextButton(onClick = onClose) { Text(stringResource(R.string.back)) }
        }
        return
    }
    if (index != null) {
        val pager =
            rememberPagerState(initialPage = index) { photos.size + if (next == null) 0 else 1 }
        val current = pager.settledPage
        val zoom = remember(current) { PhotoZoomState() }
        var saving by remember(current) { mutableStateOf(false) }
        val canNavigate = !pager.isScrollInProgress && !saving
        LaunchedEffect(current) { if (current >= photos.lastIndex - 1 && !failed) more() }
        fun go(page: Int) {
            zoom.reset()
            scope.launch { pager.animateScrollToPage(page) }
        }
        fun backToGrid() {
            open = null
            grid.requestScrollToItem(current)
        }
        BackHandler(onBack = ::backToGrid)
        Column(Modifier.fillMaxSize()) {
            GuestHeading(stringResource(R.string.guest_position, current + 1, total), ::backToGrid)
            HorizontalPager(
                pager,
                Modifier.fillMaxWidth().weight(1f).testTag("guest-pager"),
                userScrollEnabled = !zoom.isZoomed && !saving,
            ) { page ->
                val photo = photos.getOrNull(page)
                if (photo == null) {
                    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        if (failed)
                            TextButton(onClick = ::more) { Text(stringResource(R.string.retry)) }
                        else CircularProgressIndicator()
                    }
                } else {
                    GuestPhoto(
                        link,
                        photo,
                        page,
                        onDenied = { revoked = true },
                        zoom = if (page == current) zoom else null,
                        active = page == current && canNavigate,
                        onSaving = { saving = it },
                    )
                }
            }
            Row(
                Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                TextButton(onClick = { go(current - 1) }, enabled = canNavigate && current > 0) {
                    Text(stringResource(R.string.previous))
                }
                TextButton(
                    onClick = { go(current + 1) },
                    enabled = canNavigate && current < pager.pageCount - 1,
                ) {
                    Text(stringResource(R.string.next))
                }
            }
        }
        return
    }
    Column(Modifier.fillMaxSize()) {
        GuestHeading(title.ifBlank { stringResource(R.string.guest_title) }, onClose)
        if (photos.isNotEmpty()) {
            Text(
                pluralStringResource(R.plurals.guest_count, total, total),
                Modifier.padding(vertical = 8.dp),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        LazyVerticalGrid(
            columns = GridCells.Adaptive(104.dp),
            state = grid,
            modifier = Modifier.fillMaxSize(),
            verticalArrangement = Arrangement.spacedBy(6.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            contentPadding = PaddingValues(bottom = 16.dp),
        ) {
            itemsIndexed(photos) { position, id ->
                GuestTile(link, id, position, onDenied = { revoked = true }) { open = position }
            }
            item(span = { GridItemSpan(maxLineSpan) }) {
                Column(
                    Modifier.fillMaxWidth().padding(vertical = 12.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    when {
                        loading -> CircularProgressIndicator()
                        failed -> {
                            Text(stringResource(R.string.guest_unavailable))
                            TextButton(onClick = ::more) { Text(stringResource(R.string.retry)) }
                        }
                        next != null ->
                            OutlinedButton(onClick = ::more) {
                                Text(stringResource(R.string.guest_more))
                            }
                        photos.isEmpty() -> Text(stringResource(R.string.guest_empty))
                    }
                }
            }
        }
    }
}

@Composable
private fun GuestHeading(title: String, back: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        BackButton(back)
        Text(
            title,
            modifier = Modifier.weight(1f).semantics { heading() },
            style = MaterialTheme.typography.headlineSmall,
            fontFamily = FontFamily.Serif,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
private fun GuestTile(
    link: GuestLink,
    id: String,
    position: Int,
    onDenied: () -> Unit,
    onOpen: () -> Unit,
) {
    var photo by remember(id) { mutableStateOf<Bitmap?>(null) }
    LaunchedEffect(link, id) {
        attempt { link.photo(id, preview = true) }
            .onSuccess { photo = it }
            .onFailure { if (it.guestDenied) onDenied() }
    }
    val label = stringResource(R.string.guest_photo, position + 1)
    Surface(
        modifier =
            Modifier.aspectRatio(1f)
                .clip(RoundedCornerShape(12.dp))
                .clickable(role = Role.Button, onClickLabel = label, onClick = onOpen),
        color = MaterialTheme.colorScheme.surfaceContainer,
    ) {
        val bitmap = photo
        if (bitmap == null) {
            Box(contentAlignment = Alignment.Center) {
                Icon(androidx.compose.ui.res.painterResource(R.drawable.ic_photo), label)
            }
        } else {
            Image(
                bitmap.asImageBitmap(),
                label,
                Modifier.fillMaxSize().testTag("guest-preview"),
                contentScale = ContentScale.Crop,
            )
        }
    }
}

@Composable
private fun GuestPhoto(
    link: GuestLink,
    id: String,
    position: Int,
    onDenied: () -> Unit,
    zoom: PhotoZoomState?,
    active: Boolean,
    onSaving: (Boolean) -> Unit,
) {
    var retry by remember(id) { mutableIntStateOf(0) }
    var failed by remember(id) { mutableStateOf(false) }
    var bitmap by remember(id) { mutableStateOf<Bitmap?>(null) }
    LaunchedEffect(link, id, retry) {
        failed = false
        attempt { link.photo(id, preview = false) }
            .onSuccess { bitmap = it }
            .onFailure { if (it.guestDenied) onDenied() else failed = true }
    }
    Column(
        Modifier.fillMaxSize(),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        val photo = bitmap
        when {
            failed -> {
                Text(stringResource(R.string.guest_photo_unavailable))
                TextButton(onClick = { retry++ }) { Text(stringResource(R.string.retry)) }
            }
            photo == null -> CircularProgressIndicator()
            else -> {
                val label = stringResource(R.string.guest_photo, position + 1)
                Box(Modifier.fillMaxWidth().weight(1f)) {
                    if (zoom != null) ZoomablePhoto(photo, label, zoom, active)
                    else
                        Image(
                            photo.asImageBitmap(),
                            label,
                            Modifier.fillMaxSize(),
                            contentScale = ContentScale.Fit,
                        )
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    if (zoom != null) PhotoZoomControl(zoom, active)
                    else Spacer(Modifier.size(48.dp))
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                        val context = LocalContext.current
                        val scope = rememberCoroutineScope()
                        var saving by remember(id) { mutableStateOf(false) }
                        var feedback by remember(id) { mutableIntStateOf(0) }
                        Button(
                            enabled = active && !saving && feedback != R.string.guest_saved,
                            onClick = {
                                saving = true
                                onSaving(true)
                                scope.launch {
                                    feedback =
                                        attempt {
                                                val jpeg =
                                                    withContext(Dispatchers.Default) {
                                                        val out = ByteArrayOutputStream()
                                                        check(
                                                            photo.compress(
                                                                Bitmap.CompressFormat.JPEG,
                                                                92,
                                                                out,
                                                            )
                                                        )
                                                        out.toByteArray()
                                                    }
                                                saveOriginal(
                                                    context.contentResolver,
                                                    "foto-${position + 1}.jpg",
                                                    jpeg,
                                                )
                                            }
                                            .fold(
                                                onSuccess = { R.string.guest_saved },
                                                onFailure = { R.string.guest_save_failed },
                                            )
                                    saving = false
                                    onSaving(false)
                                }
                            },
                        ) {
                            Text(
                                stringResource(if (feedback == 0) R.string.guest_save else feedback)
                            )
                        }
                    }
                }
            }
        }
    }
}
