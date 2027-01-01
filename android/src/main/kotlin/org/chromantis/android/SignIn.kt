package org.chromantis.android

import android.content.ClipboardManager
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

private sealed interface AccessStep {
    data object Welcome : AccessStep

    data object Options : AccessStep

    class Paste(val warning: Int? = null) : AccessStep

    class Family(val setup: FamilySetup? = null) : AccessStep

    class ConfirmAlbum(val link: GuestLink) : AccessStep

    class Album(val link: GuestLink) : AccessStep
}

@Composable
internal fun SignIn(address: String, expired: Boolean, onConnected: (ChromantisApi) -> Unit) {
    // Neither clipboard contents nor parsed credentials belong in saved instance state.
    var step by remember { mutableStateOf<AccessStep>(AccessStep.Welcome) }
    val context = LocalContext.current
    val focus = LocalFocusManager.current
    fun review(raw: CharSequence?) {
        focus.clearFocus()
        val text = raw?.takeIf { it.length <= 4096 }?.toString()?.trim().orEmpty()
        step =
            try {
                when {
                    text.startsWith("{") -> AccessStep.Family(parseFamilySetup(text))
                    text.isBlank() -> AccessStep.Paste(R.string.empty_clipboard)
                    else -> AccessStep.ConfirmAlbum(GuestLink.parse(text))
                }
            } catch (_: Exception) {
                AccessStep.Paste(R.string.invalid_pairing)
            }
    }

    val current = step
    val home = {
        focus.clearFocus()
        step = AccessStep.Welcome
    }
    if (current is AccessStep.Album) {
        GuestAlbum(current.link, onClose = home)
        return
    }
    BackHandler(enabled = current != AccessStep.Welcome, onBack = home)
    key(current) {
        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            Column(
                Modifier.widthIn(max = 440.dp)
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 12.dp, vertical = 24.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                val welcome = current == AccessStep.Welcome
                ChromantisMark(
                    size = if (welcome) 84.dp else 48.dp,
                    modifier = Modifier.testTag("chromantis-mark"),
                )
                Text(
                    stringResource(R.string.app_name),
                    color = MaterialTheme.colorScheme.primary,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                )
                when (current) {
                    AccessStep.Welcome -> {
                        AccessTitle(R.string.connect_title)
                        AccessHint(R.string.connect_intro)
                        if (expired) AccessNotice(R.string.expired_session)
                        Spacer(Modifier.size(4.dp))
                        AccessAction(R.string.paste_access) {
                            // Only read plain text after an explicit tap. Never resolve a clipboard
                            // URI.
                            val text =
                                runCatching {
                                        context
                                            .getSystemService(ClipboardManager::class.java)
                                            ?.primaryClip
                                            ?.takeIf { it.itemCount == 1 }
                                            ?.getItemAt(0)
                                            ?.text
                                    }
                                    .getOrNull()
                            review(text)
                        }
                        TextButton(onClick = { step = AccessStep.Options }) {
                            Text(stringResource(R.string.more_access))
                        }
                    }
                    AccessStep.Options -> {
                        AccessTitle(R.string.more_access)
                        OutlinedButton(
                            onClick = { step = AccessStep.Paste() },
                            modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
                        ) {
                            Text(stringResource(R.string.enter_access))
                        }
                        OutlinedButton(
                            onClick = { step = AccessStep.Family() },
                            modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
                        ) {
                            Text(stringResource(R.string.manual_access))
                        }
                        OwnerButton()
                    }
                    is AccessStep.Paste -> {
                        AccessTitle(R.string.enter_access)
                        var input by remember { mutableStateOf("") }
                        if (input.isEmpty()) current.warning?.let { AccessNotice(it) }
                        OutlinedTextField(
                            value = input,
                            onValueChange = { if (it.length <= 4096) input = it },
                            label = { Text(stringResource(R.string.pairing_input)) },
                            modifier = Modifier.fillMaxWidth(),
                            maxLines = 3,
                            visualTransformation = PasswordVisualTransformation(),
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                        )
                        AccessAction(R.string.apply_pairing, input.isNotBlank()) { review(input) }
                    }
                    is AccessStep.Family -> FamilyAccess(address, current.setup, onConnected, home)
                    is AccessStep.ConfirmAlbum -> {
                        AccessTitle(R.string.guest_title)
                        AccessHint(R.string.guest_confirm)
                        AccessOrigin(current.link.origin)
                        AccessAction(R.string.guest_open) { step = AccessStep.Album(current.link) }
                    }
                    is AccessStep.Album -> Unit
                }
                if (!welcome && current !is AccessStep.Family) {
                    TextButton(onClick = home) { Text(stringResource(R.string.back)) }
                }
            }
        }
    }
}

