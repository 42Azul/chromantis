package org.chromantis.android

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import java.time.LocalDate
import java.time.Month
import java.time.MonthDay
import java.time.format.DateTimeFormatter
import java.time.format.TextStyle
import java.util.Locale
import kotlinx.coroutines.launch

private val anniversaryLocale = Locale.forLanguageTag("es")
private val anniversaryDateFormat = DateTimeFormatter.ofPattern("d 'de' MMMM", anniversaryLocale)

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun AnniversaryBrowser(
    api: ChromantisApi,
    monthDay: String,
    onExpired: () -> Unit,
    onOpen: (Entry) -> Unit,
) {
    var query by rememberSaveable(monthDay) { mutableStateOf(monthDay) }
    var choosingDate by rememberSaveable { mutableStateOf(false) }
    val date = remember(query) { MonthDay.parse("--$query") }

    BoxWithConstraints(Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
        val sideBySide = maxWidth >= 540.dp && maxHeight < 420.dp
        val coverHeight = minOf((maxHeight * 0.6f).coerceIn(144.dp, 440.dp), maxWidth)
        Column(
            Modifier.widthIn(max = 720.dp)
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(bottom = 16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(
                    date.format(anniversaryDateFormat),
                    modifier = Modifier.align(Alignment.CenterVertically).semantics { heading() },
                    style = MaterialTheme.typography.headlineSmall,
                    fontFamily = FontFamily.Serif,
                )
                OutlinedButton(onClick = { choosingDate = true }) {
                    Text(stringResource(R.string.anniversary_change_date))
                }
            }
            key(query) {
                AnniversaryMatches(api, query, sideBySide, coverHeight, onExpired, onOpen)
            }
        }
    }

    if (choosingDate) {
        AnniversaryDateDialog(
            date,
            onDismiss = { choosingDate = false },
            onChoose = {
                query = it.toString().removePrefix("--")
                choosingDate = false
            },
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun AnniversaryMatches(
    api: ChromantisApi,
    query: String,
    sideBySide: Boolean,
    coverHeight: Dp,
    onExpired: () -> Unit,
    onOpen: (Entry) -> Unit,
) {
    var entries by remember(api) { mutableStateOf(emptyList<Entry>()) }
    var nextOffset by remember(api) { mutableStateOf<Int?>(0) }
    var error by remember(api) { mutableStateOf<Int?>(null) }
    var retry by remember { mutableIntStateOf(0) }
    val expire by rememberUpdatedState(onExpired)
    val pager = rememberPagerState { entries.size + if (nextOffset != null) 1 else 0 }
    val restoredPage = remember { pager.currentPage }
    val scope = rememberCoroutineScope()

    LaunchedEffect(api, retry) {
        // Fetch metadata ahead of the visible edge, or until a restored page can be shown.
        snapshotFlow {
                nextOffset?.takeIf {
                    error == null &&
                        (entries.size <= restoredPage || pager.currentPage >= entries.lastIndex - 1)
                }
            }
            .collect { offset ->
                if (offset != null) {
                    attempt { api.albums("", offset, monthDay = query) }
                        .onSuccess {
                            entries = (entries + it.entries).distinctBy(Entry::path)
                            nextOffset = it.nextOffset
                        }
                        .onFailure {
                            error = errorLabel(it)
                            if (it.hasStatus(401)) expire()
                        }
                }
            }
    }

    val retryLoad: () -> Unit = {
        error = null
        retry++
    }
    if (entries.isEmpty() || (entries.size <= restoredPage && nextOffset != null)) {
        if (entries.isEmpty() && nextOffset == null) {
            Text(
                stringResource(R.string.anniversary_empty),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(vertical = 12.dp),
            )
        } else {
            AnniversaryLoadState(error, retryLoad)
        }
        return
    }

    HorizontalPager(
        state = pager,
        modifier = Modifier.fillMaxWidth().testTag("anniversary-pager"),
        key = { page -> entries.getOrNull(page)?.path.orEmpty() },
    ) { page ->
        val entry = entries.getOrNull(page)
        if (entry == null) {
            Box(Modifier.fillMaxWidth().height(coverHeight), contentAlignment = Alignment.Center) {
                AnniversaryLoadState(error, retryLoad)
            }
        } else {
            val openLabel = stringResource(R.string.anniversary_open)
            val coverLink =
                Modifier.clickable(onClickLabel = openLabel, role = Role.Button) { onOpen(entry) }
            val visible by
                remember(pager, page) {
                    derivedStateOf { pager.layoutInfo.visiblePagesInfo.any { it.index == page } }
                }
            if (sideBySide) {
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(16.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    AnniversaryCover(
                        api,
                        entry,
                        visible,
                        onExpired,
                        Modifier.weight(1f).height(coverHeight).then(coverLink),
                    )
                    AnniversaryAlbumLink(entry, Modifier.weight(0.7f)) { onOpen(entry) }
                }
            } else {
                Column(Modifier.fillMaxWidth()) {
                    AnniversaryCover(
                        api,
                        entry,
                        visible,
                        onExpired,
                        Modifier.fillMaxWidth().height(coverHeight).then(coverLink),
                    )
                    AnniversaryAlbumLink(entry, Modifier.fillMaxWidth()) { onOpen(entry) }
                }
            }
        }
    }

    if (pager.pageCount > 1) {
        val index = pager.currentPage.coerceAtMost(pager.pageCount - 1)
        FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            TextButton(
                enabled = index > 0,
                onClick = { scope.launch { pager.animateScrollToPage(index - 1) } },
            ) {
                Text(stringResource(R.string.anniversary_previous))
            }
            Text(
                if (nextOffset == null)
                    stringResource(R.string.anniversary_position_total, index + 1, entries.size)
                else stringResource(R.string.anniversary_position, index + 1),
                modifier = Modifier.align(Alignment.CenterVertically),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                style = MaterialTheme.typography.labelLarge,
            )
            TextButton(
                enabled = index < pager.pageCount - 1,
                onClick = { scope.launch { pager.animateScrollToPage(index + 1) } },
            ) {
                Text(stringResource(R.string.anniversary_next))
            }
        }
    }
}

@Composable
private fun AnniversaryLoadState(error: Int?, onRetry: () -> Unit) {
    Column(Modifier.padding(vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        if (error == null) {
            LinearProgressIndicator(Modifier.fillMaxWidth())
        } else {
            Text(stringResource(error), color = MaterialTheme.colorScheme.error)
            TextButton(onClick = onRetry) { Text(stringResource(R.string.retry)) }
        }
    }
}

@Composable
private fun AnniversaryCover(
    api: ChromantisApi,
    entry: Entry,
    visible: Boolean,
    onExpired: () -> Unit,
    modifier: Modifier,
) {
    var cover by remember(api, entry.path) { mutableStateOf<Bitmap?>(null) }
    val expire by rememberUpdatedState(onExpired)
    LaunchedEffect(api, entry.path, visible) {
        if (visible && cover == null) {
            attempt { api.albumCover(entry.path) }
                .onSuccess { cover = it }
                .onFailure { if (it.hasStatus(401)) expire() }
        }
    }
    Box(
        modifier
            .clip(RoundedCornerShape(16.dp))
            .background(MaterialTheme.colorScheme.surfaceContainer),
        contentAlignment = Alignment.Center,
    ) {
        val image = cover
        if (image != null) {
            Image(
                image.asImageBitmap(),
                contentDescription = null,
                contentScale = ContentScale.Crop,
                modifier = Modifier.fillMaxSize().testTag("cover:${entry.path}"),
            )
        } else {
            CompositionLocalProvider(
                LocalContentColor provides MaterialTheme.colorScheme.onSurfaceVariant
            ) {
                LibraryIcon(R.drawable.ic_folder, Modifier.size(36.dp))
            }
        }
    }
}

@Composable
private fun AnniversaryAlbumLink(entry: Entry, modifier: Modifier, onOpen: () -> Unit) {
    val year =
        remember(entry.eventDate) {
            entry.eventDate?.let { runCatching { LocalDate.parse(it).year }.getOrNull() }
        }
    val openLabel = stringResource(R.string.anniversary_open)
    Column(
        modifier
            .heightIn(min = 48.dp)
            .clickable(onClickLabel = openLabel, role = Role.Button, onClick = onOpen)
            .padding(horizontal = 4.dp, vertical = 10.dp)
            .testTag("anniversary-open"),
        verticalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        Text(
            albumDisplayTitle(entry.title),
            style = MaterialTheme.typography.titleLarge,
            color = MaterialTheme.colorScheme.primary,
            textDecoration = TextDecoration.Underline,
        )
        if (year != null || entry.place != null) {
            Text(
                listOfNotNull(year?.toString(), entry.place).joinToString(" · "),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun AnniversaryDateDialog(
    date: MonthDay,
    onDismiss: () -> Unit,
    onChoose: (MonthDay) -> Unit,
) {
    var draft by rememberSaveable { mutableStateOf(date.toString()) }
    val selected = MonthDay.parse(draft)
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(stringResource(R.string.anniversary_choose_date)) },
        text = {
            FlowRow(
                modifier = Modifier.fillMaxWidth().verticalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                AnniversaryDateMenu(
                    stringResource(R.string.anniversary_day, selected.dayOfMonth),
                    testTag = "anniversary-day-picker",
                    options = (1..selected.month.maxLength()).map(Int::toString),
                    selectedIndex = selected.dayOfMonth - 1,
                ) {
                    draft = selected.withDayOfMonth(it + 1).toString()
                }
                val months =
                    Month.values().map {
                        it.getDisplayName(TextStyle.FULL_STANDALONE, anniversaryLocale)
                    }
                AnniversaryDateMenu(
                    stringResource(R.string.anniversary_month, months[selected.monthValue - 1]),
                    testTag = "anniversary-month-picker",
                    options = months,
                    selectedIndex = selected.monthValue - 1,
                ) {
                    draft = selected.withMonth(it + 1).toString()
                }
            }
        },
        confirmButton = {
            TextButton(onClick = { onChoose(selected) }) {
                Text(stringResource(R.string.anniversary_show_albums))
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text(stringResource(R.string.cancel)) }
        },
    )
}

@Composable
private fun AnniversaryDateMenu(
    label: String,
    testTag: String,
    options: List<String>,
    selectedIndex: Int,
    onSelect: (Int) -> Unit,
) {
    var expanded by remember { mutableStateOf(false) }
    Box {
        OutlinedButton(onClick = { expanded = true }, modifier = Modifier.testTag(testTag)) {
            Text(label)
        }
        DropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
            options.forEachIndexed { index, option ->
                DropdownMenuItem(
                    text = { Text(option) },
                    onClick = {
                        expanded = false
                        onSelect(index)
                    },
                    modifier = Modifier.semantics { this.selected = index == selectedIndex },
                )
            }
        }
    }
}
