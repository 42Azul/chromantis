package org.chromantis.android

import android.content.Intent
import android.content.res.Configuration
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyGridState
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.FilledTonalIconButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.listSaver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.core.content.edit
import androidx.core.view.WindowCompat
import java.io.IOException
import java.time.LocalDate
import javax.net.ssl.SSLException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class ExplorerActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val settings = getSharedPreferences("family_session", MODE_PRIVATE)
        val savedAppearance = Appearance.fromPreference(settings.getString("appearance", null))
        enableEdgeToEdge()
        val systemDark =
            resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK ==
                Configuration.UI_MODE_NIGHT_YES
        updateSystemBars(savedAppearance.isDark(systemDark))
        val address = settings.getString("origin", "").orEmpty()
        val hadSavedSession = settings.contains("session") || settings.contains("session_encrypted")
        val sessionStore = familySessionStore(settings)
        val secret = sessionStore.restore(address)
        val savedSession = secret?.let { runCatching { ChromantisApi(address, it) }.getOrNull() }
        setContent {
            var appearance by remember { mutableStateOf(savedAppearance) }
            val dark = appearance.isDark(isSystemInDarkTheme())
            SideEffect { updateSystemBars(dark) }
            MaterialTheme(colorScheme = if (dark) darkPalette else lightPalette) {
                Surface(modifier = Modifier.fillMaxSize()) {
                    var api by remember { mutableStateOf(savedSession) }
                    var expired by remember { mutableStateOf(false) }
                    var sessionSaved by remember { mutableStateOf(true) }
                    var restoreFailed by remember {
                        mutableStateOf(hadSavedSession && savedSession == null)
                    }
                    var resumeAlbum by remember {
                        mutableStateOf(
                            if (savedSession == null) null
                            else AlbumResume.decode(settings.getString("resume_album", null))
                        )
                    }
                    var photoSearchBookmarks by remember {
                        mutableStateOf(
                            if (savedSession == null) emptyList()
                            else
                                decodePhotoSearchBookmarks(
                                    settings.getString("photo_search_bookmark", null)
                                )
                        )
                    }
                    Column(Modifier.systemBarsPadding().imePadding().padding(horizontal = 16.dp)) {
                        val active = api
                        if (active == null) {
                            if (restoreFailed) Text(stringResource(R.string.session_restore_failed))
                            SignIn(settings.getString("origin", address).orEmpty(), expired) {
                                restoreFailed = false
                                sessionSaved =
                                    it.secret?.let { secret ->
                                        sessionStore.save(it.origin, secret)
                                    } == true
                                settings.edit {
                                    remove("resume_album")
                                    remove("photo_search_bookmark")
                                }
                                api = it
                            }
                        } else {
                            if (!sessionSaved) Text(stringResource(R.string.session_not_saved))
                            key(active.origin) {
                                Explorer(
                                    active,
                                    appearance,
                                    { mode ->
                                        appearance = mode
                                        settings.edit { putString("appearance", mode.name) }
                                    },
                                    resumeAlbum = resumeAlbum,
                                    photoSearchBookmarks = photoSearchBookmarks,
                                    onSavePhotoSearch = { bookmark, remove ->
                                        photoSearchBookmarks =
                                            photoSearchBookmarks.updatePhotoSearchBookmark(
                                                bookmark,
                                                remove,
                                            )
                                        settings.edit {
                                            putString(
                                                "photo_search_bookmark",
                                                photoSearchBookmarks
                                                    .takeIf { it.isNotEmpty() }
                                                    ?.encodePhotoSearchBookmarks(),
                                            )
                                        }
                                    },
                                    onAlbumVisited = { resume ->
                                        if (resume != resumeAlbum) {
                                            resumeAlbum = resume
                                            settings.edit {
                                                putString("resume_album", resume.encode())
                                            }
                                        }
                                    },
                                ) { sessionExpired ->
                                    sessionStore.clear()
                                    settings.edit { remove("resume_album") }
                                    resumeAlbum = null
                                    photoSearchBookmarks = emptyList()
                                    expired = sessionExpired
                                    api = null
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    private fun updateSystemBars(dark: Boolean) {
        WindowCompat.getInsetsController(window, window.decorView).apply {
            isAppearanceLightStatusBars = !dark
            isAppearanceLightNavigationBars = !dark
        }
    }
}

internal enum class Level {
    YEARS,
    ASK,
    ALBUMS,
    ANNIVERSARY,
    SEARCH,
    CONFIRMED,
    ALBUM_TAG,
    PHOTO_TAG,
    INDEX,
    PEOPLE,
    PERSON,
    PERSON_ALBUMS,
    PHOTOS,
    ORIGINAL,
    REVIEW,
    PICK_ALBUM,
    CLASSIFY_PHOTOS,
}

internal data class Page(val level: Level, val title: String, val path: String? = null)

internal val explorerPagesSaver =
    listSaver<List<Page>, String>(
        save = { pages -> pages.flatMap { listOf(it.level.name, it.title, it.path.orEmpty()) } },
        restore = { fields ->
            fields.chunked(3).map { (level, title, path) ->
                Page(Level.valueOf(level), title, path.ifEmpty { null })
            }
        },
    )

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun Explorer(
    api: ChromantisApi,
    appearance: Appearance,
    onAppearance: (Appearance) -> Unit,
    resumeAlbum: AlbumResume?,
    onAlbumVisited: (AlbumResume) -> Unit,
    photoSearchBookmarks: List<PhotoSearchBookmark> = emptyList(),
    onSavePhotoSearch: ((PhotoSearchBookmark, Boolean) -> Unit)? = null,
    today: () -> LocalDate = LocalDate::now,
    endSession: (Boolean) -> Unit,
) {
    val anniversaryTitle = stringResource(R.string.album_anniversary)
    val folders = stringResource(R.string.folders)
    val organize = stringResource(R.string.organize)
    val search = stringResource(R.string.search)
    val confirmedTitle = stringResource(R.string.confirmed_photo_search)
    val indexTitle = stringResource(R.string.index_title)
    val peopleTitle = stringResource(R.string.people_directory)
    val reviewTitle = stringResource(R.string.review_albums)
    val pickAlbum = stringResource(R.string.pick_album_for_review)
    val classifyPhotos = stringResource(R.string.classify_album_photos)
    val workspaces =
        listOf(Page(Level.YEARS, folders), Page(Level.REVIEW, organize), Page(Level.ASK, search))
    var pages by
        rememberSaveable(stateSaver = explorerPagesSaver) {
            mutableStateOf(listOf(Page(Level.YEARS, folders)))
        }
    val savedScreens = rememberSaveableStateHolder()
    var galleryStartOffset by rememberSaveable { mutableIntStateOf(0) }
    val page = pages.last()
    val depth = pages.lastIndex
    val workspace = pages.first()
    val screenKey = "${workspace.level.name}:$depth"
    val scope = rememberCoroutineScope()
    val focus = LocalFocusManager.current
    var signingOut by remember { mutableStateOf(false) }
    var signOutError by remember { mutableStateOf<Throwable?>(null) }
    var showSettings by rememberSaveable { mutableStateOf(false) }
    fun goToAncestor(index: Int) {
        for (removed in depth downTo index + 1) {
            savedScreens.removeState("${workspace.level.name}:$removed")
        }
        pages = pages.take(index + 1)
    }
    fun goBack() {
        if (depth > 0) goToAncestor(depth - 1) else pages = listOf(workspaces.first())
    }
    val expire = { endSession(true) }
    BackHandler(enabled = depth > 0 || workspace.level != Level.YEARS) { goBack() }
    val destinations: @Composable () -> Unit = {
        val icons = listOf(R.drawable.ic_library, R.drawable.ic_organize, R.drawable.ic_search)
        NavigationBar(
            containerColor = MaterialTheme.colorScheme.surfaceContainer,
            windowInsets = WindowInsets(0, 0, 0, 0),
            modifier = Modifier.padding(vertical = 4.dp).clip(RoundedCornerShape(22.dp)),
        ) {
            workspaces.forEachIndexed { index, tab ->
                NavigationBarItem(
                    selected = workspace.level == tab.level,
                    onClick = {
                        focus.clearFocus()
                        pages = listOf(tab)
                    },
                    icon = { LibraryIcon(icons[index]) },
                    label = { Text(tab.title, style = MaterialTheme.typography.labelLarge) },
                    colors =
                        NavigationBarItemDefaults.colors(
                            selectedIconColor = MaterialTheme.colorScheme.onPrimaryContainer,
                            selectedTextColor = MaterialTheme.colorScheme.onSurface,
                            indicatorColor = MaterialTheme.colorScheme.primaryContainer,
                        ),
                )
            }
        }
    }
    Column(Modifier.fillMaxSize()) {
        if (depth == 0) {
            Row(
                Modifier.fillMaxWidth().padding(top = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                ChromantisMark(size = 32.dp)
                Text(
                    stringResource(R.string.app_name),
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.weight(1f),
                )
                TextButton(onClick = { showSettings = true }, enabled = !signingOut) {
                    LibraryIcon(R.drawable.ic_settings, Modifier.size(18.dp))
                    Spacer(Modifier.size(6.dp))
                    Text(stringResource(R.string.settings))
                }
            }
            if (signingOut) Text(stringResource(R.string.closing_session))
            signOutError?.let { Text(stringResource(errorLabel(it))) }
        } else {
            val ancestors = folderAncestors(pages)
            if (ancestors.isEmpty()) {
                Heading(page.title, ::goBack)
            } else {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    BackButton(::goBack)
                    ancestors.forEachIndexed { index, ancestor ->
                        TextButton(
                            onClick = { goToAncestor(index) },
                            modifier = Modifier.weight(1f, fill = false),
                            contentPadding = PaddingValues(horizontal = 8.dp),
                        ) {
                            Text(ancestor.title, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                    }
                }
                Heading(page.title)
            }
        }
        if (showSettings) {
            SettingsDialog(
                appearance,
                onAppearance,
                onClose = { showSettings = false },
                onIndex = {
                    showSettings = false
                    pages = pages + Page(Level.INDEX, indexTitle)
                },
                onPeople = {
                    showSettings = false
                    pages = pages + Page(Level.PEOPLE, peopleTitle)
                },
                onSignOut = {
                    showSettings = false
                    signingOut = true
                    signOutError = null
                    scope.launch {
                        attempt { api.signOut() }
                            .fold(
                                onSuccess = { endSession(false) },
                                onFailure = {
                                    signOutError = it
                                    signingOut = false
                                },
                            )
                    }
                },
            )
        }
        Column(Modifier.weight(1f)) {
            savedScreens.SaveableStateProvider(screenKey) {
                when (page.level) {
                    Level.INDEX -> IndexStatusScreen(api, expire)
                    Level.PEOPLE ->
                        PeopleDirectory(api, expire) { person ->
                            val id = requireNotNull(person.identity)
                            pages = pages + Page(Level.PERSON, person.title, id)
                        }
                    Level.PERSON ->
                        PersonDirectoryDetail(
                            api,
                            requireNotNull(page.path),
                            expire,
                            onPhotos = {
                                pages = pages + Page(Level.CONFIRMED, confirmedTitle, page.title)
                            },
                            onAlbums = {
                                pages = pages + Page(Level.PERSON_ALBUMS, page.title, page.path)
                            },
                        )
                    Level.PERSON_ALBUMS ->
                        EntryScreen(
                            load = { api.albums("person:${requireNotNull(page.path)}", it) },
                            onExpired = expire,
                            folderApi = api,
                            showFolderPath = true,
                            onOpen = {
                                galleryStartOffset = 0
                                pages = pages + Page(Level.PHOTOS, it.title, it.path)
                            },
                        )
                    Level.ASK -> {
                        AlbumSearch(
                            api,
                            expire,
                            photoSearchBookmarks = photoSearchBookmarks,
                            onSavePhotoSearch = onSavePhotoSearch,
                            onConfirmedPhotos = {
                                focus.clearFocus()
                                pages = pages + Page(Level.CONFIRMED, confirmedTitle)
                            },
                            onOpenPhoto = {
                                pages = pages + Page(Level.ORIGINAL, it.title, it.path)
                            },
                            onOpen = {
                                galleryStartOffset = 0
                                pages = pages + Page(Level.PHOTOS, it.title, it.path)
                            },
                        )
                    }
                    Level.ALBUM_TAG ->
                        AlbumSearch(
                            api,
                            expire,
                            onConfirmedPhotos = {},
                            onOpenPhoto = {},
                            onOpen = {
                                galleryStartOffset = 0
                                pages = pages + Page(Level.PHOTOS, it.title, it.path)
                            },
                            tag = requireNotNull(page.path),
                        )
                    Level.PHOTO_TAG -> {
                        val tag = requireNotNull(page.path)
                        ConfirmedPhotoSearch(
                            api,
                            expire,
                            exactTag = tag,
                            onSaveBookmark =
                                onSavePhotoSearch?.let { save ->
                                    { bookmark -> save(bookmark, false) }
                                },
                        ) {
                            pages = pages + Page(Level.ORIGINAL, it.title, it.path)
                        }
                    }
                    Level.CONFIRMED ->
                        ConfirmedPhotoSearch(
                            api,
                            expire,
                            initialBookmark =
                                page.path?.let {
                                    PhotoSearchBookmark("", it, null, personFirst = true)
                                },
                            onSaveBookmark =
                                onSavePhotoSearch?.let { save ->
                                    { bookmark -> save(bookmark, false) }
                                },
                        ) {
                            pages = pages + Page(Level.ORIGINAL, it.title, it.path)
                        }
                    Level.YEARS -> {
                        val libraryHeader: @Composable () -> Unit = {
                            LibraryYearsHeader(
                                onAnniversary = {
                                    val monthDay = today().toString().takeLast(5)
                                    pages =
                                        pages + Page(Level.ANNIVERSARY, anniversaryTitle, monthDay)
                                },
                                resumeTitle = resumeAlbum?.album?.title,
                                onResume = {
                                    resumeAlbum?.let {
                                        galleryStartOffset = it.offset
                                        pages = listOf(workspaces.first(), it.year, it.album)
                                    }
                                },
                            )
                        }
                        LoadContent(
                            expire,
                            load = { api.years() },
                            fallbackHeader = libraryHeader,
                        ) { years ->
                            LibraryYears(
                                years,
                                onOpen = { pages = pages + Page(Level.ALBUMS, it.title, it.path) },
                                onOrganize = { pages = listOf(workspaces[1]) },
                                header = libraryHeader,
                            )
                        }
                    }
                    Level.ANNIVERSARY,
                    Level.PICK_ALBUM,
                    Level.ALBUMS,
                    Level.SEARCH -> {
                        val picking = page.level == Level.PICK_ALBUM
                        var folderName by rememberSaveable { mutableStateOf("") }
                        var folderOrder by rememberSaveable { mutableStateOf("") }
                        if (page.level == Level.ALBUMS || picking) {
                            AlbumListControls(
                                name = folderName,
                                order = folderOrder,
                                onName = {
                                    folderName = it
                                    focus.clearFocus()
                                },
                                onOrder = { folderOrder = it },
                            )
                        }
                        key(folderName, folderOrder) {
                            EntryScreen(
                                folderApi = api,
                                showFolderPath = picking,
                                load = { offset ->
                                    if (page.level == Level.ANNIVERSARY)
                                        api.albums("", offset, monthDay = requireNotNull(page.path))
                                    else
                                        api.albums(
                                            page.path.orEmpty(),
                                            offset,
                                            name = folderName,
                                            order = folderOrder,
                                        )
                                },
                                onExpired = expire,
                                onOpen = { entry ->
                                    galleryStartOffset = 0
                                    pages =
                                        pages +
                                            if (picking) Page(Level.REVIEW, reviewTitle, entry.path)
                                            else Page(Level.PHOTOS, entry.title, entry.path)
                                },
                            )
                        }
                    }
                    Level.PHOTOS -> {
                        val browsingFromSearch =
                            workspace.level == Level.ASK ||
                                pages.any {
                                    it.level == Level.ALBUM_TAG || it.level == Level.PERSON_ALBUMS
                                }
                        val path = requireNotNull(page.path)
                        val albumTags = rememberTags(api, path, expire) { api.albumTags(path) }
                        EntryScreen(
                            load = { api.photos(path, it) },
                            onExpired = expire,
                            onOpen = { pages = pages + Page(Level.ORIGINAL, it.title, it.path) },
                            photoApi = api,
                            allowPhotoEdits = !browsingFromSearch,
                            allowExportSelection = true,
                            initialOffset = galleryStartOffset,
                            onPageLoaded = { offset ->
                                albumResume(pages, offset)?.let(onAlbumVisited)
                            },
                            galleryDetails = {
                                GalleryPath(path)
                                TagShortcuts(albumTags, R.string.search_album_by_tag) {
                                    pages = pages + Page(Level.ALBUM_TAG, search, it)
                                }
                            },
                            galleryActions = {
                                if (!browsingFromSearch) {
                                    TextButton(
                                        onClick = {
                                            pages = pages + Page(Level.REVIEW, reviewTitle, path)
                                        }
                                    ) {
                                        Text(stringResource(R.string.review_album))
                                    }
                                }
                                OwnerButton(Entry(page.title, path))
                            },
                        )
                    }
                    Level.ORIGINAL -> {
                        val path = requireNotNull(page.path)
                        val photoTags =
                            rememberTags(api, path, expire) {
                                api.photoTags(listOf(path)).singleOrNull()?.tags.orEmpty().sorted()
                            }
                        TagShortcuts(photoTags, R.string.search_photo_by_tag) {
                            pages = pages + Page(Level.PHOTO_TAG, search, it)
                        }
                        OriginalPhoto(api, path, page.title, expire, fillViewport = true)
                    }
                    Level.REVIEW -> {
                        if (depth == 0) {
                            TextButton(
                                onClick = { pages = pages + Page(Level.PICK_ALBUM, pickAlbum) }
                            ) {
                                Text(pickAlbum)
                            }
                        }
                        AlbumReview(
                            api,
                            page.path,
                            expire,
                            ::goBack,
                            onClassifyPhotos =
                                page.path
                                    ?.takeIf { workspace.level == Level.REVIEW }
                                    ?.let { path ->
                                        {
                                            pages =
                                                pages +
                                                    Page(
                                                        Level.CLASSIFY_PHOTOS,
                                                        classifyPhotos,
                                                        path,
                                                    )
                                        }
                                    },
                        )
                    }
                    Level.CLASSIFY_PHOTOS -> {
                        val path = requireNotNull(page.path)
                        EntryScreen(
                            load = { api.photos(path, it) },
                            onExpired = expire,
                            onOpen = { pages = pages + Page(Level.ORIGINAL, it.title, it.path) },
                            photoApi = api,
                            allowPhotoEdits = true,
                            galleryDetails = { GalleryPath(path) },
                        )
                    }
                }
            }
        }
        if (depth == 0) destinations()
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun AlbumListControls(
    name: String,
    order: String,
    onName: (String) -> Unit,
    onOrder: (String) -> Unit,
) {
    var draft by rememberSaveable { mutableStateOf(name) }
    val apply = { onName(draft.trim()) }
    val field: @Composable (Modifier) -> Unit = { modifier ->
        OutlinedTextField(
            value = draft,
            onValueChange = { if (it.length <= 120) draft = it },
            label = { Text(stringResource(R.string.folder_name_filter)) },
            modifier = modifier,
            shape = RoundedCornerShape(16.dp),
            singleLine = true,
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = { apply() }),
        )
    }
    val applyButton: @Composable () -> Unit = {
        TextButton(onClick = apply) { Text(stringResource(R.string.apply_folder_name)) }
    }
    val clearButton: @Composable () -> Unit = {
        if (draft.isNotEmpty() || name.isNotEmpty()) {
            TextButton(
                onClick = {
                    draft = ""
                    apply()
                }
            ) {
                Text(stringResource(R.string.clear_folder_name))
            }
        }
    }
    BoxWithConstraints(Modifier.fillMaxWidth().padding(bottom = 8.dp)) {
        val inlineFilter = maxWidth >= 320.dp && LocalDensity.current.fontScale <= 1.15f
        Column {
            if (inlineFilter) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    field(Modifier.weight(1f))
                    applyButton()
                }
            } else {
                field(Modifier.fillMaxWidth())
                FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    applyButton()
                    clearButton()
                }
            }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                for ((value, title) in
                    listOf(
                        "" to R.string.folder_order_index,
                        "name" to R.string.folder_order_name,
                        "timeline" to R.string.folder_order_date,
                    )) {
                    FilterChip(
                        selected = order == value,
                        onClick = { onOrder(value) },
                        label = { Text(stringResource(title)) },
                    )
                }
                if (inlineFilter) clearButton()
            }
        }
    }
}

@Composable
private fun GalleryPath(path: String) {
    Text(
        path,
        style = MaterialTheme.typography.bodyMedium,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

@Composable
private fun rememberTags(
    api: ChromantisApi,
    path: String,
    onExpired: () -> Unit,
    load: suspend () -> List<String>,
): List<String> {
    var tags by remember(api, path) { mutableStateOf(emptyList<String>()) }
    LaunchedEffect(api, path) {
        attempt { load() }.onSuccess { tags = it }.onFailure { if (it.hasStatus(401)) onExpired() }
    }
    return tags
}

@Composable
private fun TagShortcuts(tags: List<String>, descriptionRes: Int, onOpen: (String) -> Unit) {
    if (tags.isEmpty()) return
    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        tags.forEach { tag ->
            val label =
                if (descriptionRes == R.string.search_album_by_tag) albumTagLabel(tag) else tag
            val description = stringResource(descriptionRes, label)
            AssistChip(
                onClick = { onOpen(tag) },
                label = { Text(label, Modifier.widthIn(max = 200.dp)) },
                modifier = Modifier.semantics { contentDescription = description },
            )
        }
    }
}

@Composable
private fun Heading(title: String, back: (() -> Unit)? = null) {
    Row(
        Modifier.fillMaxWidth().padding(bottom = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        if (back != null) {
            BackButton(back)
        }
        Text(
            albumDisplayTitle(title),
            modifier = Modifier.padding(vertical = 4.dp).semantics { heading() },
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.SemiBold,
        )
    }
}

@Composable
private fun BackButton(onClick: () -> Unit) {
    FilledTonalIconButton(onClick = onClick, modifier = Modifier.size(48.dp)) {
        Icon(
            painterResource(R.drawable.ic_back),
            contentDescription = stringResource(R.string.back),
        )
    }
}

@Composable
internal fun SignIn(address: String, expired: Boolean, onConnected: (ChromantisApi) -> Unit) {
    var origin by rememberSaveable { mutableStateOf(address) }
    var code by remember { mutableStateOf("") }
    var pairingInput by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var checking by remember { mutableStateOf(false) }
    var addressCheck by remember { mutableStateOf<Int?>(null) }
    var error by remember { mutableStateOf<Int?>(if (expired) R.string.expired_session else null) }
    val working = busy || checking
    val scope = rememberCoroutineScope()
    val focus = LocalFocusManager.current
    val checkAddress: () -> Unit = checkAddress@{
        if (busy || checking) return@checkAddress
        val endpoint =
            try {
                ChromantisApi(origin)
            } catch (_: IllegalArgumentException) {
                addressCheck = R.string.invalid_address
                return@checkAddress
            }
        focus.clearFocus()
        checking = true
        addressCheck = null
        scope.launch {
            addressCheck =
                attempt { endpoint.checkFamilyAddress() }
                    .fold(
                        onSuccess = { status ->
                            when (status) {
                                FamilyAddressStatus.READY -> R.string.address_check_ready
                                FamilyAddressStatus.UNPROTECTED ->
                                    R.string.address_check_unprotected
                                FamilyAddressStatus.UNEXPECTED -> R.string.address_check_unexpected
                            }
                        },
                        onFailure = ::addressCheckErrorLabel,
                    )
            checking = false
        }
    }
    val connect: () -> Unit = connect@{
        if (busy || checking || code.isBlank()) return@connect
        val endpoint =
            try {
                ChromantisApi(origin)
            } catch (_: IllegalArgumentException) {
                error = R.string.invalid_address
                return@connect
            }
        focus.clearFocus()
        busy = true
        error = null
        scope.launch {
            attempt { endpoint.signIn(code.trim()) }
                .fold(
                    onSuccess = onConnected,
                    onFailure = {
                        error = signInErrorLabel(it)
                        busy = false
                    },
                )
        }
    }
    Column(
        Modifier.fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(top = 20.dp, bottom = 20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            ChromantisMark(modifier = Modifier.testTag("chromantis-mark"))
            Column(Modifier.padding(start = 16.dp)) {
                Text(
                    stringResource(R.string.app_name),
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.primary,
                )
                Text(
                    stringResource(R.string.connect_title),
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.SemiBold,
                )
            }
        }
        Text(
            stringResource(R.string.connect_intro),
            style = MaterialTheme.typography.bodyLarge,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Card(
            colors =
                CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceContainer
                ),
            shape = RoundedCornerShape(24.dp),
        ) {
            Column(
                Modifier.fillMaxWidth().padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    stringResource(R.string.address_step),
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                )
                OutlinedTextField(
                    value = pairingInput,
                    onValueChange = { pairingInput = it.take(4096) },
                    label = { Text(stringResource(R.string.pairing_input)) },
                    enabled = !working,
                    visualTransformation = PasswordVisualTransformation(),
                    modifier = Modifier.fillMaxWidth(),
                )
                TextButton(
                    enabled = !working && pairingInput.isNotBlank(),
                    onClick = {
                        try {
                            val invitation = parsePairingInvitation(pairingInput)
                            origin = invitation.server
                            code = invitation.invitation
                            pairingInput = ""
                            addressCheck = null
                            error = null
                        } catch (_: Exception) {
                            error = R.string.invalid_pairing
                        }
                    },
                ) {
                    Text(stringResource(R.string.apply_pairing))
                }
                OutlinedTextField(
                    value = origin,
                    onValueChange = {
                        origin = it
                        addressCheck = null
                    },
                    label = { Text(stringResource(R.string.address_label)) },
                    placeholder = { Text(stringResource(R.string.address_hint)) },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                    singleLine = true,
                    enabled = !working,
                    modifier = Modifier.fillMaxWidth(),
                )
                TextButton(onClick = checkAddress, enabled = !working && origin.isNotBlank()) {
                    Text(
                        stringResource(
                            if (checking) R.string.address_checking else R.string.check_address
                        )
                    )
                }
                addressCheck?.let {
                    Text(
                        stringResource(it),
                        style = MaterialTheme.typography.bodyMedium,
                        color =
                            if (it == R.string.address_check_ready)
                                MaterialTheme.colorScheme.primary
                            else MaterialTheme.colorScheme.error,
                        modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                    )
                }
                Text(
                    stringResource(R.string.code_step),
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.padding(top = 4.dp),
                )
                Text(
                    stringResource(R.string.code_help),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                OutlinedTextField(
                    value = code,
                    onValueChange = { code = it },
                    label = { Text(stringResource(R.string.code_label)) },
                    placeholder = { Text(stringResource(R.string.code_hint)) },
                    keyboardOptions =
                        KeyboardOptions(
                            keyboardType = KeyboardType.Password,
                            imeAction = ImeAction.Done,
                        ),
                    keyboardActions =
                        KeyboardActions(onDone = { if (!working && code.isNotBlank()) connect() }),
                    visualTransformation = PasswordVisualTransformation(),
                    singleLine = true,
                    enabled = !working,
                    modifier = Modifier.fillMaxWidth(),
                )
                error?.let { Text(stringResource(it), color = MaterialTheme.colorScheme.error) }
                Button(
                    onClick = connect,
                    enabled = code.isNotBlank() && !working,
                    modifier = Modifier.fillMaxWidth().height(52.dp),
                ) {
                    Text(stringResource(if (busy) R.string.connecting else R.string.sign_in))
                }
                if (!working) OwnerButton()
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun EntryScreen(
    load: suspend (Int) -> EntryPage,
    onExpired: () -> Unit,
    onOpen: (Entry) -> Unit,
    photoApi: ChromantisApi? = null,
    folderApi: ChromantisApi? = null,
    showFolderPath: Boolean = false,
    allowPhotoEdits: Boolean = false,
    allowExportSelection: Boolean = false,
    allowCollage: Boolean = allowExportSelection,
    initialOffset: Int = 0,
    onPageLoaded: ((Int) -> Unit)? = null,
    galleryDetails: (@Composable () -> Unit)? = null,
    galleryActions: @Composable () -> Unit = {},
    header: @Composable (EntryPage) -> Unit = {},
) {
    var offset by rememberSaveable { mutableIntStateOf(initialOffset) }
    var reload by remember { mutableIntStateOf(0) }
    key(offset, reload) {
        // Register scroll state before the asynchronous page load, including on Back.
        val listState = rememberSaveable(saver = LazyListState.Saver) { LazyListState() }
        val gridState = rememberSaveable(saver = LazyGridState.Saver) { LazyGridState() }
        LoadContent(
            onExpired,
            load = { load(offset) },
            fallbackHeader = { galleryDetails?.invoke() },
        ) { page ->
            val isGallery = galleryDetails != null
            val canCollage =
                allowCollage && page.hasThumbnails && Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q
            val canSelect = allowPhotoEdits || allowExportSelection || canCollage
            if (onPageLoaded != null) {
                LaunchedEffect(page) {
                    if (page.entries.isEmpty() && offset > 0) offset = 0
                    else if (page.entries.isNotEmpty()) onPageLoaded(offset)
                }
            }
            var selected by rememberSaveable { mutableStateOf<List<String>?>(null) }
            var edit by remember { mutableStateOf(false) }
            var review by remember { mutableStateOf(false) }
            var collage by remember { mutableStateOf(false) }
            var saved by rememberSaveable { mutableStateOf(false) }
            val selection = selected
            BackHandler(selection != null && !edit) { selected = null }
            BoxWithConstraints(Modifier.fillMaxSize()) {
                val controlArea =
                    if (isGallery) {
                        Modifier.fillMaxWidth()
                            .heightIn(max = maxHeight * .65f)
                            .verticalScroll(rememberScrollState())
                            .padding(bottom = 6.dp)
                    } else Modifier
                Column(Modifier.fillMaxSize()) {
                    header(page)
                    Column(controlArea) {
                        if (selection == null) galleryDetails?.invoke()
                        if (page.entries.isEmpty()) Text(stringResource(R.string.no_results))
                        if (saved) {
                            Text(stringResource(R.string.photo_tags_saved))
                        }
                        if (selection == null) {
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                if (canSelect && page.entries.isNotEmpty()) {
                                    val select = {
                                        saved = false
                                        selected = arrayListOf<String>()
                                    }
                                    if (isGallery) {
                                        FilledTonalButton(onClick = select) {
                                            Text(stringResource(R.string.select_photos))
                                        }
                                    } else {
                                        TextButton(onClick = select) {
                                            Text(stringResource(R.string.select_photos))
                                        }
                                    }
                                    if (allowPhotoEdits && page.hasThumbnails) {
                                        TextButton(onClick = { review = true }) {
                                            Text(stringResource(R.string.review_photos))
                                        }
                                    }
                                }
                                galleryActions()
                            }
                        } else {
                            Text(
                                pluralStringResource(
                                    R.plurals.selected_photo_count,
                                    selection.size,
                                    selection.size,
                                ),
                                style = MaterialTheme.typography.titleMedium,
                                modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                            )
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                if (allowPhotoEdits) {
                                    Button(
                                        onClick = { edit = true },
                                        enabled = selection.isNotEmpty(),
                                    ) {
                                        Text(stringResource(R.string.tag_photos))
                                    }
                                }
                                TextButton(onClick = { selected = null }) {
                                    Text(stringResource(R.string.cancel))
                                }
                            }
                            if (allowExportSelection && photoApi != null) {
                                ExportSelection(photoApi, selection, onExpired)
                            }
                            if (
                                canCollage &&
                                    selection.size in 2..MAX_COLLAGE_PHOTOS &&
                                    photoApi != null
                            ) {
                                TextButton(onClick = { collage = true }) {
                                    Text(stringResource(R.string.make_collage))
                                }
                                if (collage) {
                                    PhotoCollage(photoApi, selection, onExpired) { collage = false }
                                }
                            }
                        }
                    }
                    if (photoApi != null) {
                        val minPhotoWidth =
                            if (!isGallery) 110.dp
                            else if (LocalDensity.current.fontScale >= 1.5f) 188.dp else 140.dp
                        LazyVerticalGrid(
                            columns = GridCells.Adaptive(minPhotoWidth),
                            state = gridState,
                            modifier = Modifier.weight(1f),
                            contentPadding = PaddingValues(bottom = 12.dp),
                            verticalArrangement =
                                Arrangement.spacedBy(if (isGallery) 12.dp else 8.dp),
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            items(page.entries, key = { it.path }) { entry ->
                                val checked = selection?.contains(entry.path) == true
                                val tile =
                                    if (selection != null) {
                                        Modifier.toggleable(checked, role = Role.Checkbox) { select
                                            ->
                                            val current = selected.orEmpty()
                                            selected =
                                                if (select && entry.path !in current)
                                                    current + entry.path
                                                else if (!select) current - entry.path else current
                                        }
                                    } else if (canSelect) {
                                        Modifier.combinedClickable(
                                            onClick = { onOpen(entry) },
                                            onLongClickLabel =
                                                stringResource(R.string.select_photos),
                                            onLongClick = {
                                                saved = false
                                                selected = arrayListOf(entry.path)
                                            },
                                        )
                                    } else {
                                        Modifier.clickable { onOpen(entry) }
                                    }
                                Column(
                                    tile
                                        .heightIn(min = 48.dp)
                                        .padding(if (isGallery) 0.dp else 4.dp),
                                    verticalArrangement = Arrangement.spacedBy(4.dp),
                                ) {
                                    if (isGallery && page.hasThumbnails) {
                                        Box {
                                            Thumbnail(
                                                photoApi,
                                                entry,
                                                onExpired,
                                                modifier =
                                                    Modifier.fillMaxWidth()
                                                        .aspectRatio(4f / 3)
                                                        .clip(RoundedCornerShape(12.dp)),
                                            )
                                            if (selection != null) {
                                                Surface(
                                                    modifier =
                                                        Modifier.align(Alignment.TopStart)
                                                            .padding(6.dp),
                                                    shape = RoundedCornerShape(6.dp),
                                                    color = MaterialTheme.colorScheme.surface,
                                                ) {
                                                    Box(Modifier.padding(4.dp)) {
                                                        Checkbox(checked, onCheckedChange = null)
                                                    }
                                                }
                                            }
                                        }
                                    } else {
                                        if (selection != null)
                                            Checkbox(checked, onCheckedChange = null)
                                        if (page.hasThumbnails)
                                            Thumbnail(photoApi, entry, onExpired)
                                    }
                                    Text(
                                        entry.title,
                                        modifier =
                                            Modifier.padding(
                                                horizontal = if (isGallery) 4.dp else 0.dp
                                            ),
                                        style =
                                            if (isGallery) MaterialTheme.typography.bodyMedium
                                            else MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        maxLines = 2,
                                        overflow = TextOverflow.Ellipsis,
                                    )
                                }
                            }
                        }
                    } else {
                        LazyColumn(
                            Modifier.weight(1f),
                            state = listState,
                            verticalArrangement = Arrangement.spacedBy(12.dp),
                        ) {
                            items(page.entries, key = { it.path }) { entry ->
                                AlbumFolderCard(
                                    entry,
                                    folderApi,
                                    onExpired,
                                    showPath = showFolderPath,
                                ) {
                                    onOpen(entry)
                                }
                            }
                        }
                    }
                    if (selection == null && (offset > 0 || page.nextOffset != null)) {
                        FlowRow {
                            if (offset > 0)
                                TextButton(onClick = { offset -= ChromantisApi.pageSize }) {
                                    Text(stringResource(R.string.previous))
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
            if (edit && !selection.isNullOrEmpty() && photoApi != null) {
                PhotoTagDialog(
                    photoApi,
                    selection,
                    onExpired,
                    onClose = { edit = false },
                    onReselect = {
                        edit = false
                        selected = null
                        reload++
                    },
                    onSaved = {
                        edit = false
                        selected = null
                        saved = true
                    },
                )
            }
            if (review && photoApi != null) {
                PhotoSwipeReview(
                    api = photoApi,
                    entries = page.entries,
                    onExpired = onExpired,
                    onClose = { review = false },
                    onReload = { reload++ },
                    onSaved = {
                        review = false
                        saved = true
                    },
                )
            }
        }
    }
}

@Composable
internal fun Thumbnail(
    api: ChromantisApi,
    entry: Entry,
    onExpired: () -> Unit,
    modifier: Modifier = Modifier.fillMaxWidth().height(100.dp).clip(RoundedCornerShape(16.dp)),
    contentScale: ContentScale = ContentScale.Crop,
    identity: String? = entry.identity,
    onReady: () -> Unit = {},
) {
    var result by
        remember(api, entry.path, identity) {
            mutableStateOf<Result<android.graphics.Bitmap>?>(null)
        }
    LaunchedEffect(api, entry.path, identity) {
        val loaded = attempt { api.thumbnail(entry.path, identity) }
        result = loaded
        if (loaded.isSuccess) onReady()
        else if (loaded.exceptionOrNull()?.hasStatus(401) == true) onExpired()
    }
    Surface(modifier = modifier, color = MaterialTheme.colorScheme.surfaceVariant) {
        val bitmap = result?.getOrNull()
        if (bitmap != null)
            Image(
                bitmap.asImageBitmap(),
                null,
                contentScale = contentScale,
                modifier = Modifier.testTag("thumbnail:${entry.path}"),
            )
        else if (result?.isFailure == true) {
            Box(contentAlignment = Alignment.Center) {
                Text(stringResource(R.string.thumbnail_unavailable), Modifier.padding(4.dp))
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ExportSelection(api: ChromantisApi, paths: List<String>, onExpired: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var job by remember { mutableStateOf<Job?>(null) }
    var status by remember(paths) { mutableIntStateOf(0) }
    var savedPaths by remember { mutableStateOf(setOf<String>()) }
    val unsaved = paths.filterNot { it in savedPaths }
    val savedCount = paths.size - unsaved.size

    fun startTransfer(progress: Int, action: suspend () -> Unit) {
        status = progress
        job =
            scope.launch {
                try {
                    val error = attempt(action).exceptionOrNull()
                    if (error?.hasStatus(401) == true) onExpired()
                    status =
                        when {
                            error?.hasStatus(413) == true -> R.string.original_size_limit
                            error is ResponseTooLarge -> R.string.share_size_limit
                            error != null -> errorLabel(error)
                            else -> 0
                        }
                } finally {
                    job = null
                }
            }
    }

    FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            TextButton(
                enabled = job == null && unsaved.size in 1..MAX_SHARE_PHOTOS,
                onClick = {
                    startTransfer(R.string.saving_selection) {
                        var remaining = 32 shl 20
                        for (path in unsaved) {
                            currentCoroutineContext().ensureActive()
                            val bytes = api.originalBytes(path, remaining)
                            remaining -= bytes.size
                            currentCoroutineContext().ensureActive()
                            // Finish recording an already-started write even if the user cancels.
                            withContext(NonCancellable) {
                                saveOriginal(context.contentResolver, path, bytes)
                                savedPaths = savedPaths + path
                            }
                        }
                    }
                },
            ) {
                Text(stringResource(R.string.save_selection))
            }
        }
        TextButton(
            enabled = job == null && paths.size in 1..MAX_SHARE_PHOTOS,
            onClick = {
                startTransfer(R.string.preparing_share) {
                    val send = prepareOriginalShare(context, paths, api::originalBytes)
                    context.startActivity(Intent.createChooser(send, null))
                }
            },
        ) {
            Text(stringResource(R.string.share_selection))
        }
    }
    if (job != null) {
        TextButton(
            onClick = {
                job?.cancel()
                status = 0
            }
        ) {
            Text(stringResource(R.string.cancel_share))
        }
    }
    if (paths.size > MAX_SHARE_PHOTOS)
        Text(stringResource(R.string.share_count_limit, MAX_SHARE_PHOTOS))
    if (status != 0) Text(stringResource(status))
    if (savedCount > 0)
        Text(pluralStringResource(R.plurals.saved_original_count, savedCount, savedCount))
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun OriginalPhoto(
    api: ChromantisApi,
    path: String,
    title: String,
    onExpired: () -> Unit,
    fillViewport: Boolean = false,
) {
    LoadContent(onExpired, load = { api.photo(path) }, failureLabel = ::originalErrorLabel) { bitmap
        ->
        val context = LocalContext.current
        val scope = rememberCoroutineScope()
        var working by remember(path) { mutableStateOf(false) }
        var saved by remember(path) { mutableStateOf(false) }
        var status by remember(path) { mutableIntStateOf(0) }
        fun transfer(success: Int = 0, action: suspend (ByteArray) -> Unit) {
            working = true
            status = R.string.loading
            scope.launch {
                val error = attempt { action(api.originalBytes(path)) }.exceptionOrNull()
                working = false
                if (error?.hasStatus(401) == true) onExpired()
                else status = if (error == null) success else originalErrorLabel(error)
            }
        }
        Column(if (fillViewport) Modifier.fillMaxSize() else Modifier) {
            if (fillViewport) {
                Surface(
                    modifier = Modifier.fillMaxWidth().weight(1f),
                    color = MaterialTheme.colorScheme.surfaceContainer,
                    shape = RoundedCornerShape(14.dp),
                ) {
                    Image(
                        bitmap.asImageBitmap(),
                        title,
                        Modifier.fillMaxSize(),
                        contentScale = ContentScale.Fit,
                    )
                }
            }
            FlowRow(
                Modifier.padding(vertical = if (fillViewport) 8.dp else 0.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    Button(
                        enabled = !working && !saved,
                        onClick = {
                            transfer(R.string.original_saved) { bytes ->
                                saveOriginal(context.contentResolver, path, bytes)
                                saved = true
                            }
                        },
                    ) {
                        Text(stringResource(R.string.save_original))
                    }
                }
                OutlinedButton(
                    enabled = !working,
                    onClick = {
                        transfer { bytes ->
                            val send = prepareOriginalShare(context, path, bytes)
                            context.startActivity(Intent.createChooser(send, null))
                        }
                    },
                ) {
                    Text(stringResource(R.string.share_original))
                }
            }
            if (status != 0) {
                Text(
                    stringResource(status),
                    modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                )
            }
            if (!fillViewport) {
                Image(
                    bitmap.asImageBitmap(),
                    title,
                    Modifier.fillMaxWidth(),
                    contentScale = ContentScale.Fit,
                )
            }
        }
    }
}

@Composable
internal fun <T> LoadContent(
    onExpired: () -> Unit,
    load: suspend () -> T,
    failureLabel: (Throwable) -> Int = ::errorLabel,
    fallbackHeader: @Composable () -> Unit = {},
    content: @Composable (T) -> Unit,
) {
    var revision by remember { mutableIntStateOf(0) }
    var result by remember(revision) { mutableStateOf<Result<T>?>(null) }
    LaunchedEffect(revision) {
        val loaded = attempt { load() }
        if (loaded.exceptionOrNull()?.hasStatus(401) == true) onExpired() else result = loaded
    }
    val loaded = result
    if (loaded?.isSuccess != true) fallbackHeader()
    if (loaded == null) Text(stringResource(R.string.loading))
    else
        loaded.fold(
            onSuccess = { content(it) },
            onFailure = {
                val label = failureLabel(it)
                Text(stringResource(label))
                if (label != R.string.original_size_limit) {
                    TextButton(onClick = { revision++ }) { Text(stringResource(R.string.retry)) }
                }
            },
        )
}

internal suspend fun <T> attempt(action: suspend () -> T): Result<T> =
    try {
        Result.success(action())
    } catch (error: CancellationException) {
        throw error
    } catch (error: Exception) {
        Result.failure(error)
    }

internal fun Throwable.hasStatus(status: Int) =
    this is ChromantisApi.HttpFailure && this.status == status

private fun originalErrorLabel(error: Throwable) =
    if (error.hasStatus(413) || error is ResponseTooLarge) R.string.original_size_limit
    else errorLabel(error)

internal fun errorLabel(error: Throwable) =
    when {
        error is FolderOrderUnsupported -> R.string.folder_order_unsupported
        error is FolderNameUnsupported -> R.string.folder_name_unsupported
        error is AnniversaryUnsupported -> R.string.album_anniversary_unsupported
        error is SSLException -> R.string.untrusted_certificate
        error is java.net.UnknownHostException ||
            error is java.net.ConnectException ||
            error is java.net.SocketTimeoutException ||
            error is java.net.NoRouteToHostException -> R.string.server_unreachable
        error is UnexpectedFamilyAuthorization ||
            (error is ChromantisApi.HttpFailure && error.status in 502..504) ->
            R.string.server_temporarily_unavailable
        error.hasStatus(404) || error.hasStatus(422) -> R.string.content_unavailable
        error.hasStatus(403) -> R.string.operation_forbidden
        else -> R.string.request_failed
    }

internal fun addressCheckErrorLabel(error: Throwable) =
    when (val label = errorLabel(error)) {
        R.string.server_unreachable,
        R.string.untrusted_certificate,
        R.string.server_temporarily_unavailable -> label
        else -> R.string.address_check_unexpected
    }

internal fun signInErrorLabel(error: Throwable) =
    when {
        error.hasStatus(401) -> R.string.invalid_code
        error is IOException && error !is SSLException && error !is ChromantisApi.HttpFailure ->
            R.string.sign_in_connection_failed
        else -> errorLabel(error)
    }