@Composable
private fun FamilyAccess(
    address: String,
    setup: FamilySetup?,
    onConnected: (ChromantisApi) -> Unit,
    onBack: () -> Unit,
) {
    val registration = setup is LibraryRegistration
    var origin by remember { mutableStateOf(setup?.server ?: address) }
    var code by remember { mutableStateOf(setup?.code.orEmpty()) }
    var deviceLabel by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var checking by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf<Int?>(null) }
    val focus = LocalFocusManager.current
    val scope = rememberCoroutineScope()
    val canEnter =
        !busy &&
            !checking &&
            origin.isNotBlank() &&
            code.isNotBlank() &&
            (!registration || validAccessLabel(deviceLabel))
    BackHandler(enabled = busy) {}

    fun submit(checkOnly: Boolean) {
        if (busy || checking || (!checkOnly && !canEnter)) return
        focus.clearFocus()
        val api =
            try {
                ChromantisApi(origin)
            } catch (_: IllegalArgumentException) {
                message = R.string.invalid_address
                return
            }
        message = null
        if (checkOnly) {
            checking = true
            scope.launch {
                message =
                    attempt { api.checkFamilyAddress() }
                        .fold(
                            onSuccess = {
                                when (it) {
                                    FamilyAddressStatus.READY -> R.string.address_check_ready
                                    FamilyAddressStatus.UNPROTECTED ->
                                        R.string.address_check_unprotected
                                    FamilyAddressStatus.UNEXPECTED ->
                                        R.string.address_check_unexpected
                                }
                            },
                            onFailure = ::addressCheckErrorLabel,
                        )
                checking = false
            }
        } else {
            busy = true
            scope.launch {
                attempt { api.signIn(code.trim(), deviceLabel.takeIf { registration }) }
                    .fold(
                        onSuccess = onConnected,
                        onFailure = {
                            message =
                                when {
                                    registration && (it.hasStatus(401) || it.hasStatus(409)) ->
                                        R.string.registration_rejected
                                    registration && it.hasStatus(403) ->
                                        R.string.registration_private_required
                                    registration &&
                                        signInErrorLabel(it) ==
                                            R.string.sign_in_connection_failed ->
                                        R.string.registration_connection_failed
                                    else -> signInErrorLabel(it)
                                }
                            busy = false
                        },
                    )
            }
        }
    }

    AccessTitle(if (registration) R.string.owner_library else R.string.family_invitation)
    if (setup != null) {
        AccessHint(if (registration) R.string.registration_confirm else R.string.family_confirm)
        AccessOrigin(setup.server)
        if (registration) {
            OutlinedTextField(
                value = deviceLabel,
                onValueChange = {
                    if (it.codePointCount(0, it.length) <= 80) {
                        deviceLabel = it
                        message = null
                    }
                },
                label = { Text(stringResource(R.string.registration_device)) },
                supportingText = { Text(stringResource(R.string.registration_device_help)) },
                isError = deviceLabel.isNotEmpty() && !validAccessLabel(deviceLabel),
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { submit(false) }),
                singleLine = true,
                enabled = !busy && !checking,
                modifier = Modifier.fillMaxWidth(),
            )
        }
    } else {
        AccessHint(R.string.code_help)
        OutlinedTextField(
            value = origin,
            onValueChange = {
                if (it.length <= 512) {
                    if (origin != it) code = ""
                    origin = it
                    message = null
                }
            },
            label = { Text(stringResource(R.string.address_label)) },
            placeholder = { Text(stringResource(R.string.address_hint)) },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
            singleLine = true,
            enabled = !busy && !checking,
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = code,
            onValueChange = { if (it.length <= 128) code = it },
            label = { Text(stringResource(R.string.code_label)) },
            placeholder = { Text(stringResource(R.string.code_hint)) },
            keyboardOptions =
                KeyboardOptions(keyboardType = KeyboardType.Password, imeAction = ImeAction.Done),
            keyboardActions = KeyboardActions(onDone = { submit(false) }),
            visualTransformation = PasswordVisualTransformation(),
            singleLine = true,
            enabled = !busy && !checking,
            modifier = Modifier.fillMaxWidth(),
        )
    }
    message?.let { AccessNotice(it) }
    val action =
        when {
            busy -> R.string.connecting
            registration -> R.string.registration_enter
            else -> R.string.sign_in
        }
    AccessAction(action, canEnter) { submit(false) }
    if (setup == null || message != null || checking) {
        TextButton(
            onClick = { submit(true) },
            enabled = !busy && !checking && origin.isNotBlank(),
        ) {
            Text(
                stringResource(if (checking) R.string.address_checking else R.string.check_address)
            )
        }
    }
    TextButton(onClick = onBack, enabled = !busy) { Text(stringResource(R.string.back)) }
}

@Composable
private fun AccessTitle(label: Int) {
    Text(
        stringResource(label),
        style = MaterialTheme.typography.headlineLarge,
        fontFamily = FontFamily.Serif,
        modifier = Modifier.padding(top = 8.dp).semantics { heading() },
        textAlign = TextAlign.Center,
    )
}

@Composable
private fun AccessHint(label: Int) {
    Text(
        stringResource(label),
        style = MaterialTheme.typography.bodyLarge,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        textAlign = TextAlign.Center,
    )
}

@Composable
private fun AccessOrigin(origin: String) {
    Surface(
        color = MaterialTheme.colorScheme.surfaceContainer,
        shape = MaterialTheme.shapes.large,
    ) {
        Text(
            origin,
            Modifier.fillMaxWidth().padding(16.dp),
            textAlign = TextAlign.Center,
            style = MaterialTheme.typography.titleMedium,
        )
    }
}

@Composable
private fun AccessNotice(label: Int) {
    Text(
        stringResource(label),
        style = MaterialTheme.typography.bodyMedium,
        textAlign = TextAlign.Center,
        color =
            if (label == R.string.address_check_ready) MaterialTheme.colorScheme.primary
            else MaterialTheme.colorScheme.error,
        modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
    )
}

@Composable
private fun AccessAction(label: Int, enabled: Boolean = true, onClick: () -> Unit) {
    Button(
        onClick = onClick,
        enabled = enabled,
        modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
    ) {
        Text(stringResource(label), style = MaterialTheme.typography.titleMedium)
    }
}
