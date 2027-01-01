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
    fun namedAccessUsesSeparateSessionsAndChecksEachRevocation() = withFixture { config, store ->
        val origin = config.getString("origin")
        val owner = ChromantisApi.privateOwner(origin, "synthetic-owner-only")
        assertTrue(owner.ownerDashboard().privateEnrollment)
        val registration = parseFamilySetup(owner.createLibraryGrant("Familia de prueba", 3).text)
        assertTrue(registration is LibraryRegistration)
        assertEquals(origin, registration.server)
        val guest = ChromantisApi(registration.server)
        val phone = guest.signIn(registration.code, "Móvil")
        val tablet = guest.signIn(registration.code, "Tableta")
        assertTrue(store.save(origin, tablet.secret!!))
        assertTrue(phone.secret != tablet.secret)
        val dashboard = owner.ownerDashboard()
        val grant = dashboard.grants!!.single { it.label == "Familia de prueba" }
        assertEquals(2, grant.activeDevices)
        val device = dashboard.access.single { it.grantId == grant.id && it.label == "Móvil" }
        assertTrue(phone.years().entries.isNotEmpty())
        owner.revokeAccess(device)
        expectStatus(401) { phone.years() }
        expectStatus(401) { guest.signIn(registration.code, "Otro") }
        val restored = ChromantisApi(origin, store.restore(origin))
        val album = restored.albums("2024", 0).entries.single()
        owner.createPlace(restored, "Lugar de prueba", null)
        val place = owner.ownerPlaces(restored).single { it.name == "Lugar de prueba" }
        assertEquals(null, place.pin)
        val pin = PlacePin(-10.125, 3.25)
        owner.updatePlacePin(restored, place.id, pin)
        owner.setAlbumPlace(restored, album.path, place.id)
        assertEquals(pin, restored.mapPlaces().single { it.id == place.id }.pin)
        assertEquals(album.path, restored.albums("", 0, placeId = place.id).entries.single().path)
        owner.setAlbumPlace(restored, album.path, null)
        owner.updatePlacePin(restored, place.id, null)
        assertTrue(restored.albums("", 0, placeId = place.id).entries.isEmpty())
        owner.revokeLibraryGrant(grant.id)
        expectStatus(401) { restored.years() }
        val events = owner.ownerActivity().items.filter { it.grantId == grant.id }
        assertTrue(events.any { it.action == "device_revoke" && it.deviceId == device.id })
        assertTrue(events.any { it.action == "grant_revoke" })
        assertTrue(events.any { it.outcome == "denied" && it.deviceId == device.id })
    }

    @Test
    fun ownerDeliversOneAlbumToTwoGuestsAndRevokesTheSamePhoto() = withFixture { config, _ ->
        val origin = config.getString("ui_origin")
        val owner = ChromantisApi.privateOwner(origin, "synthetic-owner-only")
        val album = owner.ownerAlbums("playa", 0).entries.single()
        val publicOrigin = checkNotNull(owner.ownerDashboard().publicOrigin)
        val delivery = owner.shareAlbum(album, "Grupo de prueba", 1, publicOrigin)
        val link = GuestLink.parse(delivery.text)
        val photo = link.page(0).photos.first()
        assertEquals(640, link.photo(photo, false).width)
        assertEquals(photo, GuestLink.parse(delivery.text).page(0).photos.first())
        val active = owner.ownerDashboard().links.single { it.label == "Grupo de prueba" }
        assertTrue(active.public)
        owner.revokeAccess(active)
        expectStatus(404) { link.page(0) }
        expectStatus(404) { link.photo(photo, false) }
        val privateLink = owner.shareAlbum(album, "Visita privada", 1, null)
        assertTrue(privateLink.text.startsWith("$origin/share/private/#"))
        owner.revokeAccess(owner.ownerDashboard().links.single { it.label == "Visita privada" })
    }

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
