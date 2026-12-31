package org.chromantis.android

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class GuestLinkTest {
    private val secret = "a".repeat(43)
    private val origin = "https://album.example.org"

    @Test
    fun acceptsOnlyCompleteHttpsGuestLinksAndRedactsTheKey() {
        val link = GuestLink.parse("  $origin/share/#$secret\n")
        assertEquals(origin, link.origin)
        assertFalse(link.toString().contains(secret))
        for (invalid in
            listOf(
                "http://album.example.org/share/#$secret",
                "https://private.example.org@album.example.org/share/#$secret",
                "$origin/share/$secret",
                "$origin/share/?redirect=x#$secret",
                "$origin/share/#${secret}x",
                "$origin/share/#",
            )) {
            assertThrows(IllegalArgumentException::class.java) { GuestLink.parse(invalid) }
        }
    }

    @Test
    fun rejectsUnexpectedPhotoIdentifiersAndPagination() {
        val page =
            JSONObject()
                .put("title", "Excursión")
                .put("count", 25)
                .put("photos", JSONArray().put("a".repeat(32)))
                .put("next", JSONObject.NULL)
        assertEquals(1, GuestLink.decodePage(page, 24).photos.size)
        assertThrows(IllegalArgumentException::class.java) { GuestLink.decodePage(page, 0) }
        page.put("photos", JSONArray().put("../otro"))
        assertThrows(IllegalArgumentException::class.java) { GuestLink.decodePage(page, 24) }
    }
}
