package org.chromantis.android

import org.json.JSONObject

/** Ephemeral input only: never persist or log either kind of access code. */
internal sealed interface FamilySetup {
    val server: String
    val code: String
}

internal class PairingInvitation(override val server: String, val invitation: String) :
    FamilySetup {
    override val code
        get() = invitation

    override fun toString() = "PairingInvitation([redacted])"
}

internal class LibraryRegistration(override val server: String, override val code: String) :
    FamilySetup {
    override fun toString() = "LibraryRegistration([redacted])"
}

internal val familySetupCode = Regex("[A-Za-z0-9_-]{43}")

internal fun parsePairingInvitation(raw: String): PairingInvitation {
    val setup = parseFamilySetup(raw)
    require(setup is PairingInvitation)
    return setup
}

internal fun parseFamilySetup(raw: String): FamilySetup {
    require(raw.length <= 4096)
    val json = JSONObject(raw)
    require(json.length() == 3)
    val server = json.get("server")
    require(server is String)
    val origin = ChromantisApi.parseOrigin(server)
    val version = json.get("version")
    val code = json.opt(if (version == 2) "grant" else "invitation")
    require(code is String && familySetupCode.matches(code))
    return when (version) {
        1 -> PairingInvitation(origin, code)
        2 -> LibraryRegistration(origin, code)
        else -> throw IllegalArgumentException("Invalid access version.")
    }
}

internal fun validAccessLabel(value: String): Boolean {
    val label = value.trim()
    if (label.codePointCount(0, label.length) !in 1..80) return false
    return value.codePoints().allMatch {
        it == ' '.code ||
            when (Character.getType(it)) {
                Character.CONTROL.toInt(),
                Character.FORMAT.toInt(),
                Character.SURROGATE.toInt(),
                Character.PRIVATE_USE.toInt(),
                Character.UNASSIGNED.toInt(),
                Character.LINE_SEPARATOR.toInt(),
                Character.PARAGRAPH_SEPARATOR.toInt(),
                Character.SPACE_SEPARATOR.toInt() -> false
                else -> true
            }
    }
}
