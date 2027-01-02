package org.chromantis.android

import android.content.ClipData
import android.content.ClipboardManager
import android.content.ContentValues
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.Build
import android.os.Environment
import android.os.PersistableBundle
import android.provider.MediaStore
import android.util.Log
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.unit.dp
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import java.io.File
import java.security.KeyStore
import java.security.cert.CertificateFactory
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.TrustManagerFactory
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** Hosts production composables without opening the activity's saved family preferences. */
@OptIn(androidx.compose.ui.test.ExperimentalTestApi::class)
@RunWith(AndroidJUnit4::class)
class FamilyComposeTest {
    @get:Rule val compose = createComposeRule()

    private fun capture(name: String, node: SemanticsNodeInteraction = compose.onRoot()) {
        val mode = InstrumentationRegistry.getArguments().getString("captureScreenshots")
        if (mode == "summary") {
            if (
                name.substringBeforeLast('-') !in
                    setOf(
                        "owner",
                        "guest-grid",
                        "folders",
                        "words",
                        "grant",
                        "registration",
                        "activity",
                        "map",
                        "discover",
                        "visual-tags",
                        "places",
                        "gallery",
                        "albums",
                        "tags",
                        "search",
                    )
            )
                return
        } else if (mode != "true") return
        Log.i("ChromantisFixture", "Capture $name")
        if (Build.VERSION.SDK_INT < 29) return
        val values =
            ContentValues().apply {
                put(MediaStore.MediaColumns.DISPLAY_NAME, "$name.png")
                put(MediaStore.MediaColumns.MIME_TYPE, "image/png")
                put(
                    MediaStore.MediaColumns.RELATIVE_PATH,
                    "${Environment.DIRECTORY_DOWNLOADS}/chromantis-compose",
                )
                put(MediaStore.MediaColumns.IS_PENDING, 1)
            }
        val resolver = InstrumentationRegistry.getInstrumentation().targetContext.contentResolver
        val uri = requireNotNull(resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values))
        try {
            requireNotNull(resolver.openOutputStream(uri)).use {
                // Capture the Compose surface after draw, excluding clipboard and system overlays.
                val screenshot = node.captureToImage().asAndroidBitmap()
                try {
                    check(screenshot.compress(Bitmap.CompressFormat.PNG, 100, it))
                } finally {
                    screenshot.recycle()
                }
            }
            values.clear()
            values.put(MediaStore.MediaColumns.IS_PENDING, 0)
            resolver.update(uri, values, null, null)
        } catch (error: Exception) {
            resolver.delete(uri, null, null)
            throw error
        }
    }

    @Test
    fun mapKeepsPinchAndPanOnTheCanvas() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val earth = context.assets.open("earth.bin").use { EarthMap(it.readBytes()) }
        val dark = mutableStateOf(false)
        val places =
            listOf(
                RegisteredPlace(1, "Lisboa", PlacePin(38.72, -9.14), 3),
                RegisteredPlace(2, "Madrid", PlacePin(40.42, -3.70), 5),
                RegisteredPlace(3, "Barcelona", PlacePin(41.38, 2.17), 2),
                RegisteredPlace(4, "Málaga", PlacePin(36.72, -4.42), 4),
                RegisteredPlace(5, "Torre del Mar", PlacePin(36.74, -4.09), 1),
                RegisteredPlace(6, "Bilbao", PlacePin(43.26, -2.94), 2),
            )
        compose.setContent {
            MaterialTheme(colorScheme = if (dark.value) darkPalette else lightPalette) {
                Surface(Modifier.fillMaxSize()) {
                    Column(Modifier.padding(16.dp)) {
                        androidx.compose.material3.Text(
                            context.getString(R.string.places),
                            style = MaterialTheme.typography.headlineMedium,
                        )
                        WorldPlaceMap(earth, places) {}
                    }
                }
            }
        }
        val map =
            compose.onNodeWithContentDescription(context.getString(R.string.place_map_description))
        fun zoom() = map.fetchSemanticsNode().config[SemanticsProperties.StateDescription]
        map.assertIsDisplayed()
        val initial = zoom()
        capture("map-light")
        compose.runOnIdle { dark.value = true }
        capture("map-dark")
        map.performTouchInput {
            val distance = width * .09f
            down(0, center - Offset(distance, 0f))
            down(1, center + Offset(distance, 0f))
            repeat(8) { i ->
                val delta = Offset(distance * (1f + (i + 1) / 8f), 0f)
                updatePointerTo(0, center - delta)
                updatePointerTo(1, center + delta)
                move()
            }
            up(0)
            up(1)
        }
        val afterPinch = zoom()
        check(initial != afterPinch)
        map.performTouchInput { swipeUp() }
        assertEquals(afterPinch, zoom())
        compose.onNodeWithText(context.getString(R.string.place_map_fit)).performClick()
        assertEquals(initial, zoom())
    }

    @Test
    fun mapIgnoresCancelledTapsAndKeepsPinchToPanContinuous() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val earth = context.assets.open("earth.bin").use { EarthMap(it.readBytes()) }
        val places = listOf(RegisteredPlace(1, "Lisboa", PlacePin(38.72, -9.14), 3))
        compose.setContent {
            MaterialTheme { Surface(Modifier.fillMaxSize()) { WorldPlaceMap(earth, places) {} } }
        }
        val map =
            compose.onNodeWithContentDescription(context.getString(R.string.place_map_description))
        fun zoom() = map.fetchSemanticsNode().config[SemanticsProperties.StateDescription]
        map.assertIsDisplayed()
        val initial = zoom()
        map.performTouchInput {
            down(0, center)
            up(0)
        }
        map.performTouchInput {
            down(0, center)
            cancel(0L)
        }
        assertEquals(initial, zoom())
        map.performTouchInput {
            down(0, center - Offset(30f, 0f))
            down(1, center + Offset(30f, 0f))
            repeat(4) { i ->
                updatePointerTo(0, center - Offset(30f + i * 14f, 0f))
                updatePointerTo(1, center + Offset(30f + i * 14f, 0f))
                move()
            }
            up(0)
            repeat(4) { i ->
                updatePointerTo(1, center + Offset(86f, 30f + i * 18f))
                move()
            }
            up(1)
        }
        check(initial != zoom())
        assertTrue(zoom().contains("Infinity").not() && zoom().contains("NaN").not())
    }

    @Test
    fun mapStaysFiniteDuringRapidSlidesAndHighZoom() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val earth = context.assets.open("earth.bin").use { EarthMap(it.readBytes()) }
        val places =
            listOf(
                RegisteredPlace(1, "Lisboa", PlacePin(38.72, -9.14), 3),
                RegisteredPlace(2, "Madrid", PlacePin(40.42, -3.70), 5),
            )
        compose.setContent {
            MaterialTheme { Surface(Modifier.fillMaxSize()) { WorldPlaceMap(earth, places) {} } }
        }
        val map =
            compose.onNodeWithContentDescription(context.getString(R.string.place_map_description))
        fun zoom() = map.fetchSemanticsNode().config[SemanticsProperties.StateDescription]
        repeat(6) {
            map.performTouchInput { swipeUp() }
            map.performTouchInput {
                val distance = width * .08f
                down(0, center - Offset(distance, 0f))
                down(1, center + Offset(distance, 0f))
                repeat(5) { i ->
                    val delta = distance + (i + 1) * 42f
                    updatePointerTo(0, center - Offset(delta, 0f))
                    updatePointerTo(1, center + Offset(delta, 0f))
                    move()
                }
                up(0)
                up(1)
            }
        }
        val level = zoom()
        assertTrue(level, level.contains("Infinity").not() && level.contains("NaN").not())
        assertTrue(level, Regex("[0-9.]+").find(level)!!.value.toFloat() <= maxMapZoom)
        map.performTouchInput { swipeLeft() }
        capture("map-stress")
    }

    @Test
    fun retriesTemporaryOutageWithoutExpiringSession() {
        val dark = mutableStateOf(false)
        var attempts = 0
        var expirations = 0
        compose.setContent {
            MaterialTheme(colorScheme = if (dark.value) darkPalette else lightPalette) {
                Surface(Modifier.fillMaxSize()) {
                    Column(Modifier.padding(16.dp)) {
                        LoadContent(
                            onExpired = { expirations++ },
                            load = {
                                when (++attempts) {
                                    1 -> throw java.net.ConnectException("synthetic outage")
                                    2 -> throw ChromantisApi.HttpFailure(503)
                                    else -> "Playa · 2024"
                                }
                            },
                        ) {
                            androidx.compose.material3.Text(it)
                        }
                    }
                }
            }
        }
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        compose.onNodeWithText(context.getString(R.string.server_unreachable)).assertIsDisplayed()
        compose.onNodeWithText(context.getString(R.string.retry)).performClick()
        val paused = context.getString(R.string.server_temporarily_unavailable)
        compose.onNodeWithText(paused).assertIsDisplayed()
        capture("connection-retry-light")
        compose.runOnIdle { dark.value = true }
        compose.onNodeWithText(paused).assertIsDisplayed()
        capture("connection-retry-dark")
        compose.onNodeWithText(context.getString(R.string.retry)).performClick()
        compose.onNodeWithText("Playa · 2024").assertIsDisplayed()
        compose.runOnIdle {
            assertEquals(3, attempts)
            assertEquals(0, expirations)
        }
    }

    @Test
    fun rendersOwnerOverviewInBothAppearances() {
        val dark = mutableStateOf(false)
        val until = "2027-01-08T15:00:00Z"
        val grant = OwnerGrant(7, GrantKind.ALBUM, "Bea", until, null, "Tarde de playa", true)
        val device = OwnerGrant(3, GrantKind.DEVICE, "Tableta de casa", until, null)
        val dashboard =
            OwnerDashboard(
                42,
                306,
                IndexStatus(IndexState.SUCCEEDED, "2026-12-30T10:20:00Z", false),
                true,
                "https://fotos.example.org",
                listOf(device),
                listOf(grant),
                grants = emptyList(),
                privateEnrollment = true,
            )
        var revoked: OwnerGrant? = null
        compose.setContent {
            MaterialTheme(colorScheme = if (dark.value) darkPalette else lightPalette) {
                Surface(Modifier.fillMaxSize()) {
                    Column(
                        Modifier.verticalScroll(rememberScrollState()).padding(20.dp),
                        verticalArrangement =
                            androidx.compose.foundation.layout.Arrangement.spacedBy(12.dp),
                    ) {
                        OwnerOverview(dashboard, false, {}, {}, {}, {}, { revoked = it })
                    }
                }
            }
        }
        compose.onNodeWithText("Bea").performScrollTo().assertIsDisplayed()
        compose.waitForIdle()
        InstrumentationRegistry.getInstrumentation().uiAutomation.waitForIdle(100, 1500)
        capture("owner-light")
        compose.runOnIdle { dark.value = true }
        compose
            .onNodeWithText("Tarde de playa", substring = true)
            .performScrollTo()
            .assertIsDisplayed()
        capture("owner-dark")
        compose.onAllNodesWithText("Revocar").onFirst().performClick()
        compose.runOnIdle { assertEquals(grant, revoked) }
    }

    @Test
    fun ownerChoosesADeviceLimitAndChecksEarlierActivity() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val dark = mutableStateOf(false)
        val issued = mutableStateOf<Pair<String, Int>?>(null)
        var cursor: Long? = null
        val events =
            listOf(
                OwnerActivityEvent(
                    6,
                    "2026-12-30T10:20:00Z",
                    "library_open",
                    "denied",
                    "device",
                    1,
                    3,
                    null,
                    null,
                    null,
                ),
                OwnerActivityEvent(
                    5,
                    "2026-12-30T10:19:00Z",
                    "device_revoke",
                    "ok",
                    "owner",
                    1,
                    3,
                    null,
                    "Móvil",
                    null,
                ),
                OwnerActivityEvent(
                    4,
                    "2026-12-30T10:18:00Z",
                    "album_open",
                    "ok",
                    "device",
                    1,
                    3,
                    null,
                    "Móvil",
                    9,
                ),
            )
        fun item(id: Int) = compose.onNodeWithText(context.getString(id))
        compose.setContent {
            MaterialTheme(colorScheme = if (dark.value) darkPalette else lightPalette) {
                Surface(Modifier.fillMaxSize()) {
                    Column(
                        Modifier.verticalScroll(rememberScrollState()).padding(20.dp),
                        verticalArrangement =
                            androidx.compose.foundation.layout.Arrangement.spacedBy(12.dp),
                    ) {
                        if (issued.value == null) {
                            LibraryGrantForm("https://biblioteca.example.org", false) { label, count
                                ->
                                issued.value = label to count
                            }
                        } else {
                            OwnerActivity(OwnerActivityPage(events, 4), null, false) { cursor = it }
                        }
                    }
                }
            }
        }
        item(R.string.owner_library_create).assertIsNotEnabled()
        item(R.string.owner_library_label).performTextInput("Bea")
        item(R.string.owner_library_max_devices).performTextReplacement("11")
        item(R.string.owner_library_create).assertIsNotEnabled()
        item(R.string.owner_library_max_devices).performTextReplacement("2")
        item(R.string.owner_library_create).performScrollTo().assertIsEnabled()
        capture("grant-light")
        compose.runOnIdle { dark.value = true }
        capture("grant-dark")
        item(R.string.owner_library_create).performClick()
        compose.runOnIdle { assertEquals("Bea" to 2, issued.value) }
        item(R.string.owner_activity).performScrollTo()
        item(R.string.owner_activity_denied).assertIsDisplayed()
        capture("activity-dark")
        compose.runOnIdle { dark.value = false }
        capture("activity-light")
        item(R.string.owner_activity_older).performScrollTo().performClick()
        compose.runOnIdle { assertEquals(4L, cursor) }
    }

    @Test
    fun ownerChoosesWhoCanOpenAnAlbumBeforeSharing() {
        val dashboard =
            OwnerDashboard(
                42,
                306,
                IndexStatus(IndexState.SUCCEEDED, null, false),
                true,
                "https://fotos.example.org",
                emptyList(),
                emptyList(),
            )
        val options = mutableStateOf(dashboard)
        val api = ChromantisApi("https://biblioteca.example.org")
        val album = Entry("Tarde de playa", "2024/2024-07-01_playa")
        val dark = mutableStateOf(false)
        val issued = mutableListOf<String?>()
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        fun item(id: Int) = compose.onNodeWithText(context.getString(id))
        compose.setContent {
            MaterialTheme(colorScheme = if (dark.value) darkPalette else lightPalette) {
                Surface(Modifier.fillMaxSize()) {
                    Column(
                        Modifier.verticalScroll(rememberScrollState()).padding(20.dp),
                        verticalArrangement =
                            androidx.compose.foundation.layout.Arrangement.spacedBy(12.dp),
                    ) {
                        ShareAlbumForm(api, album, options.value, false) {
                            chosen,
                            label,
                            days,
                            origin ->
                            assertEquals(album, chosen)
                            assertEquals("Bea", label)
                            assertEquals(7, days)
                            issued.add(origin)
                        }
                    }
                }
            }
        }
        item(R.string.owner_recipient).performTextInput("Bea")
        item(R.string.owner_create_link).assertIsNotEnabled()
        item(R.string.owner_link_browser).performScrollTo().performClick()
        item(R.string.owner_link_browser_details).assertExists()
        compose.onNodeWithText("Tarde de playa").performScrollTo()
        capture("owner-link-light")
        compose.runOnIdle { dark.value = true }
        capture("owner-link-dark")
        item(R.string.owner_link_create_browser).performScrollTo().performClick()
        item(R.string.owner_link_private_network).performScrollTo().performClick()
        item(R.string.owner_link_create_private).performScrollTo().performClick()
        compose.runOnIdle { options.value = dashboard.copy(publicOrigin = null) }
        item(R.string.owner_link_browser).assertDoesNotExist()
        item(R.string.owner_link_browser_unavailable).assertExists()
        item(R.string.owner_link_create_private).performScrollTo().performClick()
        compose.runOnIdle { assertEquals(listOf(dashboard.publicOrigin, null, null), issued) }
    }

    @Test
    fun rendersDarkSignIn() {
        compose.setContent {
            MaterialTheme(colorScheme = darkPalette) {
                Surface(Modifier.fillMaxSize()) {
                    Column(Modifier.padding(16.dp)) { SignIn("https://10.0.2.2:8444", false) {} }
                }
            }
        }
        compose.onNodeWithTag("chromantis-mark").assertIsDisplayed()
        capture("sign-in-dark")
    }

    @Test
    fun signInBrowseCurateAndFindAnaInBothAppearances() {
        runWalkthrough()
    }

    private fun runWalkthrough() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val assets = instrumentation.context.assets
        assumeTrue(assets.list("")!!.contains("fixture.json"))
        val config = assets.open("fixture.json").bufferedReader().use { JSONObject(it.readText()) }
        val trust = KeyStore.getInstance(KeyStore.getDefaultType()).apply { load(null) }
        trust.setCertificateEntry(
            "fixture",
            CertificateFactory.getInstance("X.509")
                .generateCertificate(config.getString("certificate").byteInputStream()),
        )
        val managers =
            TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm()).apply {
                init(trust)
            }
        val tls = SSLContext.getInstance("TLS").apply { init(null, managers.trustManagers, null) }
        val previous = HttpsURLConnection.getDefaultSSLSocketFactory()
        val api = mutableStateOf<ChromantisApi?>(null)
        val appearance = mutableStateOf(Appearance.LIGHT)
        val bookmark = mutableStateOf(emptyList<PhotoSearchBookmark>())
        val resume = mutableStateOf<AlbumResume?>(null)
        val context = instrumentation.targetContext
        fun label(id: Int) = context.getString(id)
        fun await(text: String) {
            compose.waitUntil(15000) {
                compose.onAllNodesWithText(text).fetchSemanticsNodes().isNotEmpty()
            }
        }
        fun click(text: String) = compose.onNodeWithText(text).performClick()
        fun back() = compose.onNodeWithContentDescription(label(R.string.back)).performClick()
        fun openAlbumClassification() {
            click(label(R.string.settings))
            compose
                .onNode(hasText(label(R.string.quick_review_title)) and hasAnyAncestor(isDialog()))
                .performScrollTo()
                .performClick()
        }
        fun awaitImage(tag: String) {
            compose.waitUntil(15000) {
                compose
                    .onAllNodesWithTag(tag, useUnmergedTree = true)
                    .fetchSemanticsNodes()
                    .isNotEmpty()
            }
        }
        fun pinchAndPan(pager: String) {
            val surface = compose.onNodeWithTag(pager)
            surface.performTouchInput {
                val distance = width * .10f
                down(0, center - Offset(distance, 0f))
                down(1, center + Offset(distance, 0f))
                repeat(12) { step ->
                    val delta = Offset(distance * (1f + (step + 1) / 10f), 0f)
                    updatePointerTo(0, center - delta)
                    updatePointerTo(1, center + delta)
                    move()
                }
                up(0)
                up(1)
            }
            compose.onNodeWithContentDescription(label(R.string.gallery_fit)).assertIsDisplayed()
            surface.performTouchInput { swipeLeft() }
            compose.onNodeWithContentDescription(label(R.string.gallery_fit)).assertIsDisplayed()
            surface.performTouchInput { doubleClick() }
            compose.onNodeWithContentDescription(label(R.string.gallery_zoom)).assertIsDisplayed()
        }
        try {
            HttpsURLConnection.setDefaultSSLSocketFactory(tls.socketFactory)
            compose.setContent {
                MaterialTheme(
                    colorScheme =
                        if (appearance.value == Appearance.DARK) darkPalette else lightPalette
                ) {
                    Surface(Modifier.fillMaxSize()) {
                        Column(Modifier.padding(16.dp)) {
                            val client = api.value
                            if (client == null)
                                SignIn(config.getString("ui_origin"), false) { api.value = it }
                            else
                                Explorer(
                                    client,
                                    appearance.value,
                                    { appearance.value = it },
                                    resume.value,
                                    { resume.value = it },
                                    today = { java.time.LocalDate.of(2026, 10, 5) },
                                    photoSearchBookmarks = bookmark.value,
                                    onSavePhotoSearch = { saved, remove ->
                                        bookmark.value =
                                            decodePhotoSearchBookmarks(
                                                bookmark.value
                                                    .updatePhotoSearchBookmark(saved, remove)
                                                    .encodePhotoSearchBookmarks()
                                            )
                                    },
                                ) {
                                    api.value = null
                                }
                        }
                    }
                }
            }
            compose.onNodeWithTag("chromantis-mark").assertIsDisplayed()
            capture("sign-in-light")
            compose.onNodeWithText(label(R.string.paste_access)).assertIsDisplayed()
            compose.onNodeWithText(label(R.string.owner_panel)).assertDoesNotExist()
            compose.onNodeWithText(label(R.string.address_label)).assertDoesNotExist()
            compose.onNodeWithText(label(R.string.code_label)).assertDoesNotExist()
            fun paste(text: String) {
                compose.runOnIdle {
                    val clip = ClipData.newPlainText("Chromantis", text)
                    clip.description.extras =
                        PersistableBundle().apply {
                            putBoolean("android.content.extra.IS_SENSITIVE", true)
                        }
                    context.getSystemService(ClipboardManager::class.java)!!.setPrimaryClip(clip)
                }
                click(label(R.string.paste_access))
            }
            paste(
                JSONObject()
                    .put("version", 2)
                    .put("server", config.getString("ui_origin"))
                    .put("grant", "a".repeat(43))
                    .toString()
            )
            compose.onNodeWithText(label(R.string.registration_enter)).assertIsNotEnabled()
            compose.onNodeWithText(label(R.string.registration_device)).performTextInput("Móvil")
            compose
                .onNodeWithText(label(R.string.registration_enter))
                .performScrollTo()
                .assertIsEnabled()
            capture("registration-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("registration-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            click(label(R.string.registration_enter))
            await(label(R.string.registration_rejected))
            click(label(R.string.back))
            paste(config.getString("guest_link"))
            compose.onNodeWithText(label(R.string.guest_open)).assertIsDisplayed()
            compose.onNodeWithText(label(R.string.sign_in)).assertDoesNotExist()
            click(label(R.string.guest_open))
            await("59 fotos")
            compose.onNodeWithText(label(R.string.settings)).assertDoesNotExist()
            compose.onNodeWithText(label(R.string.quick_review_title)).assertDoesNotExist()
            compose.waitUntil(15000) {
                compose
                    .onAllNodesWithTag("guest-preview", useUnmergedTree = true)
                    .fetchSemanticsNodes()
                    .size >= 10
            }
            capture("guest-grid-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("guest-grid-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            val first = context.getString(R.string.guest_photo, 1)
            compose.onNodeWithContentDescription(first).performClick()
            await(label(R.string.guest_save))
            pinchAndPan("guest-pager")
            compose.onNodeWithTag("guest-pager").performTouchInput { swipeLeft() }
            await(context.getString(R.string.guest_position, 2, 59))
            compose.onNodeWithTag("guest-pager").performTouchInput { swipeRight() }
            await(context.getString(R.string.guest_position, 1, 59))
            await(label(R.string.guest_save))
            compose.onNodeWithContentDescription(label(R.string.gallery_zoom)).performClick()
            compose.onNodeWithContentDescription(label(R.string.gallery_fit)).performClick()
            click(label(R.string.guest_save))
            await(label(R.string.guest_saved))
            click(label(R.string.next))
            await(context.getString(R.string.guest_position, 2, 59))
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await("59 fotos")
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            compose.runOnIdle { assertEquals(null, api.value) }
            click(label(R.string.more_access))
            compose.onNodeWithText(label(R.string.owner_panel)).assertIsDisplayed()
            click(label(R.string.enter_access))
            compose
                .onNodeWithText(label(R.string.pairing_input))
                .performScrollTo()
                .performTextInput("invalid")
            compose.onNodeWithText(label(R.string.apply_pairing)).performClick()
            compose.onNodeWithText(label(R.string.invalid_pairing)).assertExists()
            val interruptedPairing =
                JSONObject()
                    .put("version", 1)
                    .put("server", config.getString("ui_origin"))
                    .put("invitation", config.getString("interrupted_code"))
                    .toString()
            compose
                .onNodeWithText(label(R.string.pairing_input))
                .performTextReplacement(interruptedPairing)
            compose.onNodeWithText(label(R.string.apply_pairing)).performClick()
            compose.onNodeWithText(label(R.string.sign_in)).performScrollTo().performClick()
            await(label(R.string.sign_in_connection_failed))
            compose.runOnIdle { assertEquals(null, api.value) }
            compose.onNodeWithText(label(R.string.sign_in_connection_failed)).performScrollTo()
            capture("signin-interrupted-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("signin-interrupted-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            compose.onNodeWithText(label(R.string.sign_in)).performScrollTo().performClick()
            await(label(R.string.invalid_code))
            compose.runOnIdle { assertEquals(null, api.value) }
            compose.onNodeWithText(config.getString("ui_origin")).assertIsDisplayed()
            click(label(R.string.back))
            click(label(R.string.more_access))
            click(label(R.string.manual_access))
            compose
                .onNodeWithText(label(R.string.address_label))
                .assertTextContains(config.getString("ui_origin"))
            compose
                .onNodeWithText(label(R.string.address_label))
                .performScrollTo()
                .performTextReplacement("https://10.0.2.2:1")
            compose.onNodeWithText(label(R.string.check_address)).performScrollTo().performClick()
            await(label(R.string.server_unreachable))
            compose.runOnIdle { assertEquals(null, api.value) }
            compose
                .onNodeWithText(label(R.string.address_label))
                .performScrollTo()
                .performTextReplacement(config.getString("ui_origin"))
            compose.onNodeWithText(label(R.string.server_unreachable)).assertDoesNotExist()
            compose.onNodeWithText(label(R.string.check_address)).performScrollTo().performClick()
            await(label(R.string.address_check_unexpected))
            compose.onNodeWithText(label(R.string.address_check_unexpected)).performScrollTo()
            capture("pairing-origin-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("pairing-origin-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            compose.runOnIdle { assertEquals(null, api.value) }
            compose.onNodeWithText(label(R.string.check_address)).performScrollTo().performClick()
            await(label(R.string.address_check_ready))
            compose.onNodeWithText(label(R.string.back)).performScrollTo().performClick()
            val pairing =
                JSONObject()
                    .put("version", 1)
                    .put("server", config.getString("ui_origin"))
                    .put("invitation", config.getString("ui_code"))
                    .toString()
            paste(pairing)
            compose.onNodeWithText(config.getString("ui_origin")).assertIsDisplayed()
            compose.onNodeWithText(label(R.string.code_label)).assertDoesNotExist()
            compose.onNodeWithText(config.getString("ui_code")).assertDoesNotExist()
            capture("pairing-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("pairing-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            compose.runOnIdle { assertEquals(null, api.value) }
            compose.onNodeWithText(label(R.string.sign_in)).performScrollTo().assertExists()
            compose.onNodeWithText(label(R.string.sign_in)).performScrollTo().performClick()
            await("2023")
            for (year in 2023..2025) awaitImage("year-cover:$year")
            capture("folders-light")
            click(label(R.string.album_anniversary))
            await("5 de octubre")
            awaitImage("cover:2023/2023-10-05_excursion")
            capture("anniversary-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("anniversary-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            click("Excursion")
            await("2023/2023-10-05_excursion")
            click(label(R.string.album_anniversary))
            await("5 de octubre")
            click(label(R.string.anniversary_change_date))
            compose.onNodeWithTag("anniversary-month-picker").performClick()
            click("febrero")
            compose.onNodeWithTag("anniversary-day-picker").performClick()
            compose.onNodeWithText("29").performScrollTo().performClick()
            click(label(R.string.anniversary_show_albums))
            await("29 de febrero")
            await(label(R.string.anniversary_empty))
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await("2023")
            val client = compose.runOnIdle { api.value!! }
            val pending = runBlocking { client.review(null, 0)!! }
            val tab = SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Tab)
            compose.onAllNodes(tab).assertCountEquals(2)
            compose.onNode(tab and hasText(label(R.string.folders))).assertIsSelected()
            compose.onNode(tab and hasText(label(R.string.search))).assertIsDisplayed()
            compose.onNodeWithContentDescription(label(R.string.search_hint)).performClick()
            compose.onNode(hasSetTextAction()).assertIsFocused()
            click(label(R.string.folders))
            await("2023")
            openAlbumClassification()
            await(albumDisplayTitle(pending.title))
            compose
                .onNodeWithText(label(R.string.leave_pending))
                .performScrollTo()
                .assertIsDisplayed()
            compose
                .onNodeWithText(label(R.string.edit_review_details))
                .performScrollTo()
                .assertIsDisplayed()
            capture("classify-light")
            back()
            await("2023")
            click("2023")
            val album = runBlocking { client.albums("2023", 0).entries.single() }
            await(albumDisplayTitle(album.title))
            compose.waitUntil(15000) {
                compose
                    .onAllNodesWithTag("cover:${album.path}", useUnmergedTree = true)
                    .fetchSemanticsNodes()
                    .isNotEmpty()
            }
            val folderName = label(R.string.folder_name_filter)
            compose.onNodeWithText(folderName).performTextInput("Sin coincidencias")
            click(label(R.string.apply_folder_name))
            await(label(R.string.no_results))
            compose.onNodeWithText(folderName).performTextReplacement("Excursión")
            click(label(R.string.apply_folder_name))
            await(albumDisplayTitle(album.title))
            click(label(R.string.folder_order_index))
            click(label(R.string.folder_order_name))
            await(albumDisplayTitle(album.title))
            compose.onNodeWithText(label(R.string.folder_order_name)).assertIsDisplayed()
            capture("folder-name-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("folder-name-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            click(albumDisplayTitle(album.title))
            await(album.path)
            click("2023")
            await(albumDisplayTitle(album.title))
            compose.onNodeWithText("Excursión").assertIsDisplayed()
            click(label(R.string.folder_order_name))
            click(label(R.string.folder_order_date))
            await("${readableDate("2023-10-05")} · ${label(R.string.album_date_folder)}")
            click(label(R.string.folder_order_date))
            click(label(R.string.folder_order_index))
            await(albumDisplayTitle(album.title))
            click(label(R.string.clear_folder_name))
            await(albumDisplayTitle(album.title))
            capture("albums-light")
            click(albumDisplayTitle(album.title))
            await(label(R.string.select_photos))
            val visiblePhotos = runBlocking { client.photos(album.path, 0).entries }
            val rotated = runBlocking { client.photo(visiblePhotos.last().path) }
            assertEquals(640, rotated.width)
            assertEquals(480, rotated.height)
            compose.waitUntil(15000) {
                visiblePhotos.all { photo ->
                    compose
                        .onAllNodesWithTag("thumbnail:${photo.path}", useUnmergedTree = true)
                        .fetchSemanticsNodes()
                        .isNotEmpty()
                }
            }
            capture("gallery-light")
            val tagShortcut = context.getString(R.string.search_album_by_tag, "excursion")
            compose.waitUntil(15000) {
                compose
                    .onAllNodesWithContentDescription(tagShortcut)
                    .fetchSemanticsNodes()
                    .isNotEmpty()
            }
            capture("album-shortcut-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("album-shortcut-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            compose.onNodeWithContentDescription(tagShortcut).performClick()
            await(context.getString(R.string.exact_tag_results, "excursion"))
            await(albumDisplayTitle(album.title))
            click(albumDisplayTitle(album.title))
            await(label(R.string.select_photos))
            compose.onNodeWithText(label(R.string.review_album)).assertDoesNotExist()
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await(context.getString(R.string.exact_tag_results, "excursion"))
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await(label(R.string.select_photos))
            compose
                .onNodeWithText(label(R.string.select_photos))
                .performSemanticsAction(SemanticsActions.OnClick)
            visiblePhotos.forEach { click(it.title) }
            compose.onNodeWithText(label(R.string.share_selection)).assertIsDisplayed()
            click(label(R.string.save_selection))
            await("2 originales guardados")
            compose.onNodeWithText(label(R.string.save_selection)).assertIsNotEnabled()
            click(label(R.string.make_collage))
            compose.waitUntil(15000) {
                compose
                    .onAllNodesWithContentDescription(label(R.string.collage_preview))
                    .fetchSemanticsNodes()
                    .isNotEmpty()
            }
            capture("collage-light", compose.onNode(isDialog()))
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("collage-dark", compose.onNode(isDialog()))
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            click(label(R.string.save_collage))
            await(label(R.string.collage_saved))
            click(label(R.string.close_collage))
            capture("share-selection-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("share-selection-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            click(label(R.string.cancel))
            click(visiblePhotos.first().title)
            await(label(R.string.save_original))
            compose.onNodeWithText(label(R.string.share_original)).assertIsDisplayed()
            compose.onNodeWithText(label(R.string.save_original)).assertIsDisplayed()
            capture("original-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("original-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            pinchAndPan("family-pager")
            compose.onNodeWithText(visiblePhotos.first().title).assertIsDisplayed()
            compose.onNodeWithTag("family-pager").performTouchInput { swipeLeft() }
            await(visiblePhotos.last().title)
            await(label(R.string.save_original))
            compose.onNodeWithContentDescription(label(R.string.gallery_zoom)).performClick()
            compose.onNodeWithContentDescription(label(R.string.gallery_fit)).performClick()
            compose.onNodeWithTag("family-pager").performTouchInput { swipeRight() }
            await(visiblePhotos.first().title)
            click(albumDisplayTitle(album.title))
            await(label(R.string.select_photos))
            click(label(R.string.folders))
            await("2023")
            openAlbumClassification()
            click(label(R.string.pick_album_for_review))
            compose.onNodeWithText(folderName).performTextInput("Excursión")
            click(label(R.string.apply_folder_name))
            await(album.path)
            capture("organize-picker-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("organize-picker-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            click(albumDisplayTitle(album.title))
            await(label(R.string.classify_album_photos))
            click(label(R.string.classify_album_photos))
            await(label(R.string.select_photos))
            capture("organize-photos-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("organize-photos-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }

            fun editSelectedPhotos(paths: List<Entry>, tag: String, remove: Boolean = false) {
                compose
                    .onNodeWithText(label(R.string.select_photos))
                    .performSemanticsAction(SemanticsActions.OnClick)
                paths.forEach { click(it.title) }
                click(label(R.string.tag_photos))
                await(label(R.string.manual_photo_tag))
                val edit = compose.onNodeWithText(label(R.string.manual_photo_tag))
                edit.performScrollTo().performTextInput(tag)
                val action =
                    label(if (remove) R.string.remove_photo_tag else R.string.add_photo_tag)
                if (remove) compose.onNodeWithText(action).performScrollTo().performClick()
                compose.onAllNodesWithText(action).onLast().performClick()
                await(label(R.string.photo_tags_saved))
                val tags = runBlocking { client.photoTags(paths.map { it.path }) }
                check(tags.all { (tag in it.tags) != remove })
            }

            editSelectedPhotos(visiblePhotos.take(1), "recuerdo")
            editSelectedPhotos(visiblePhotos, "seleccion")
            editSelectedPhotos(visiblePhotos, "seleccion", remove = true)
            check(
                runBlocking { client.photoTags(listOf(visiblePhotos.first().path)) }
                    .single()
                    .tags
                    .contains("recuerdo")
            )
            compose.onNodeWithContentDescription(label(R.string.gallery_more)).performClick()
            click(label(R.string.review_photos))
            await(label(R.string.people_filter))
            compose.onNodeWithText(label(R.string.people_filter)).performTextInput("Anita")
            await("Ana · Anita")
            compose.onNodeWithText("Ana · Anita").performScrollTo().performClick()
            await(label(R.string.swipe_photo_help))
            val firstPhoto = visiblePhotos.first()
            val photoProgress =
                context.getString(R.string.photo_review_progress, 1, visiblePhotos.size)
            val secondProgress =
                context.getString(R.string.photo_review_progress, 2, visiblePhotos.size)
            compose
                .onNode(
                    hasTestTag("thumbnail:${firstPhoto.path}") and hasAnyAncestor(isDialog()),
                    useUnmergedTree = true,
                )
                .performTouchInput {
                    down(center)
                    moveTo(center + Offset(width * 0.45f, 0f))
                    cancel()
                }
            compose.onNodeWithText(photoProgress).assertExists()
            compose.onNodeWithText(label(R.string.undo_photo_decision)).assertIsNotEnabled()
            compose.onNodeWithText(label(R.string.mark_photo)).performScrollTo().performClick()
            await(secondProgress)
            compose
                .onNodeWithText(label(R.string.undo_photo_decision))
                .performScrollTo()
                .performClick()
            await(photoProgress)
            await(label(R.string.swipe_photo_help))
            compose.onNodeWithText(label(R.string.mark_photo)).performScrollTo().performClick()
            await(secondProgress)
            val cancelReview = compose.onAllNodesWithText(label(R.string.cancel)).onLast()
            cancelReview.performScrollTo().performClick()
            await(label(R.string.discard_photo_review_title))
            capture("photo-review-discard-light", compose.onAllNodes(isDialog()).onLast())
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("photo-review-discard-dark", compose.onAllNodes(isDialog()).onLast())
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            click(label(R.string.continue_photo_review))
            await(secondProgress)
            cancelReview.performScrollTo().performClick()
            click(label(R.string.discard_photo_review))
            await(label(R.string.select_photos))
            check(
                runBlocking { client.photoTags(visiblePhotos.map { it.path }) }
                    .all { it.people.isEmpty() }
            )
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await("Ana")
            compose.onNodeWithText("Ana").performScrollTo().performClick()
            capture("review-light")
            compose.onNodeWithText(label(R.string.save_album)).assertIsDisplayed().performClick()
            await(album.path)
            compose.onNodeWithText("Excursión").assertIsDisplayed()
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await(label(R.string.leave_pending))
            // Return to folders, then use the real search form.
            back()
            await("2023")
            click(label(R.string.settings))
            click(label(R.string.theme_dark))
            click(label(R.string.done))
            for (year in 2023..2025) awaitImage("year-cover:$year")
            capture("folders-dark")
            click(label(R.string.search))
            compose.onNode(hasSetTextAction()).assertIsNotFocused()
            val beach = runBlocking { client.albums("", 0, tag = "playa") }.entries.single()
            val beachPhotos = runBlocking { client.photos(beach.path, 0).entries }
            awaitImage("place-cover:${beach.path}")
            awaitImage("place-cover:${album.path}")
            await(label(R.string.discover_visual_tags))
            capture("discover-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("discover-light")
            click("Barco")
            await(context.getString(R.string.visual_tag_results, "barco"))
            click(label(R.string.back))
            await("Barco · 2")
            compose.onNodeWithText(label(R.string.visual_tag_catalog)).assertIsSelected()
            click(label(R.string.back))
            click(label(R.string.place_map_view))
            await(label(R.string.place_map_empty))
            back()
            click(label(R.string.places))
            awaitImage("place-cover:${beach.path}")
            awaitImage("place-cover:${album.path}")
            capture("places-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("places-dark")
            click(label(R.string.place_map_view))
            await(label(R.string.place_map_empty))
            click(label(R.string.place_list_view))
            val mapOwner = runBlocking { client.ownerClient("synthetic-owner-only") }
            val originalPlace = runBlocking {
                val old = client.mapPlaces().single { it.name == "Lago de Sanabria" }
                mapOwner.createPlace(client, "Islote de prueba", PlacePin(10.0, -30.0))
                val id = client.mapPlaces().single { it.name == "Islote de prueba" }.id
                mapOwner.setAlbumPlace(client, album.path, id)
                old
            }
            click(label(R.string.place_map_view))
            await(label(R.string.place_choose_marker))
            capture("map-picker-dark")
            click(label(R.string.place_choose_marker))
            await("Islote de prueba")
            click("Islote de prueba")
            await(label(R.string.place_map_view_albums))
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            val viewAlbums = compose.onNodeWithText(label(R.string.place_map_view_albums))
            viewAlbums.performScrollTo()
            capture("map-picker-light")
            viewAlbums.performClick()
            await(albumDisplayTitle(album.title))
            runBlocking { mapOwner.setAlbumPlace(client, album.path, originalPlace.id) }
            back()
            await(label(R.string.place_list_view))
            click(label(R.string.place_list_view))
            compose.runOnIdle { appearance.value = Appearance.DARK }
            awaitImage("place-cover:${beach.path}")
            val filter = compose.onNodeWithText(label(R.string.place_filter_name))
            filter.performTextInput("MALA")
            filter.performImeAction()
            val malaga = hasText("Málaga") and hasClickAction()
            compose.waitUntil(15000) {
                compose.onAllNodes(malaga).fetchSemanticsNodes().size == 1 &&
                    compose.onAllNodesWithText("El Retiro").fetchSemanticsNodes().isEmpty()
            }
            compose.onNode(malaga).performClick()
            await(albumDisplayTitle(beach.title))
            click(albumDisplayTitle(beach.title))
            await(beach.path)
            back()
            await(albumDisplayTitle(beach.title))
            back()
            await("MALA")
            back()
            val searchField = compose.onNode(hasSetTextAction())
            searchField.performTextInput("barcos en malaga")
            searchField.performImeAction()
            awaitImage("thumbnail:${beachPhotos[0].path}")
            awaitImage("thumbnail:${beachPhotos[1].path}")
            compose.onNodeWithText(label(R.string.search_photos)).assertIsSelected()
            capture("words-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("words-light")
            compose
                .onNodeWithTag("thumbnail:${beachPhotos.first().path}", useUnmergedTree = true)
                .performTouchInput { click() }
            await(beachPhotos.first().title)
            await(label(R.string.save_original))
            compose
                .onNodeWithText(label(R.string.search_by_visual_tag), substring = true)
                .assertIsDisplayed()
            back()
            awaitImage("thumbnail:${beachPhotos.first().path}")
            openAlbumClassification()
            back()
            awaitImage("thumbnail:${beachPhotos.first().path}")
            searchField.assertTextContains("barcos en malaga")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            searchField.performTextReplacement("Anita")
            compose.onNodeWithContentDescription(label(R.string.search)).performClick()
            click(label(R.string.album_tag_catalog))
            await(albumDisplayTitle(album.title))
            compose.onNodeWithText(albumDisplayTitle(album.title)).assertIsDisplayed()
            capture("search-dark")
            click(albumDisplayTitle(album.title))
            await(label(R.string.select_photos))
            compose.onNodeWithText(label(R.string.review_album)).assertDoesNotExist()
            compose.onNodeWithText(label(R.string.review_photos)).assertDoesNotExist()
            click(label(R.string.select_photos))
            click(visiblePhotos.first().title)
            compose.onNodeWithText(label(R.string.tag_photos)).assertDoesNotExist()
            compose.onNodeWithText(label(R.string.share_selection)).assertIsDisplayed()
            click(label(R.string.cancel))
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await(albumDisplayTitle(album.title))
            val photo = visiblePhotos.first()
            val otherPhoto = beachPhotos[2]
            val extraPhoto = beachPhotos[3]
            val unavailablePhoto = beachPhotos[4]
            runBlocking {
                val ana = client.people().single { "Anita" in it.aliases }
                client.savePhotoTags(
                    client.photoTags(
                        listOf(photo.path, otherPhoto.path, extraPhoto.path, unavailablePhoto.path)
                    ),
                    null,
                    "Romería",
                    remove = false,
                )
                client.savePhotoTags(
                    client.photoTags(listOf(photo.path)),
                    ana.id,
                    "",
                    remove = false,
                )
            }
            Log.i("ChromantisFixture", "Open tag catalog")
            compose.onNodeWithContentDescription(label(R.string.new_search)).performClick()
            click(label(R.string.search_tags))
            await(label(R.string.tag_name_filter))
            await(label(R.string.visual_tag_catalog))
            click(label(R.string.visual_tag_catalog))
            await("Barco · 2")
            click("Barco · 2")
            await(context.getString(R.string.visual_tag_results, "barco"))
            await(beachPhotos.first().title)
            compose.onNodeWithText(label(R.string.people_filter)).assertDoesNotExist()
            compose.waitUntil(15000) {
                compose
                    .onAllNodesWithTag(
                        "thumbnail:${beachPhotos.first().path}",
                        useUnmergedTree = true,
                    )
                    .fetchSemanticsNodes()
                    .isNotEmpty()
            }
            capture("visual-tags-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("visual-tags-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            click(label(R.string.back))
            click(label(R.string.album_tag_catalog))
            compose.onNodeWithText(label(R.string.tag_name_filter)).performTextInput("PLÁ")
            Log.i("ChromantisFixture", "Apply album tag name filter")
            click(label(R.string.filter_tags))
            await("Playa · 1")
            capture("tags-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("tags-light")
            Log.i("ChromantisFixture", "Open exact album results")
            click("Playa · 1")
            await(context.getString(R.string.exact_tag_results, "playa"))
            await(albumDisplayTitle(beach.title))
            fun refineTags(text: String) {
                compose.onNodeWithText(label(R.string.refine_hint)).performTextInput(text)
                compose.onNodeWithContentDescription(label(R.string.refine)).performClick()
            }
            refineTags("solo 2024")
            await("Año: 2024")
            refineTags("con Anita")
            await("Persona: Ana")
            await(label(R.string.no_results))
            capture("tag-refinements-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("tag-refinements-dark")
            compose.onNodeWithContentDescription("Quitar filtro de Persona: Ana").performClick()
            await(albumDisplayTitle(beach.title))
            compose.onNodeWithText("Año: 2024").assertIsDisplayed()
            compose.onNodeWithContentDescription("Quitar filtro de Año: 2024").performClick()
            await(albumDisplayTitle(beach.title))
            click(label(R.string.back))
            Log.i("ChromantisFixture", "Switch to photo tags")
            click(label(R.string.photo_tag_catalog))
            compose.onNodeWithText(label(R.string.tag_name_filter)).performTextClearance()
            compose.onNodeWithText(label(R.string.tag_name_filter)).performTextInput("ROMÉ")
            click(label(R.string.filter_tags))
            await("Romeria · 4")
            Log.i("ChromantisFixture", "Open exact photo results")
            compose.onNodeWithText("Romeria · 4").performSemanticsAction(SemanticsActions.OnClick)
            await(label(R.string.select_photos))
            compose.onNode(hasScrollToIndexAction()).performScrollToNode(hasText(extraPhoto.title))
            click(extraPhoto.title)
            await(label(R.string.original_size_limit))
            compose.onNodeWithText(label(R.string.retry)).assertDoesNotExist()
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("original-limit-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("original-limit-dark")
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await(label(R.string.select_photos))
            compose
                .onNodeWithText(label(R.string.select_photos))
                .performSemanticsAction(SemanticsActions.OnClick)
            for (entry in listOf(otherPhoto, photo, extraPhoto, unavailablePhoto)) {
                compose.onNode(hasScrollToIndexAction()).performScrollToNode(hasText(entry.title))
                click(entry.title)
            }
            click(label(R.string.make_collage))
            await(label(R.string.content_unavailable))
            compose.onNodeWithText(label(R.string.save_collage)).assertDoesNotExist()
            compose.onNodeWithText(label(R.string.collage_thumbnail_failed)).assertExists()
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("collage-recovery-light", compose.onNode(isDialog()))
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("collage-recovery-dark", compose.onNode(isDialog()))
            click(label(R.string.close_collage))
            click(label(R.string.make_collage))
            await(label(R.string.content_unavailable))
            click(label(R.string.retry))
            await(label(R.string.content_unavailable))
            val removeUnavailable =
                context.getString(
                    R.string.collage_remove_photo,
                    unavailablePhoto.path.substringAfterLast('/'),
                    beach.path.substringAfterLast('/'),
                )
            compose
                .onNodeWithContentDescription(removeUnavailable)
                .performScrollTo()
                .performSemanticsAction(SemanticsActions.OnClick)
            compose.onNodeWithContentDescription(removeUnavailable).assertDoesNotExist()
            val removeExtra =
                context.getString(
                    R.string.collage_remove_photo,
                    extraPhoto.path.substringAfterLast('/'),
                    beach.path.substringAfterLast('/'),
                )
            compose
                .onNodeWithContentDescription(removeExtra)
                .performScrollTo()
                .performSemanticsAction(SemanticsActions.OnClick)
            val moveFirst =
                context.getString(
                    R.string.collage_move_photo,
                    photo.path.substringAfterLast('/'),
                    album.path.substringAfterLast('/'),
                )
            compose
                .onNodeWithContentDescription(moveFirst)
                .performScrollTo()
                .performSemanticsAction(SemanticsActions.OnClick)
            compose.onNodeWithContentDescription(removeExtra).assertDoesNotExist()
            compose.waitUntil(15000) {
                compose
                    .onAllNodesWithContentDescription(label(R.string.collage_preview))
                    .fetchSemanticsNodes()
                    .isNotEmpty()
            }
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            compose.onNodeWithContentDescription(label(R.string.collage_preview)).performScrollTo()
            capture("search-collage-light", compose.onNode(isDialog()))
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("search-collage-dark", compose.onNode(isDialog()))
            val automation = instrumentation.uiAutomation
            click(label(R.string.share_collage))
            // Advance Compose while the background JPEG export finishes and opens Android's
            // chooser.
            compose.waitUntil(15000) {
                automation.rootInActiveWindow?.packageName?.let { it != context.packageName } ==
                    true
            }
            val shared =
                File(context.cacheDir, "original-share").walkTopDown().single {
                    it.isFile && it.name.startsWith("Chromantis-collage-")
                }
            val jpeg = checkNotNull(BitmapFactory.decodeFile(shared.path))
            check(jpeg.width == 960 && jpeg.height == 480)
            // The revised preview puts the fixture's photo 01 before photo 03.
            check(android.graphics.Color.red(jpeg.getPixel(240, 240)) in 12..34)
            check(android.graphics.Color.red(jpeg.getPixel(720, 240)) in 57..81)
            jpeg.recycle()
            automation.executeShellCommand("input keyevent 4").use { descriptor ->
                android.os.ParcelFileDescriptor.AutoCloseInputStream(descriptor).readBytes()
            }
            await(label(R.string.save_collage))
            click(label(R.string.save_collage))
            await(label(R.string.collage_saved))
            click(label(R.string.close_collage))
            click(label(R.string.cancel))
            compose.onNodeWithText(label(R.string.people_filter)).performTextInput("Anita")
            compose.onNodeWithText(label(R.string.people_filter)).performImeAction()
            await("Persona: Anita")
            await(photo.title)
            compose.onNodeWithText(otherPhoto.title).assertDoesNotExist()
            capture("photo-tag-person-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("photo-tag-person-light")
            compose.onNodeWithText(label(R.string.photo_album_year)).performTextInput("2024")
            click(label(R.string.apply_photo_year))
            await("Año: 2024")
            await(label(R.string.no_results))
            capture("photo-tag-year-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("photo-tag-year-dark")
            compose.onNodeWithContentDescription("Quitar filtro de Año: 2024").performClick()
            await(photo.title)
            compose.onNodeWithText("Persona: Anita").assertIsDisplayed()
            compose.onNodeWithContentDescription("Quitar filtro de Persona: Anita").performClick()
            await(otherPhoto.title)
            compose.onNodeWithText(label(R.string.people_filter)).performTextInput("Anita")
            compose.onNodeWithText(label(R.string.people_filter)).performImeAction()
            await("Persona: Anita")
            await(photo.title)
            click(photo.title)
            val photoShortcut = context.getString(R.string.search_photo_by_tag, "romeria")
            compose.waitUntil(15000) {
                compose
                    .onAllNodesWithContentDescription(photoShortcut)
                    .fetchSemanticsNodes()
                    .isNotEmpty()
            }
            await(label(R.string.save_original))
            capture("photo-shortcut-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("photo-shortcut-light")
            compose.onNodeWithContentDescription(photoShortcut).performClick()
            await(context.getString(R.string.exact_tag_results, "romeria"))
            await(otherPhoto.title)
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await(label(R.string.save_original))
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await("Persona: Anita")
            await(photo.title)
            compose.onNodeWithText(otherPhoto.title).assertDoesNotExist()
            compose.onNodeWithText(label(R.string.photo_album_year)).performTextInput("2023")
            click(label(R.string.apply_photo_year))
            await("Año: 2023")
            click(label(R.string.save_photo_search))
            await(label(R.string.photo_search_saved))
            click(label(R.string.back))
            click(context.getString(R.string.reopen_photo_search, "romeria"))
            await("Persona: Anita")
            await("Año: 2023")
            await(photo.title)
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("saved-tag-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("saved-tag-dark")
            // Exercise a scrolled second page with a filter active.
            val lastBeachPhoto = runBlocking {
                val first = client.photos(beach.path, 0)
                val second = client.photos(beach.path, requireNotNull(first.nextOffset))
                for (page in listOf(first, second)) {
                    client.savePhotoTags(
                        client.photoTags(page.entries.map { it.path }),
                        null,
                        "Paseo",
                        remove = false,
                    )
                }
                second.entries.last()
            }
            click(label(R.string.back))
            compose.onNodeWithText(label(R.string.tag_name_filter)).performTextClearance()
            compose.onNodeWithText(label(R.string.tag_name_filter)).performTextInput("Paseo")
            click(label(R.string.filter_tags))
            await("Paseo · 59")
            click("Paseo · 59")
            await(label(R.string.next))
            compose.onNodeWithText(label(R.string.photo_album_year)).performTextInput("2024")
            click(label(R.string.apply_photo_year))
            await("Año: 2024")
            await(label(R.string.next))
            val edge = beachPhotos.last()
            compose.onNode(hasScrollToIndexAction()).performScrollToNode(hasText(edge.title))
            click(edge.title)
            await(label(R.string.save_original))
            compose.onNodeWithContentDescription(label(R.string.gallery_next)).performClick()
            await("Photo_31.jpg")
            back()
            await(label(R.string.previous))
            compose
                .onNode(hasScrollToIndexAction())
                .performScrollToNode(hasText(lastBeachPhoto.title))
            click(lastBeachPhoto.title)
            await(label(R.string.save_original))
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await(lastBeachPhoto.title)
            compose.onNodeWithText(lastBeachPhoto.title).assertIsDisplayed()
            compose.onNodeWithText("Año: 2024").assertIsDisplayed()
            compose.onNodeWithText(label(R.string.previous)).assertIsDisplayed()
            capture("search-return-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("search-return-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            click(label(R.string.save_photo_search))
            await(label(R.string.photo_search_saved))
            click(label(R.string.back))
            await(context.getString(R.string.reopen_photo_search, "paseo"))
            await(context.getString(R.string.reopen_photo_search, "romeria"))
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("bookmark-catalog-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("bookmark-catalog-dark")
            click(label(R.string.album_tag_catalog))
            compose.onNodeWithText(label(R.string.tag_name_filter)).performTextClearance()
            compose.onNodeWithText(label(R.string.tag_name_filter)).performTextInput("Merienda")
            click(label(R.string.filter_tags))
            await("Merienda · 40")
            compose.onNodeWithText("Merienda · 40").performSemanticsAction(SemanticsActions.OnClick)
            await(context.getString(R.string.exact_tag_results, "merienda"))
            refineTags("solo 2025")
            await("Año: 2025")
            await(label(R.string.next))
            click(label(R.string.next))
            await(label(R.string.previous))
            val lastSnackAlbum = runBlocking {
                client.albums("2025", ChromantisApi.pageSize, tag = "merienda").entries.last()
            }
            val lastSnackTitle = albumDisplayTitle(lastSnackAlbum.title)
            compose.onNode(hasScrollToIndexAction()).performScrollToNode(hasText(lastSnackTitle))
            click(lastSnackTitle)
            await(lastSnackAlbum.path)
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await(lastSnackTitle)
            compose.onNodeWithText(lastSnackTitle).assertIsDisplayed()
            compose.onNodeWithText("Año: 2025").assertIsDisplayed()
            compose.onNodeWithText(label(R.string.previous)).assertIsDisplayed()
            capture("album-search-return-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("album-search-return-dark")
            click(label(R.string.back))
            click(label(R.string.back))
            click(label(R.string.people_directory))
            click(label(R.string.confirmed_photo_search))
            click(label(R.string.choose_search_person))
            await("Ana · Anita")
            capture("confirmed-person-picker-dark", compose.onNode(isDialog()))
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("confirmed-person-picker-light", compose.onNode(isDialog()))
            compose.runOnIdle { appearance.value = Appearance.DARK }
            click("Ana · Anita")
            await(photo.title)
            compose.onNodeWithText(label(R.string.people_filter)).performTextClearance()
            compose.onNodeWithText(label(R.string.people_filter)).performTextInput("Anita")
            compose.onNodeWithText(label(R.string.confirmed_photo_tag)).performTextInput("Romería")
            compose.onNodeWithText(label(R.string.confirmed_photo_tag)).performImeAction()
            await(photo.title)
            compose.onNodeWithText(label(R.string.photo_album_year)).performTextInput("2024")
            click(label(R.string.apply_photo_year))
            await(label(R.string.no_results))
            compose.onNodeWithContentDescription("Quitar filtro de Año: 2024").performClick()
            await(photo.title)
            compose.onNodeWithText(label(R.string.photo_album_year)).performTextInput("2023")
            click(label(R.string.apply_photo_year))
            await("Año: 2023")
            await(photo.title)
            capture("confirmed-photo-year-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("confirmed-photo-year-light")
            click(label(R.string.save_photo_search))
            await(label(R.string.photo_search_saved))
            click(photo.title)
            await(label(R.string.save_original))
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await("Año: 2023")
            await(photo.title)
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await("Ana")
            back()
            click(label(R.string.search_tags))
            click("Reabrir búsqueda: Anita")
            await("Año: 2023")
            await(context.getString(R.string.confirmed_photo_tag_result, "Romería"))
            await(photo.title)
            click(label(R.string.back))
            click(label(R.string.back))
            click(label(R.string.people_directory))
            await("Ana")
            compose.onNodeWithText(label(R.string.people_filter)).performTextInput("ANÍTA")
            compose.onNodeWithText(label(R.string.people_filter)).performImeAction()
            await("Ana")
            capture("people-directory-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("people-directory-dark")
            click("Ana")
            await("Anita")
            capture("person-detail-dark")
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("person-detail-light")
            click(label(R.string.add_person_alias))
            compose
                .onNodeWithText(label(R.string.admin_token))
                .performTextInput("synthetic-admin-only")
            click(label(R.string.admin_connect))
            await(label(R.string.new_person_alias))
            compose.onNodeWithText(label(R.string.new_person_alias)).performTextInput("Ana prueba")
            capture("person-alias-admin-light", compose.onNode(isDialog()))
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("person-alias-admin-dark", compose.onNode(isDialog()))
            click(label(R.string.save_album))
            compose.waitUntil(15000) {
                compose.onAllNodes(isDialog()).fetchSemanticsNodes().isEmpty()
            }
            await("Ana prueba")
            click(context.getString(R.string.correct_alias_action, "Ana prueba"))
            compose
                .onNodeWithText(label(R.string.admin_token))
                .performTextInput("synthetic-admin-only")
            click(label(R.string.admin_connect))
            await(label(R.string.new_person_alias))
            compose.onNodeWithText(label(R.string.new_person_alias)).performTextClearance()
            compose.onNodeWithText(label(R.string.new_person_alias)).performTextInput("Ana ejemplo")
            click(label(R.string.save_album))
            await(label(R.string.confirm_alias_save))
            capture("person-alias-correction-dark", compose.onNode(isDialog()))
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("person-alias-correction-light", compose.onNode(isDialog()))
            click(label(R.string.confirm_alias_save))
            compose.waitUntil(15000) {
                compose.onAllNodes(isDialog()).fetchSemanticsNodes().isEmpty()
            }
            await("Ana ejemplo")
            compose.onNodeWithText("Ana prueba").assertDoesNotExist()
            val adminClient = runBlocking { client.administrativeClient("synthetic-admin-only") }
            val adminPersonId =
                runBlocking { client.people().single { it.name == "Ana" }.id }.toString()
            click(context.getString(R.string.correct_alias_action, "Ana ejemplo"))
            compose
                .onNodeWithText(label(R.string.admin_token))
                .performTextInput("synthetic-admin-only")
            click(label(R.string.admin_connect))
            await(label(R.string.new_person_alias))
            runBlocking { adminClient.correctAlias(adminPersonId, "Ana ejemplo", "Ana actual") }
            compose.onNodeWithText(label(R.string.new_person_alias)).performTextClearance()
            compose.onNodeWithText(label(R.string.new_person_alias)).performTextInput("Ana antigua")
            click(label(R.string.save_album))
            click(label(R.string.confirm_alias_save))
            await(label(R.string.person_alias_changed))
            capture("person-alias-stale-light", compose.onNode(isDialog()))
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("person-alias-stale-dark", compose.onNode(isDialog()))
            click(label(R.string.reload_person_aliases))
            compose.waitUntil(15000) {
                compose.onAllNodes(isDialog()).fetchSemanticsNodes().isEmpty()
            }
            await("Ana actual")
            compose.onNodeWithText("Ana antigua").assertDoesNotExist()
            val correction = context.getString(R.string.correct_alias_action, "Ana actual")
            click(correction)
            compose
                .onNodeWithText(label(R.string.admin_token))
                .performTextInput("synthetic-viewer-only")
            click(label(R.string.admin_connect))
            await(label(R.string.operation_forbidden))
            compose.onNodeWithText(label(R.string.admin_token)).performTextClearance()
            compose
                .onNodeWithText(label(R.string.admin_token))
                .performTextInput("synthetic-admin-only")
            click(label(R.string.admin_connect))
            await(label(R.string.new_person_alias))
            click(label(R.string.remove_person_alias))
            await(label(R.string.confirm_alias_remove_action))
            click(label(R.string.cancel))
            compose.waitUntil(15000) {
                compose.onAllNodes(isDialog()).fetchSemanticsNodes().isEmpty()
            }
            compose.onNodeWithText("Ana actual").assertExists()
            click(correction)
            compose
                .onNodeWithText(label(R.string.admin_token))
                .performTextInput("synthetic-admin-only")
            click(label(R.string.admin_connect))
            await(label(R.string.new_person_alias))
            click(label(R.string.remove_person_alias))
            await(label(R.string.confirm_alias_remove_action))
            capture("person-alias-remove-light", compose.onNode(isDialog()))
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("person-alias-remove-dark", compose.onNode(isDialog()))
            click(label(R.string.confirm_alias_remove_action))
            compose.waitUntil(15000) {
                compose.onAllNodes(isDialog()).fetchSemanticsNodes().isEmpty()
            }
            compose.waitUntil(15000) {
                compose.onAllNodesWithText("Ana actual").fetchSemanticsNodes().isEmpty()
            }
            await("Anita")
            click(label(R.string.add_person_alias))
            await(label(R.string.admin_token))
            click(label(R.string.cancel))
            val ana = runBlocking { client.people().single { it.name == "Ana" } }
            val linkedAlbum =
                runBlocking { client.albums("person:${ana.id}", 0).entries }
                    .single { it.path == album.path }
            val linkedTitle = albumDisplayTitle(linkedAlbum.title)
            click(label(R.string.person_albums))
            await(linkedTitle)
            click(linkedTitle)
            await(photo.title)
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await(linkedTitle)
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await("Anita")
            click(label(R.string.confirmed_photo_search))
            await(photo.title)
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await("Anita")
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            await("ANÍTA")
            click(label(R.string.clear_folder_name))
            await("Ana")
            compose
                .onNodeWithText(label(R.string.people_filter))
                .performTextInput("Persona de prueba")
            compose.onNodeWithText(label(R.string.people_filter)).performImeAction()
            await("Persona de prueba 01")
            click(label(R.string.next))
            await("Persona de prueba 31")
            click(label(R.string.previous))
            await("Persona de prueba 01")
            click(label(R.string.next))
            await("Persona de prueba 31")
            click(label(R.string.clear_folder_name))
            await("Ana")
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            click(label(R.string.settings))
            click(label(R.string.index_title))
            await(label(R.string.index_start))
            click(label(R.string.index_start))
            compose
                .onNodeWithText(label(R.string.admin_token))
                .performTextInput("synthetic-owner-only")
            click(label(R.string.admin_connect))
            await(label(R.string.index_confirm_start))
            val beforeCancel = runBlocking { client.indexStatus() }
            click(label(R.string.cancel))
            await(label(R.string.index_start))
            assertEquals(beforeCancel, runBlocking { client.indexStatus() })
            click(label(R.string.index_start))
            await(label(R.string.admin_token))
            compose
                .onNodeWithText(label(R.string.admin_token))
                .performTextInput("synthetic-owner-only")
            click(label(R.string.admin_connect))
            await(label(R.string.index_confirm_start))
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("index-owner-light", compose.onNode(isDialog()))
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("index-owner-dark", compose.onNode(isDialog()))
            click(label(R.string.index_confirm_action))
            await(label(R.string.index_already_running))
            capture("index-busy-dark", compose.onNode(isDialog()))
            compose.runOnIdle { appearance.value = Appearance.LIGHT }
            capture("index-busy-light", compose.onNode(isDialog()))
            click(label(R.string.index_view_status))
            await(label(R.string.index_start))
            click(label(R.string.index_start))
            await(label(R.string.admin_token))
            compose
                .onNodeWithText(label(R.string.admin_token))
                .performTextInput("synthetic-owner-only")
            click(label(R.string.admin_connect))
            await(label(R.string.index_confirm_start))
            click(label(R.string.index_confirm_action))
            await(label(R.string.index_scan_accepted))
            compose.waitUntil(15000) { runBlocking { client.indexStatus().emptyListing } }
            await(label(R.string.index_refresh))
            click(label(R.string.index_refresh))
            await(label(R.string.index_empty_archive))
            assertEquals(beforeCancel.indexedAt, runBlocking { client.indexStatus().indexedAt })
            capture("index-empty-light")
            compose.runOnIdle { appearance.value = Appearance.DARK }
            capture("index-empty-dark")

            click(label(R.string.index_start))
            await(label(R.string.admin_token))
            compose
                .onNodeWithText(label(R.string.admin_token))
                .performTextInput("synthetic-owner-only")
            click(label(R.string.admin_connect))
            await(label(R.string.index_confirm_start))
            click(label(R.string.index_confirm_action))
            await(label(R.string.index_scan_accepted))
            compose.waitUntil(15000) {
                runBlocking {
                    client.albums("2025", 0, name = "recuerdo").entries.any {
                        it.path == "2025/2025-01-02_recuerdo_nuevo"
                    }
                }
            }
            await(label(R.string.index_refresh))
            click(label(R.string.index_refresh))
            await(label(R.string.index_succeeded))
            compose.onNodeWithText(label(R.string.index_empty_archive)).assertDoesNotExist()
            compose.onNodeWithContentDescription(label(R.string.back)).performClick()
            click(label(R.string.settings))
            click(label(R.string.sign_out))
            await(label(R.string.connect_title))
        } finally {
            api.value?.let { runBlocking { it.signOut() } }
            HttpsURLConnection.setDefaultSSLSocketFactory(previous)
        }
    }
}
