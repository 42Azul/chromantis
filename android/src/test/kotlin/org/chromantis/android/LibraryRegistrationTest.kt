package org.chromantis.android

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class LibraryRegistrationTest {
    private val code = "Ab_-".repeat(10) + "xyz"
    private val expires = "2027-01-08T15:00:00Z"

    @Test
    fun deliversASeparateVersionTwoPayloadWithoutLoggingTheCode() {
        val item = JSONObject().put("code", code).put("expires_at", expires).put("label", "Ana")
        val delivery = libraryDelivery("https://Fotos.example:443/", item)
        val setup = parseFamilySetup(delivery.text) as LibraryRegistration
        assertEquals("https://fotos.example", setup.server)
        assertEquals(code, setup.code)
        assertEquals("Ana", delivery.label)
        assertEquals(expires, delivery.expiresAt)
        assertFalse(delivery.toString().contains(code))
        assertFalse(setup.toString().contains(code))
        assertThrows(IllegalArgumentException::class.java) { parsePairingInvitation(delivery.text) }
        assertThrows(IllegalArgumentException::class.java) {
            parseFamilySetup(delivery.text.replace("\"grant\"", "\"invitation\""))
        }
        assertThrows(IllegalArgumentException::class.java) {
            parseFamilySetup(delivery.text.replace("https:", "http:"))
        }
    }

    @Test
    fun deviceLabelsUsePrintableUnicodeAndCountCharacters() {
        assertTrue(validAccessLabel(" Móvil de Ana "))
        assertTrue(validAccessLabel("📷".repeat(80)))
        assertFalse(validAccessLabel("📷".repeat(81)))
        assertFalse(validAccessLabel("   "))
        assertFalse(validAccessLabel("Móvil\nnuevo"))
        assertFalse(validAccessLabel("Móvil\u202Enuevo"))
    }

    @Test
    fun dashboardDecodesIndependentDeviceAndPersonLabels() {
        val item =
            JSONObject(
                """{
                    "health": "ok", "album_count": 1, "photo_count": 10, "thumbnails": true,
                    "access": [{"id": 8, "kind": "session", "label": "Tableta",
                                "expires_at": "$expires", "grant_id": 3, "grant_label": "Ana"}],
                    "shares": [],
                    "grants": [{"id": 3, "label": "Ana", "expires_at": "$expires",
                                "max_devices": 3, "issued_devices": 2, "active_devices": 1,
                                "enrollment_open": false}]
                }"""
            )
        val dashboard = decodeDashboard(item)
        assertEquals(
            OwnerLibraryGrant(3, "Ana", expires, 3, 2, 1, false),
            dashboard.grants?.single(),
        )
        val device = dashboard.access.single()
        assertEquals("Tableta", device.label)
        assertEquals(3L, device.grantId)
        assertEquals("Ana", device.grantLabel)
        item.remove("grants")
        assertNull(decodeDashboard(item).grants)
    }

    @Test
    fun activitySupportsNullMetadataAndLongCursors() {
        val page =
            decodeOwnerActivity(
                JSONObject(
                    """{"items": [{"id": 3000000001, "created_at": "$expires",
                                   "action": "device_revoke", "outcome": "ok", "actor": "owner",
                                   "grant_id": 3, "device_id": 8, "share_id": null,
                                   "label": null, "resource": null}], "next_before": 3000000001}"""
                )
            )
        assertEquals(3000000001L, page.nextBefore)
        assertEquals("device_revoke", page.items.single().action)
        assertNull(page.items.single().shareId)
        assertNull(page.items.single().resource)
        assertNull(
            decodeOwnerActivity(JSONObject("""{"items": [], "next_before": null}""")).nextBefore
        )
    }
}
