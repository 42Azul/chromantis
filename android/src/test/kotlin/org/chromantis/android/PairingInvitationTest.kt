package org.chromantis.android

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class PairingInvitationTest {
    @Test
    fun importsOwnerPayloadWithoutDisclosingCode() {
        val code = "a".repeat(43)
        val parsed =
            parsePairingInvitation(
                """{"version":1,"server":"https://photos.example/","invitation":"$code"}"""
            )
        assertEquals("https://photos.example", parsed.server)
        assertEquals(code, parsed.invitation)
        assertFalse(parsed.toString().contains(code))
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsInsecureServer() {
        parsePairingInvitation(
            """{"version":1,"server":"http://photos.example","invitation":"${"a".repeat(43)}"}"""
        )
    }
}
