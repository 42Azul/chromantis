package org.chromantis.android

import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLHandshakeException
import org.junit.Assert.assertEquals
import org.junit.Test

class ConnectionErrorTest {
    @Test
    fun temporaryConnectivityDoesNotMasqueradeAsExpiredAccessOrTlsFailure() {
        listOf(ConnectException(), SocketTimeoutException(), UnknownHostException()).forEach {
            assertEquals(R.string.server_unreachable, errorLabel(it))
            assertEquals(R.string.sign_in_connection_failed, signInErrorLabel(it))
        }
        assertEquals(R.string.invalid_code, signInErrorLabel(ChromantisApi.HttpFailure(401)))
        assertEquals(
            R.string.untrusted_certificate,
            signInErrorLabel(SSLHandshakeException("fixture")),
        )
        assertEquals(R.string.untrusted_certificate, errorLabel(SSLHandshakeException("fixture")))
        assertEquals(R.string.operation_forbidden, errorLabel(ChromantisApi.HttpFailure(403)))
    }
}
