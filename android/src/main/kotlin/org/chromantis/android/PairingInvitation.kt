package org.chromantis.android

import org.json.JSONObject

/** Ephemeral input only: never persist or log the invitation. */
internal class PairingInvitation(val server: String, val invitation: String) {
    override fun toString() = "PairingInvitation([redacted])"
}

internal fun parsePairingInvitation(raw: String): PairingInvitation {
    require(raw.length <= 4096)
    val json = JSONObject(raw)
    require(json.get("version") == 1)
    require(json.length() == 3)
    val server = json.get("server")
    val invitation = json.get("invitation")
    require(server is String && invitation is String)
    require(Regex("[A-Za-z0-9_-]{43}").matches(invitation))
    return PairingInvitation(ChromantisApi(server).origin, invitation)
}
