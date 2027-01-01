package org.chromantis.android

import android.content.Context
import android.content.Intent
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performImeAction
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performSemanticsAction
import androidx.compose.ui.test.performTextInput
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import java.security.KeyStore
import java.security.cert.CertificateFactory
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.TrustManagerFactory
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assume.assumeTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** Exercises the exported launcher activity and its production preferences. */
@RunWith(AndroidJUnit4::class)
class LauncherLifecycleTest {
    @get:Rule val compose = createEmptyComposeRule()

    @Test
    fun launcherRestoresEncryptedSessionAndAlbumAfterRecreationAndFreshLaunch() {
        withAndroidWindowRecomposer(::runWalkthrough)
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
        val context = instrumentation.targetContext
        val settings = context.getSharedPreferences("family_session", Context.MODE_PRIVATE)
        val keyAlias = "chromantis_family_session_v1"
        var scenario: ActivityScenario<ExplorerActivity>? = null
        fun label(id: Int) = context.getString(id)
        fun await(text: String) {
            compose.waitUntil(15000) {
                compose.onAllNodesWithText(text).fetchSemanticsNodes().isNotEmpty()
            }
        }
        fun click(text: String) =
            compose.onNodeWithText(text).performSemanticsAction(SemanticsActions.OnClick)
        fun clearLocalSession() {
            settings.edit().clear().commit()
            KeyStore.getInstance("AndroidKeyStore").apply {
                load(null)
                deleteEntry(keyAlias)
            }
        }
        try {
            clearLocalSession()
            settings.edit().putString("origin", config.getString("ui_origin")).commit()
            HttpsURLConnection.setDefaultSSLSocketFactory(tls.socketFactory)
            scenario = ActivityScenario.launch(Intent(context, ExplorerActivity::class.java))
            click(label(R.string.more_access))
            click(label(R.string.manual_access))
            val codeField = compose.onNodeWithText(label(R.string.code_label))
            codeField.performScrollTo()
            codeField.performTextInput(config.getString("launcher_code"))
            codeField.performImeAction()
            await("2023")
            compose.waitUntil(15000) { settings.contains("session_encrypted") }
            assertFalse(settings.contains("session"))

            click(label(R.string.search))
            click(label(R.string.people_directory))
            await("Ana")
            click("Ana")
            await(label(R.string.add_person_alias))
            click(label(R.string.add_person_alias))
            compose
                .onNodeWithText(label(R.string.admin_token))
                .performTextInput("synthetic-admin-only")
            click(label(R.string.admin_connect))
            await(label(R.string.new_person_alias))
            requireNotNull(scenario).recreate()
            await(label(R.string.add_person_alias))
            click(label(R.string.add_person_alias))
            compose
                .onNodeWithText(label(R.string.admin_token))
                .assertTextEquals(label(R.string.admin_token), "")
            click(label(R.string.cancel))
            repeat(2) {
                compose
                    .onNodeWithContentDescription(label(R.string.back))
                    .performSemanticsAction(SemanticsActions.OnClick)
            }
            click(label(R.string.folders))
            await("2023")

            click("2023")
            await("Excursion")
            click("Excursion")
            await(label(R.string.select_photos))
            compose.waitUntil(15000) { settings.getString("resume_album", null) != null }

            requireNotNull(scenario).recreate()
            await(label(R.string.select_photos))
            compose
                .onNodeWithText(label(R.string.select_photos))
                .performScrollTo()
                .assertIsDisplayed()

            val origin = config.getString("ui_origin")
            val client =
                ChromantisApi(origin, checkNotNull(familySessionStore(settings).restore(origin)))
            click("Photo_02.jpg")
            await(label(R.string.save_original))
            requireNotNull(scenario).recreate()
            await(label(R.string.save_original))
            compose.onNodeWithText("Photo_02.jpg").assertIsDisplayed()
            compose
                .onNodeWithContentDescription(label(R.string.back))
                .performSemanticsAction(SemanticsActions.OnClick)
            await(label(R.string.select_photos))
            val title = runBlocking {
                val photo = client.photos("2023/2023-10-05_excursion", 0).entries.first()
                val ana = client.people().single { it.name == "Ana" }
                client.savePhotoTags(
                    client.photoTags(listOf(photo.path)),
                    ana.id,
                    "paseofamiliar",
                    remove = false,
                )
                photo.title
            }
            click(label(R.string.folders))
            await("2023")
            await(label(R.string.search))
            click(label(R.string.search))
            click(label(R.string.search_tags))
            click(label(R.string.photo_tag_catalog))
            await("Paseofamiliar · 1")
            click("Paseofamiliar · 1")
            compose.onNodeWithText(label(R.string.people_filter)).performTextInput("Anita")
            compose.onNodeWithText(label(R.string.people_filter)).performImeAction()
            compose.onNodeWithText(label(R.string.photo_album_year)).performTextInput("2023")
            click(label(R.string.apply_photo_year))
            await("Año: 2023")
            click(label(R.string.save_photo_search))
            await(label(R.string.photo_search_saved))
            // Simulate an update from the single-bookmark format before the fresh launch.
            val saved =
                decodePhotoSearchBookmarks(settings.getString("photo_search_bookmark", null))
                    .single()
            settings.edit().putString("photo_search_bookmark", saved.encode()).commit()

            requireNotNull(scenario).close()
            scenario = null
            scenario = ActivityScenario.launch(Intent(context, ExplorerActivity::class.java))
            val resume = context.getString(R.string.resume_album, "Excursion")
            await(resume)
            click(resume)
            await(label(R.string.select_photos))
            compose
                .onNodeWithText(label(R.string.select_photos))
                .performScrollTo()
                .assertIsDisplayed()

            click(label(R.string.folders))
            await("2023")
            await(label(R.string.search))
            click(label(R.string.search))
            click(label(R.string.search_tags))
            val reopen = context.getString(R.string.reopen_photo_search, "paseofamiliar")
            await(reopen)
            click(reopen)
            await("Persona: Anita")
            await("Año: 2023")
            await(title)
            click(label(R.string.back))
            click(label(R.string.forget_photo_search))
            compose.onNodeWithText(reopen).assertDoesNotExist()
            assertFalse(settings.contains("photo_search_bookmark"))
            click(label(R.string.back))
            click(label(R.string.people_directory))
            click(label(R.string.confirmed_photo_search))
            compose.onNodeWithText(label(R.string.people_filter)).performTextInput("Anita")
            compose
                .onNodeWithText(label(R.string.confirmed_photo_tag))
                .performTextInput("paseofamiliar")
            compose.onNodeWithText(label(R.string.confirmed_photo_tag)).performImeAction()
            await(title)
            compose.onNodeWithText(label(R.string.photo_album_year)).performTextInput("2023")
            click(label(R.string.apply_photo_year))
            await("Año: 2023")
            click(label(R.string.save_photo_search))
            await(label(R.string.photo_search_saved))

            requireNotNull(scenario).close()
            scenario = null
            scenario = ActivityScenario.launch(Intent(context, ExplorerActivity::class.java))
            await(label(R.string.search))
            click(label(R.string.search))
            click(label(R.string.search_tags))
            val reopenPerson = context.getString(R.string.reopen_photo_search, "Anita")
            await(reopenPerson)
            click(reopenPerson)
            await(context.getString(R.string.confirmed_photo_results, "Anita"))
            await(context.getString(R.string.confirmed_photo_tag_result, "paseofamiliar"))
            await("Año: 2023")
            await(title)
            click(label(R.string.back))
            click(label(R.string.settings))
            click(label(R.string.sign_out))
            await(label(R.string.connect_title))
            assertFalse(settings.contains("photo_search_bookmark"))
            assertFalse(settings.contains("session_encrypted"))
            assertFalse(settings.contains("session"))
            assertNotNull(settings.getString("origin", null))
        } finally {
            scenario?.close()
            HttpsURLConnection.setDefaultSSLSocketFactory(previous)
            clearLocalSession()
        }
    }
}
