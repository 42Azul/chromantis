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
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.FilledTonalIconButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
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
import androidx.compose.runtime.CompositionLocalProvider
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
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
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
    PLACES,
    PLACE_ALBUMS,
    PHOTOS,
    ORIGINAL,
    REVIEW,
    PICK_ALBUM,
    CLASSIFY_PHOTOS,
}

internal data class Page(
    val level: Level,
    val title: String,
    val path: String? = null,
    val photo: PhotoPosition? = null,
)

internal val explorerPagesSaver =
    listSaver<List<Page>, String>(
        save = { pages ->
            pages.flatMap {
                listOf(it.level.name, it.title, it.path.orEmpty(), it.photo?.encode().orEmpty())
            }
        },
        restore = { fields ->
            fields.chunked(4).map { (level, title, path, photo) ->
                Page(
                    Level.valueOf(level),
                    title,
                    path.ifEmpty { null },
                    PhotoPosition.decode(photo),
                )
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
    val placesTitle = stringResource(R.string.places)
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
    var focusSearch by rememberSaveable { mutableStateOf(false) }
    var lastGridPage by remember(api) { mutableStateOf<EntryPage?>(null) }
    var returnToPhoto by remember { mutableStateOf<PhotoPosition?>(null) }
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
        returnToPhoto = page.photo?.takeIf { index == depth - 1 }
        for (removed in depth downTo index + 1) {
            savedScreens.removeState("${workspace.level.name}:$removed")
        }
        pages = pages.take(index + 1)
    }
    fun goBack() {
        if (depth > 0) goToAncestor(depth - 1) else pages = listOf(workspaces.first())
    }
    fun openAlbum(entry: Entry) {
        galleryStartOffset = 0
        pages = pages + Page(Level.PHOTOS, entry.title, entry.path)
    }
    fun openPlaceAlbums(name: String, placeId: Long?) {
        pages = pages + Page(Level.PLACE_ALBUMS, name, placeId?.toString())
    }

    fun openPlace(place: PlaceEntry) = openPlaceAlbums(place.name, place.placeId)
    fun openPhoto(photo: Page, grid: EntryPage) {
        lastGridPage = grid
        pages = pages + photo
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
        } else if (page.level != Level.ORIGINAL) {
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
                familyApi = api,
                onClose = { showSettings = false },
                onIndex = {
                    showSettings = false
                    pages = pages + Page(Level.INDEX, indexTitle)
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
            CompositionLocalProvider(LocalPhotoReturn provides returnToPhoto) {
                LaunchedEffect(screenKey) { returnToPhoto = null }
                savedScreens.SaveableStateProvider(screenKey) {
                    when (page.level) {
                        Level.INDEX -> IndexStatusScreen(api, expire)
                        Level.PLACES -> PlaceDirectory(api, expire, ::openPlaceAlbums)
                        Level.PLACE_ALBUMS ->
                            EntryScreen(
                                load = { offset ->
                                    api.albums(
                                        "",
                                        offset,
                                        order = "timeline",
                                        placeId = page.path?.toLong(),
                                        placeLabel = page.title.takeIf { page.path == null },
                                    )
                                },
                                onExpired = expire,
                                folderApi = api,
                                onOpen = ::openAlbum,
                            )
                        Level.PEOPLE ->
                            PeopleDirectory(
                                api,
                                expire,
                                onConfirmed = {
                                    pages = pages + Page(Level.CONFIRMED, confirmedTitle)
                                },
                            ) { person ->
                                val id = requireNotNull(person.identity)
                                pages = pages + Page(Level.PERSON, person.title, id)
                            }
                        Level.PERSON ->
                            PersonDirectoryDetail(
                                api,
                                requireNotNull(page.path),
                                expire,
                                onPhotos = {
                                    pages =
                                        pages + Page(Level.CONFIRMED, confirmedTitle, page.title)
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
                                onOpen = ::openAlbum,
                            )
                        Level.ASK -> {
                            AlbumSearch(
                                api,
                                expire,
                                photoSearchBookmarks = photoSearchBookmarks,
                                onSavePhotoSearch = onSavePhotoSearch,
                                onPeople = { pages = pages + Page(Level.PEOPLE, peopleTitle) },
                                onPlaces = { pages = pages + Page(Level.PLACES, placesTitle) },
                                onPlace = ::openPlace,
                                focusSearch = focusSearch,
                                onFocused = { focusSearch = false },
                                onOpenPhoto = ::openPhoto,
                                onOpen = ::openAlbum,
                            )
                        }
                        Level.ALBUM_TAG ->
                            AlbumSearch(
                                api,
                                expire,
                                onOpenPhoto = ::openPhoto,
                                onOpen = ::openAlbum,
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
                                onOpen = ::openPhoto,
                            )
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
                                onOpen = ::openPhoto,
                            )
                        Level.YEARS -> {
                            val libraryHeader: @Composable () -> Unit = {
                                LibraryYearsHeader(
                                    today = today(),
                                    onSearch = {
                                        savedScreens.removeState("${Level.ASK.name}:0")
                                        focusSearch = true
                                        pages = listOf(workspaces.last())
                                    },
                                    onAnniversary = {
                                        val monthDay = today().toString().takeLast(5)
                                        pages =
                                            pages +
                                                Page(Level.ANNIVERSARY, anniversaryTitle, monthDay)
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
                                    api,
                                    years,
                                    expire,
                                    onOpen = {
                                        pages = pages + Page(Level.ALBUMS, it.title, it.path)
                                    },
                                    header = libraryHeader,
                                )
                            }
                        }
                        Level.ANNIVERSARY ->
                            AnniversaryBrowser(api, requireNotNull(page.path), expire, ::openAlbum)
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
                                                if (picking)
                                                    Page(Level.REVIEW, reviewTitle, entry.path)
                                                else Page(Level.PHOTOS, entry.title, entry.path)
                                    },
                                )
                            }
                        }
                        Level.PHOTOS -> {
                            val browsingFromSearch =
                                workspace.level == Level.ASK ||
                                    pages.any {
                                        it.level == Level.ALBUM_TAG ||
                                            it.level == Level.PERSON_ALBUMS
                                    }
                            val path = requireNotNull(page.path)
                            val albumTags = rememberTags(api, path, expire) { api.albumTags(path) }
                            EntryScreen(
                                photos =
                                    PhotoGrid(api, PhotoFeed(FeedKind.ALBUM, path), ::openPhoto),
                                onExpired = expire,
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
                                onReviewAlbum =
                                    if (browsingFromSearch) null
                                    else
                                        ({ pages = pages + Page(Level.REVIEW, reviewTitle, path) }),
                                galleryActions = { OwnerAlbumButton(Entry(page.title, path), api) },
                            )
                        }
                        Level.ORIGINAL -> {
                            FamilyViewer(
                                api,
                                page,
                                lastGridPage,
                                expire,
                                onClose = ::goBack,
                                albumTitle =
                                    pages
                                        .getOrNull(depth - 1)
                                        ?.takeIf { it.level == Level.PHOTOS }
                                        ?.title,
                                onPhoto = { current, grid ->
                                    lastGridPage = grid
                                    pages = pages.dropLast(1) + current
                                },
                                onTag = { pages = pages + Page(Level.PHOTO_TAG, search, it) },
                                onAlbum = ::openAlbum,
                            )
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
                                photos =
                                    PhotoGrid(api, PhotoFeed(FeedKind.ALBUM, path), ::openPhoto),
                                onExpired = expire,
                                allowPhotoEdits = true,
                                galleryDetails = { GalleryPath(path) },
                            )
                        }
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
                var expanded by remember { mutableStateOf(false) }
                val options =
                    mapOf(
                        "" to R.string.folder_order_index,
                        "name" to R.string.folder_order_name,
                        "timeline" to R.string.folder_order_date,
                    )
                Box {
                    val label = stringResource(options.getValue(order))
                    val description = stringResource(R.string.folder_order, label)
                    TextButton(
                        onClick = { expanded = true },
                        modifier = Modifier.semantics { contentDescription = description },
                    ) {
                        LibraryIcon(R.drawable.ic_order, Modifier.size(20.dp))
                        Spacer(Modifier.size(8.dp))
                        Text(label)
                    }
                    DropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
                        options.forEach { (value, title) ->
                            DropdownMenuItem(
                                text = { Text(stringResource(title)) },
                                modifier = Modifier.semantics { selected = order == value },
                                onClick = {
                                    expanded = false
                                    onOrder(value)
                                },
                            )
                        }
                    }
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
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = Modifier.horizontalScroll(rememberScrollState()),
        maxLines = 1,
    )
}

@Composable
internal fun rememberTags(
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
internal fun TagShortcuts(
    tags: List<String>,
    descriptionRes: Int,
    enabled: Boolean = true,
    onOpen: (String) -> Unit,
) {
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
                enabled = enabled,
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
            maxLines = 2,
            overflow = TextOverflow.Ellipsis,
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.SemiBold,
        )
    }
}

