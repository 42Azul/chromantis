package org.chromantis.android

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.itemsIndexed
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.colorResource
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

/** Display formatting only: original names and indexed identities stay intact. */
internal fun albumDisplayTitle(title: String): String {
    val readable =
        title.replace(Regex("^\\d{4}(?:[-_ ]\\d{2}){2}[-_ ]+"), "").replace('_', ' ').trim()
    return readable.ifEmpty { title }.replaceFirstChar { it.titlecase() }
}

// Older indexes store the season in English. Keep the exact key for lookups.
internal fun albumTagLabel(tag: String): String =
    when (tag) {
        "winter" -> "invierno"
        "spring" -> "primavera"
        "summer" -> "verano"
        "autumn" -> "otoño"
        else -> tag
    }

internal fun albumDisplayDate(path: String): String? {
    val date =
        Regex("^(\\d{4})[-_ ](\\d{2})[-_ ](\\d{2})").find(path.substringAfterLast('/'))
            ?: return null
    return runCatching {
            LocalDate.of(
                    date.groupValues[1].toInt(),
                    date.groupValues[2].toInt(),
                    date.groupValues[3].toInt(),
                )
                .format(
                    DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM)
                        .withLocale(Locale.forLanguageTag("es"))
                )
        }
        .getOrNull()
}

internal fun readableDate(date: String): String =
    runCatching {
            LocalDate.parse(date)
                .format(DateTimeFormatter.ofPattern("d MMM uuuu", Locale.forLanguageTag("es")))
        }
        .getOrDefault(date)

@Composable
internal fun LibraryIcon(id: Int, modifier: Modifier = Modifier) {
    Icon(painterResource(id), contentDescription = null, modifier = modifier.size(24.dp))
}

@Composable
internal fun ChromantisMark(modifier: Modifier = Modifier, size: Dp = 56.dp) {
    Surface(
        modifier = modifier.size(size),
        shape = RoundedCornerShape(size / 3),
        color = colorResource(R.color.chromantis_ink),
    ) {
        Box(contentAlignment = Alignment.Center) {
            Icon(
                painterResource(R.drawable.ic_mantis_mark),
                contentDescription = null,
                modifier = Modifier.size(size * .82f),
                tint = Color.Unspecified,
            )
        }
    }
}

@Composable
internal fun LibraryDestinations(tabs: List<Page>, current: Level, onSelect: (Page) -> Unit) {
    val colors = MaterialTheme.colorScheme
    val shape = RoundedCornerShape(18.dp)
    Surface(
        modifier = Modifier.fillMaxWidth().padding(vertical = 6.dp),
        shape = RoundedCornerShape(22.dp),
        color = colors.surfaceContainer,
    ) {
        Row(Modifier.selectableGroup().padding(4.dp)) {
            for (page in tabs) {
                val active = page.level == current
                val icon =
                    if (page.level == Level.YEARS) R.drawable.ic_library else R.drawable.ic_search
                Tab(
                    selected = active,
                    onClick = { onSelect(page) },
                    selectedContentColor = colors.onPrimaryContainer,
                    unselectedContentColor = colors.onSurfaceVariant,
                    modifier =
                        Modifier.weight(1f)
                            .clip(shape)
                            .background(if (active) colors.primaryContainer else Color.Transparent),
                ) {
                    FlowRow(
                        Modifier.fillMaxWidth()
                            .heightIn(min = 50.dp)
                            .padding(horizontal = 4.dp, vertical = 6.dp),
                        horizontalArrangement =
                            Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
                        verticalArrangement = Arrangement.Center,
                        itemVerticalAlignment = Alignment.CenterVertically,
                    ) {
                        LibraryIcon(icon, Modifier.size(22.dp))
                        Text(
                            page.title,
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = if (active) FontWeight.Bold else FontWeight.Medium,
                        )
                    }
                }
            }
        }
    }
}

