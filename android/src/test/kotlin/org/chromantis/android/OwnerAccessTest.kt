package org.chromantis.android

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class OwnerAccessTest {
    private val secret = "a".repeat(43)
    private val origin = "https://private.example.org"
    private val guest = "https://guest.example.org:8443"
    private val until = "2027-01-08T15:00:00Z"

    @Test
    fun oneTimePairingIsImportableAndDoesNotAppearInLogs() {
        val item = JSONObject().put("code", secret).put("expires_at", until)
        val delivery = pairingDelivery(origin, item)
        assertFalse(delivery.toString().contains(secret))
        val parsed = parsePairingInvitation(delivery.text)
        assertEquals(origin, parsed.server)
        assertEquals(secret, parsed.invitation)
    }

    @Test
    fun checksDestinationAndNeverFallsBackToPrivateWhenSharingPublicly() {
        val item =
            JSONObject()
                .put("recipient", "Bea")
                .put("public", false)
                .put("url", "/share/$secret")
                .put("expires_at", until)
        assertThrows(IllegalArgumentException::class.java) { albumDelivery(origin, null, item) }
        item.put("url", "/share/private/#$secret")
        assertEquals("$origin/share/private/#$secret", albumDelivery(origin, null, item).text)
        item.put("public", true)
        assertThrows(IllegalArgumentException::class.java) { albumDelivery(origin, guest, item) }
        item.put("url", "/share/#$secret")
        item.put("public_url", "$origin/share/#$secret")
        assertThrows(IllegalArgumentException::class.java) { albumDelivery(origin, origin, item) }
        item.put("public_url", "https://other.example/share/#$secret")
        assertThrows(IllegalArgumentException::class.java) { albumDelivery(origin, guest, item) }
        item.put("public_url", "$guest/share/#$secret")
        assertThrows(IllegalArgumentException::class.java) { albumDelivery(origin, null, item) }
        val link = albumDelivery(origin, guest, item)
        assertEquals("$guest/share/#$secret", link.text)
        assertFalse(link.toString().contains(secret))
    }
}
