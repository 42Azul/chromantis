package org.chromantis.android

import android.content.Context
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import java.security.KeyStore
import java.security.cert.CertificateFactory
import java.util.UUID
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.TrustManagerFactory
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class FamilyClientIntegrationTest {
    @Test
    fun offlineAlbumCurationSurvivesSessionRestoreAndSignOutRevokesAccess() =
        withFixture { config, store ->
            val origin = config.getString("origin")
            val guest = ChromantisApi(origin)
            expectStatus(401) { guest.years() }
            val signedIn = guest.signIn(config.getString("code"))
            expectStatus(401) { guest.signIn(config.getString("code")) }
            assertTrue(store.save(origin, signedIn.secret!!))
            val client = ChromantisApi(origin, store.restore(origin))
            assertTrue(client.years().entries.any { it.title == "2024" })
            expectStatus(403) { client.ownerClient("synthetic-admin-only") }
            expectStatus(403) { client.ownerClient("synthetic-viewer-only") }
            expectStatus(403) { client.startIndexScan() }
            val owner = client.ownerClient("synthetic-owner-only")
            assertEquals(17L, owner.startIndexScan())
            val album = client.albums("2024", 0).entries.single()
            val first = client.photos(album.path, 0)
            assertEquals(30, first.entries.size)
            val second = client.photos(album.path, first.nextOffset!!)
            assertEquals(3, second.entries.size)
            assertEquals(null, second.nextOffset)
            val label = client.tagCatalog(TagSource.ALBUM, name = "PLÁ", offset = 0).items.single()
            assertEquals(CatalogTag("playa", 1), label)
            assertEquals(album.path, client.albums("", 0, tag = label.label).entries.single().path)
            val photoPath = second.entries.first().path
            client.savePhotoTags(
                client.photoTags(listOf(photoPath)),
                null,
                "Romería",
                remove = false,
            )
            val photoLabel =
                client.tagCatalog(TagSource.MANUAL, name = "ROMÉ", offset = 0).items.single()
            assertEquals(CatalogTag("romeria", 1), photoLabel)
            assertEquals(photoPath, client.taggedPhotos(photoLabel.label, 0).entries.single().path)
            // The archive is disconnected; indexed metadata still works.
            val unavailable = expectStatus(502) { client.photo(second.entries.first().path) }
            assertEquals(R.string.server_temporarily_unavailable, errorLabel(unavailable))
            val ana = client.people().single { "Anita" in it.aliases }
            val review = client.review(album.path, 0)!!
            client.saveReview(review, review.people + ana.id, "", emptyMap())
            assertTrue(ana.id in client.review(album.path, 0)!!.people)
            assertEquals(album.path, client.albums("Anita", 0).entries.single().path)
            client.signOut()
            expectStatus(401) { client.years() }
            store.clear()
            assertEquals(null, store.restore(origin))
        }

    @Test
    fun familyHttpsRelayRenewsAndResumesWithTheStoredSession() = withFixture { config, store ->
        val origin = config.getString("relay_origin")
        val guest = ChromantisApi(origin)
        assertEquals(FamilyAddressStatus.READY, guest.checkFamilyAddress())
        val code = config.getString("relay_code")
        val busy = expectStatus(503) { guest.signIn(code) }
        assertEquals(R.string.server_temporarily_unavailable, signInErrorLabel(busy))
        val signedIn = guest.signIn(code)
        expectStatus(401) { guest.signIn(code) }
        assertTrue(store.save(origin, signedIn.secret!!))
        val album = signedIn.albums("2024", 0).entries.single()
        val photo = signedIn.photos(album.path, 0).entries.single()
        expectStatus(401) { guest.photo(photo.path) }

        // The fixture checks the renewed expiry before delivering the first photo and pausing.
        assertEquals(640, signedIn.photo(photo.path).width)
        val pause = checkNotNull(attempt { signedIn.photo(photo.path) }.exceptionOrNull())
        assertTrue(pause is UnexpectedFamilyAuthorization)
        assertFalse(pause.hasStatus(401))
        assertEquals(R.string.server_temporarily_unavailable, errorLabel(pause))

        val restored = ChromantisApi(origin, store.restore(origin))
        val outage = expectStatus(502) { restored.photo(photo.path) }
        assertEquals(R.string.server_temporarily_unavailable, errorLabel(outage))
        assertEquals(640, restored.photo(photo.path).width)
        val otherDevice = guest.signIn(config.getString("other_relay_code"))
        val busySignOut = expectStatus(503) { restored.signOut() }
        assertEquals(R.string.server_temporarily_unavailable, errorLabel(busySignOut))
        val afterFailedSignOut = ChromantisApi(origin, store.restore(origin))
        assertEquals(640, afterFailedSignOut.photo(photo.path).width)
        afterFailedSignOut.signOut()
        expectStatus(401) { afterFailedSignOut.photo(photo.path) }
        assertEquals(640, otherDevice.photo(photo.path).width)
    }

    private fun withFixture(action: suspend (JSONObject, FamilySessionStore) -> Unit) =
        runBlocking {
            val instrumentation = InstrumentationRegistry.getInstrumentation()
            val assets = instrumentation.context.assets
            assumeTrue(
                "Start the synthetic HTTPS fixture first.",
                assets.list("")!!.contains("fixture.json"),
            )
            val config =
                assets.open("fixture.json").bufferedReader().use { JSONObject(it.readText()) }
            // Trust only the generated fixture certificate in this test process; keep hostname
            // checks.
            val trust = KeyStore.getInstance(KeyStore.getDefaultType()).apply { load(null) }
            val certificate =
                CertificateFactory.getInstance("X.509")
                    .generateCertificate(config.getString("certificate").byteInputStream())
            trust.setCertificateEntry("synthetic", certificate)
            val managers =
                TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm()).apply {
                    init(trust)
                }
            val tls =
                SSLContext.getInstance("TLS").apply { init(null, managers.trustManagers, null) }
            val previous = HttpsURLConnection.getDefaultSSLSocketFactory()
            val context = instrumentation.targetContext
            val name = "chromantis_client_test_${UUID.randomUUID()}"
            val settings = context.getSharedPreferences(name, Context.MODE_PRIVATE)
            val store = familySessionStore(settings, name)
            try {
                HttpsURLConnection.setDefaultSSLSocketFactory(tls.socketFactory)
                action(config, store)
            } finally {
                HttpsURLConnection.setDefaultSSLSocketFactory(previous)
                context.deleteSharedPreferences(name)
                KeyStore.getInstance("AndroidKeyStore").apply {
                    load(null)
                    deleteEntry(name)
                }
            }
        }

    private suspend fun expectStatus(
        status: Int,
        action: suspend () -> Unit,
    ): ChromantisApi.HttpFailure {
        val failure =
            try {
                action()
                null
            } catch (error: ChromantisApi.HttpFailure) {
                error
            }
        assertEquals(status, failure?.status)
        return checkNotNull(failure)
    }
}