@Composable
internal fun LibraryDate(
    today: LocalDate,
    onAnniversary: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val date =
        remember(today) {
            today.format(DateTimeFormatter.ofPattern("d 'de' MMMM", Locale.forLanguageTag("es")))
        }
    Row(
        modifier
            .heightIn(min = 52.dp)
            .clip(RoundedCornerShape(6.dp))
            .clickable(role = Role.Button, onClick = onAnniversary),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Image(painterResource(R.drawable.ic_mantis_bookmark), null, Modifier.size(36.dp, 48.dp))
        Column {
            Text(
                date,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            Text(
                stringResource(R.string.album_anniversary),
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.primary,
            )
        }
    }
}

@Composable
internal fun LibraryYearsHeader(onSearch: () -> Unit, resumeTitle: String?, onResume: () -> Unit) {
    Column(
        Modifier.fillMaxWidth().padding(top = 10.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Row(
            Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(
                stringResource(R.string.library_title),
                modifier = Modifier.weight(1f).semantics { heading() },
                style =
                    if (LocalDensity.current.fontScale > 1.3f)
                        MaterialTheme.typography.headlineSmall
                    else MaterialTheme.typography.displaySmall,
                fontFamily = FontFamily.Serif,
            )
            FilledTonalIconButton(onClick = onSearch, modifier = Modifier.size(48.dp)) {
                Icon(painterResource(R.drawable.ic_search), stringResource(R.string.search_hint))
            }
        }
        if (resumeTitle != null) {
            FilledTonalButton(
                onClick = onResume,
                contentPadding = PaddingValues(horizontal = 14.dp, vertical = 8.dp),
            ) {
                LibraryIcon(R.drawable.ic_library, Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Text(
                    stringResource(R.string.resume_album, albumDisplayTitle(resumeTitle)),
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
    }
}

@Composable
internal fun LibraryYears(
    api: ChromantisApi,
    page: EntryPage,
    onExpired: () -> Unit,
    onOpen: (Entry) -> Unit,
    header: @Composable () -> Unit,
) {
    val minYearWidth = if (LocalDensity.current.fontScale >= 1.5f) 200.dp else 142.dp
    val years = remember(page.entries) { page.entries.sortedByDescending { it.title } }
    LazyVerticalGrid(
        columns = GridCells.Adaptive(minYearWidth),
        modifier = Modifier.fillMaxSize(),
        verticalArrangement = Arrangement.spacedBy(12.dp),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
        contentPadding = PaddingValues(bottom = 20.dp),
    ) {
        item(span = { GridItemSpan(maxLineSpan) }) { header() }
        itemsIndexed(
            years,
            key = { _, entry -> entry.path },
            span = { index, _ -> GridItemSpan(if (index == 0 && maxLineSpan == 2) 2 else 1) },
        ) { index, entry ->
            val colors = MaterialTheme.colorScheme
            val shape = RoundedCornerShape(14.dp)
            Column(
                Modifier.fillMaxWidth().clip(shape).clickable(role = Role.Button) { onOpen(entry) },
                verticalArrangement = Arrangement.spacedBy(5.dp),
            ) {
                var cover by
                    remember(api, entry.coverPath, entry.identity) { mutableStateOf<Bitmap?>(null) }
                LaunchedEffect(api, entry.coverPath, entry.identity) {
                    val path = entry.coverPath ?: return@LaunchedEffect
                    attempt { api.thumbnail(path, entry.identity) }
                        .onSuccess { cover = it }
                        .onFailure { if (it.hasStatus(401)) onExpired() }
                }
                BoxWithConstraints(
                    Modifier.fillMaxWidth().clip(shape).background(colors.primaryContainer),
                    contentAlignment = Alignment.Center,
                ) {
                    val wide = maxWidth >= 270.dp
                    Spacer(
                        Modifier.fillMaxWidth()
                            .aspectRatio(if (wide && index == 0) 1.85f else 4f / 3f)
                    )
                    val bitmap = cover
                    if (bitmap != null) {
                        Image(
                            bitmap.asImageBitmap(),
                            null,
                            Modifier.matchParentSize().testTag("year-cover:${entry.title}"),
                            contentScale = ContentScale.Crop,
                        )
                    } else
                        CompositionLocalProvider(
                            LocalContentColor provides colors.onPrimaryContainer
                        ) {
                            LibraryIcon(R.drawable.ic_folder, Modifier.size(32.dp))
                        }
                }
                FlowRow(
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 2.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                    Text(
                        entry.title,
                        style = MaterialTheme.typography.headlineSmall,
                        fontFamily = FontFamily.Serif,
                        fontWeight = FontWeight.Medium,
                    )
                    entry.albumCount?.let { count ->
                        Text(
                            pluralStringResource(R.plurals.album_count, count, count),
                            modifier =
                                Modifier.align(Alignment.CenterVertically).padding(start = 4.dp),
                            color = colors.onSurfaceVariant,
                            style = MaterialTheme.typography.bodyMedium,
                        )
                    }
                }
            }
        }
    }
}

@Composable
internal fun AlbumFolderCard(
    entry: Entry,
    api: ChromantisApi?,
    onExpired: () -> Unit,
    showPath: Boolean = false,
    onOpen: () -> Unit,
) {
    var cover by remember(api, entry.path) { mutableStateOf<Bitmap?>(null) }
    LaunchedEffect(api, entry.path) {
        if (api != null) {
            attempt { api.albumCover(entry.path) }
                .onSuccess { cover = it }
                .onFailure { if (it.hasStatus(401)) onExpired() }
        }
    }
    val largeText = LocalDensity.current.fontScale >= 1.4f
    Surface(onClick = onOpen, shape = RoundedCornerShape(12.dp), color = Color.Transparent) {
        Row(
            Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(
                (if (api != null)
                        Modifier.widthIn(max = 550.dp)
                            .fillMaxWidth(if (largeText) .32f else .4f)
                            .aspectRatio(4f / 3f)
                    else Modifier.size(60.dp))
                    .clip(RoundedCornerShape(12.dp))
                    .background(MaterialTheme.colorScheme.primaryContainer),
                contentAlignment = Alignment.Center,
            ) {
                val image = cover
                if (image != null)
                    Image(
                        image.asImageBitmap(),
                        contentDescription = null,
                        contentScale = ContentScale.Crop,
                        modifier = Modifier.fillMaxSize().testTag("cover:${entry.path}"),
                    )
                else
                    CompositionLocalProvider(
                        LocalContentColor provides MaterialTheme.colorScheme.onPrimaryContainer
                    ) {
                        LibraryIcon(R.drawable.ic_folder)
                    }
            }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                Text(
                    albumDisplayTitle(entry.title),
                    style =
                        MaterialTheme.typography.titleMedium.copy(lineBreak = LineBreak.Heading),
                    fontWeight = FontWeight.SemiBold,
                )
                Text(
                    if (showPath) entry.path
                    else
                        entry.eventDate?.let { date ->
                            val source =
                                if (entry.dateSource == "folder_name")
                                    stringResource(R.string.album_date_folder)
                                else null
                            listOfNotNull(readableDate(date), source).joinToString(" · ")
                        } ?: albumDisplayDate(entry.path) ?: entry.path,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
                if (!showPath && entry.place != null) {
                    Text(
                        entry.place,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
        }
    }
}