@Composable
internal fun BackButton(onClick: () -> Unit) {
    FilledTonalIconButton(onClick = onClick, modifier = Modifier.size(48.dp)) {
        Icon(
            painterResource(R.drawable.ic_back),
            contentDescription = stringResource(R.string.back),
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun EntryScreen(
    load: (suspend (Int) -> EntryPage)? = null,
    onExpired: () -> Unit,
    onOpen: ((Entry) -> Unit)? = null,
    photos: PhotoGrid? = null,
    folderApi: ChromantisApi? = null,
    tagList: Boolean = false,
    showFolderPath: Boolean = false,
    allowPhotoEdits: Boolean = false,
    allowExportSelection: Boolean = false,
    allowCollage: Boolean = allowExportSelection,
    initialOffset: Int = 0,
    emptyMessage: String? = null,
    onPageLoaded: ((Int) -> Unit)? = null,
    galleryDetails: (@Composable () -> Unit)? = null,
    onReviewAlbum: (() -> Unit)? = null,
    galleryActions: @Composable () -> Unit = {},
    header: @Composable (EntryPage) -> Unit = {},
) {
    require(photos != null || load != null && onOpen != null)
    val photoApi = photos?.api
    val returned = LocalPhotoReturn.current
    val resume = remember { returned?.takeIf { it.feed == photos?.feed } }
    // Swiping may have crossed a page boundary. Load the new page directly on return.
    var navigatedOffset by rememberSaveable { mutableIntStateOf(initialOffset) }
    var resuming by remember { mutableStateOf(resume != null) }
    val offset = if (resuming && resume != null) resume.offset else navigatedOffset
    fun navigateTo(destination: Int) {
        resuming = false
        navigatedOffset = destination
    }
    LaunchedEffect(offset) { navigatedOffset = offset }
    var reload by remember { mutableIntStateOf(0) }
    key(offset, reload) {
        // Register scroll state before the asynchronous page load, including on Back.
        val listState = rememberSaveable(saver = LazyListState.Saver) { LazyListState() }
        val gridState = rememberSaveable(saver = LazyGridState.Saver) { LazyGridState() }
        LoadContent(
            onExpired,
            load = { photos?.load(offset) ?: requireNotNull(load)(offset) },
            failureLabel = {
                if (it.hasStatus(400) && emptyMessage != null) R.string.search_invalid
                else errorLabel(it)
            },
            fallbackHeader = { galleryDetails?.invoke() },
        ) { page ->
            val isGallery = galleryDetails != null
            fun open(entry: Entry) {
                if (photos == null) {
                    requireNotNull(onOpen)(entry)
                } else {
                    val position = PhotoPosition(photos.feed, offset + page.entries.indexOf(entry))
                    photos.onOpen(Page(Level.ORIGINAL, entry.title, entry.path, position), page)
                }
            }
            if (resuming && resume != null && page.entries.isNotEmpty()) {
                LaunchedEffect(gridState) {
                    val position = (resume.index - offset).coerceIn(page.entries.indices)
                    if (gridState.layoutInfo.visibleItemsInfo.none { it.index == position })
                        gridState.scrollToItem(position)
                    resuming = false
                }
            }
            val canCollage =
                allowCollage && page.hasThumbnails && Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q
            val canSelect = allowPhotoEdits || allowExportSelection || canCollage
            if (onPageLoaded != null) {
                LaunchedEffect(page) {
                    if (page.entries.isEmpty() && offset > 0) navigateTo(0)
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
                        if (page.entries.isEmpty())
                            Text(emptyMessage ?: stringResource(R.string.no_results))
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
                                }
                                galleryActions()
                                val canReview =
                                    allowPhotoEdits &&
                                        page.hasThumbnails &&
                                        page.entries.isNotEmpty()
                                if (canReview || onReviewAlbum != null) {
                                    Box {
                                        var expanded by remember { mutableStateOf(false) }
                                        IconButton(onClick = { expanded = true }) {
                                            Icon(
                                                painterResource(R.drawable.ic_more),
                                                stringResource(R.string.gallery_more),
                                            )
                                        }
                                        DropdownMenu(
                                            expanded,
                                            onDismissRequest = { expanded = false },
                                        ) {
                                            if (onReviewAlbum != null) {
                                                DropdownMenuItem(
                                                    text = {
                                                        Text(stringResource(R.string.review_album))
                                                    },
                                                    onClick = {
                                                        expanded = false
                                                        onReviewAlbum()
                                                    },
                                                )
                                            }
                                            if (canReview) {
                                                DropdownMenuItem(
                                                    text = {
                                                        Text(stringResource(R.string.review_photos))
                                                    },
                                                    onClick = {
                                                        expanded = false
                                                        review = true
                                                    },
                                                )
                                            }
                                        }
                                    }
                                }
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
                            if (!isGallery && LocalDensity.current.fontScale < 1.5f) 101.dp
                            else if (LocalDensity.current.fontScale >= 1.5f) 188.dp else 140.dp
                        LazyVerticalGrid(
                            columns = GridCells.Adaptive(minPhotoWidth),
                            state = gridState,
                            modifier = Modifier.weight(1f),
                            contentPadding = PaddingValues(bottom = 12.dp),
                            verticalArrangement =
                                Arrangement.spacedBy(if (isGallery) 12.dp else 8.dp),
                            horizontalArrangement =
                                Arrangement.spacedBy(if (isGallery) 8.dp else 5.dp),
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
                                            onClick = { open(entry) },
                                            onLongClickLabel =
                                                stringResource(R.string.select_photos),
                                            onLongClick = {
                                                saved = false
                                                selected = arrayListOf(entry.path)
                                            },
                                        )
                                    } else {
                                        Modifier.clickable { open(entry) }
                                    }
                                Column(
                                    tile.heightIn(min = 48.dp),
                                    verticalArrangement = Arrangement.spacedBy(4.dp),
                                ) {
                                    if (page.hasThumbnails) {
                                        Box {
                                            Thumbnail(
                                                photoApi,
                                                entry,
                                                onExpired,
                                                modifier =
                                                    Modifier.fillMaxWidth()
                                                        .aspectRatio(if (isGallery) 4f / 3 else 1f)
                                                        .clip(
                                                            RoundedCornerShape(
                                                                if (isGallery) 9.dp else 5.dp
                                                            )
                                                        ),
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
                                    }
                                    Text(
                                        if (entry.matchSources.isEmpty()) entry.title
                                        else
                                            entry.albumTitle?.let(::albumDisplayTitle)
                                                ?: entry.title,
                                        modifier =
                                            Modifier.padding(
                                                horizontal = if (isGallery) 4.dp else 0.dp
                                            ),
                                        style =
                                            if (isGallery) MaterialTheme.typography.bodyMedium
                                            else MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        maxLines = if (isGallery) 2 else 1,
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
                                if (tagList) {
                                    Surface(
                                        onClick = { open(entry) },
                                        shape = MaterialTheme.shapes.medium,
                                        color = MaterialTheme.colorScheme.surfaceContainer,
                                    ) {
                                        Text(
                                            entry.title.replaceFirstChar { it.titlecase() },
                                            Modifier.fillMaxWidth().padding(16.dp),
                                            style = MaterialTheme.typography.titleMedium,
                                        )
                                    }
                                } else
                                    AlbumFolderCard(
                                        entry,
                                        folderApi,
                                        onExpired,
                                        showPath = showFolderPath,
                                    ) {
                                        open(entry)
                                    }
                            }
                        }
                    }
                    if (selection == null && (offset > 0 || page.nextOffset != null)) {
                        FlowRow {
                            if (offset > 0)
                                TextButton(
                                    onClick = { navigateTo(offset - ChromantisApi.pageSize) }
                                ) {
                                    Text(stringResource(R.string.previous))
                                }
                            page.nextOffset?.let { next ->
                                TextButton(onClick = { navigateTo(next) }) {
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
    modifier: Modifier,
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
internal fun OriginalPhoto(api: ChromantisApi, path: String, title: String, onExpired: () -> Unit) {
    LoadContent(onExpired, load = { api.photo(path) }, failureLabel = ::originalErrorLabel) { bitmap
        ->
        Column {
            Image(
                bitmap.asImageBitmap(),
                title,
                Modifier.fillMaxWidth(),
                contentScale = ContentScale.Fit,
            )
            OriginalActions(api, path, onExpired)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun OriginalActions(
    api: ChromantisApi,
    path: String,
    onExpired: () -> Unit,
    enabled: Boolean = true,
    onTransfer: (Boolean) -> Unit = {},
) {
    key(path) {
        val context = LocalContext.current
        val scope = rememberCoroutineScope()
        var working by remember(path) { mutableStateOf(false) }
        var saved by remember(path) { mutableStateOf(false) }
        var status by remember(path) { mutableIntStateOf(0) }
        fun transfer(success: Int = 0, action: suspend (ByteArray) -> Unit) {
            working = true
            onTransfer(true)
            status = R.string.loading
            scope.launch {
                val error = attempt { action(api.originalBytes(path)) }.exceptionOrNull()
                working = false
                onTransfer(false)
                if (error?.hasStatus(401) == true) onExpired()
                else status = if (error == null) success else originalErrorLabel(error)
            }
        }
        Column {
            FlowRow(
                Modifier.padding(vertical = 6.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    Button(
                        enabled = enabled && !working && !saved,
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
                    enabled = enabled && !working,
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

internal fun originalErrorLabel(error: Throwable) =
    if (error.hasStatus(413) || error is ResponseTooLarge) R.string.original_size_limit
    else errorLabel(error)

internal fun errorLabel(error: Throwable) =
    when {
        error is FolderOrderUnsupported -> R.string.folder_order_unsupported
        error is FolderNameUnsupported -> R.string.folder_name_unsupported
        error is AnniversaryUnsupported -> R.string.album_anniversary_unsupported
        error is PlaceDirectoryUnsupported -> R.string.places_unsupported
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
