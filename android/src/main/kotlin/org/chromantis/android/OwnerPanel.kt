package org.chromantis.android

import android.content.Context
import android.content.Intent
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.window.SecureFlagPolicy
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import kotlinx.coroutines.launch

private enum class OwnerPage {
    HOME,
    INVITE,
    ALBUM,
    REVOKE,
    SCAN,
    DELIVER,
}

private class OwnerResult(val payload: OwnerDelivery, val publicAlbum: Boolean)

@Composable
internal fun OwnerAlbumButton(album: Entry) {
    // Hide the shortcut until this phone has successfully opened the owner panel.
    // The preference only controls its visibility. Every action still needs a fresh login.
    val context = LocalContext.current
    if (context.getSharedPreferences("private_owner", Context.MODE_PRIVATE).contains("origin")) {
        OwnerButton(album)
    }
}

@Composable
internal fun OwnerButton(album: Entry? = null) {
    var open by remember { mutableStateOf(false) }
    TextButton(onClick = { open = true }) {
        Text(
            stringResource(if (album == null) R.string.owner_panel else R.string.owner_create_link)
        )
    }
    if (open) {
        val lifecycle = LocalLifecycleOwner.current.lifecycle
        DisposableEffect(lifecycle) {
            val observer = LifecycleEventObserver { _, event ->
                if (event == Lifecycle.Event.ON_STOP) open = false
            }
            lifecycle.addObserver(observer)
            onDispose { lifecycle.removeObserver(observer) }
        }
        Dialog(
            onDismissRequest = { open = false },
            properties =
                DialogProperties(
                    usePlatformDefaultWidth = false,
                    securePolicy = SecureFlagPolicy.SecureOn,
                    decorFitsSystemWindows = false,
                ),
        ) {
            Surface(Modifier.fillMaxSize()) { OwnerPanel(album) { open = false } }
        }
    }
}

@Composable
internal fun OwnerPanel(initialAlbum: Entry?, close: () -> Unit) {
    val context = LocalContext.current
    // The address is entered by the owner. Never take it from an imported family invitation.
    val settings = remember { context.getSharedPreferences("private_owner", Context.MODE_PRIVATE) }
    var address by remember { mutableStateOf(settings.getString("origin", "").orEmpty()) }
    var client by remember { mutableStateOf<ChromantisApi?>(null) }
    var data by remember { mutableStateOf<OwnerDashboard?>(null) }
    var page by remember { mutableStateOf(OwnerPage.HOME) }
    var delivery by remember { mutableStateOf<OwnerResult?>(null) }
    var revoking by remember { mutableStateOf<OwnerGrant?>(null) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<Int?>(null) }
    var feedback by remember { mutableStateOf<Int?>(null) }
    val scope = rememberCoroutineScope()
    val scroll = rememberScrollState()
    fun show(next: OwnerPage) {
        if (next != OwnerPage.DELIVER) delivery = null
        page = next
        error = null
        feedback = null
        scope.launch { scroll.scrollTo(0) }
    }
    fun runRequest(write: Boolean = false, action: suspend () -> Unit) {
        if (busy) return
        busy = true
        error = null
        feedback = null
        scope.launch {
            attempt { action() }
                .onFailure { failure ->
                    val denied = failure.hasStatus(401) || failure.hasStatus(403)
                    if (denied) {
                        client = null
                        data = null
                        show(OwnerPage.HOME)
                    }
                    error =
                        when {
                            denied -> R.string.owner_denied
                            failure is GuestOffline -> R.string.owner_guest_offline
                            failure is IllegalArgumentException && !write ->
                                R.string.invalid_address
                            failure.hasStatus(409) && page == OwnerPage.SCAN ->
                                R.string.index_already_running
                            write -> R.string.owner_uncertain
                            failure.hasStatus(404) -> R.string.owner_unavailable
                            else -> errorLabel(failure)
                        }
                    scroll.scrollTo(0)
                }
            busy = false
        }
    }
    fun home() {
        show(OwnerPage.HOME)
        client?.let { api -> runRequest { data = api.ownerDashboard() } }
    }
    fun deliver(publicAlbum: Boolean = false, create: suspend () -> OwnerDelivery) {
        runRequest(write = true) {
            delivery = OwnerResult(create(), publicAlbum)
            show(OwnerPage.DELIVER)
        }
    }
    val api = client
    val dashboard = data
    BackHandler(enabled = page != OwnerPage.HOME) { if (!busy) home() }
    Column(Modifier.systemBarsPadding().imePadding().padding(horizontal = 20.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(
                stringResource(R.string.owner_account),
                Modifier.weight(1f),
                style = MaterialTheme.typography.titleLarge,
            )
            TextButton(
                onClick = { if (page == OwnerPage.HOME) close() else home() },
                enabled = !busy,
            ) {
                Text(
                    stringResource(
                        if (page == OwnerPage.HOME) R.string.owner_close else R.string.back
                    )
                )
            }
        }
        if (busy) LinearProgressIndicator(Modifier.fillMaxWidth())
        Column(
            Modifier.weight(1f).fillMaxWidth().verticalScroll(scroll).padding(vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            error?.let { Text(stringResource(it), color = MaterialTheme.colorScheme.error) }
            feedback?.let { Text(stringResource(it), color = MaterialTheme.colorScheme.primary) }
            if (api == null || dashboard == null) {
                OwnerSignIn(address, { address = it }, busy) { token ->
                    runRequest {
                        val owner = ChromantisApi(address, adminToken = token)
                        val loaded = owner.ownerDashboard()
                        settings.edit().putString("origin", owner.origin).apply()
                        client = owner
                        data = loaded
                        if (initialAlbum != null) show(OwnerPage.ALBUM)
                    }
                }
            } else
                when (page) {
                    OwnerPage.HOME ->
                        OwnerOverview(
                            dashboard,
                            busy,
                            onRefresh = ::home,
                            onInvite = { show(OwnerPage.INVITE) },
                            onLink = { show(OwnerPage.ALBUM) },
                            onScan = { show(OwnerPage.SCAN) },
                            onRevoke = {
                                revoking = it
                                show(OwnerPage.REVOKE)
                            },
                        )
                    OwnerPage.INVITE ->
                        InviteDevice(api.origin, busy) { label, origin ->
                            deliver { api.inviteDevice(label, origin) }
                        }
                    OwnerPage.ALBUM ->
                        ShareAlbumForm(api, initialAlbum, dashboard, busy) {
                            album,
                            label,
                            days,
                            publicOrigin ->
                            deliver(publicAlbum = publicOrigin != null) {
                                api.shareAlbum(album, label, days, publicOrigin)
                            }
                        }
                    OwnerPage.DELIVER -> Delivery(requireNotNull(delivery), ::home)
                    OwnerPage.SCAN -> {
                        OwnerTitle(stringResource(R.string.index_start))
                        Text(stringResource(R.string.index_confirm_start))
                        Button(
                            enabled = !busy,
                            onClick = {
                                runRequest(write = true) {
                                    api.startIndexScan()
                                    show(OwnerPage.HOME)
                                    feedback = R.string.index_scan_accepted
                                    data = api.ownerDashboard()
                                }
                            },
                        ) {
                            Text(stringResource(R.string.index_confirm_action))
                        }
                    }
                    OwnerPage.REVOKE -> {
                        val grant = requireNotNull(revoking)
                        val label = grant.label.ifBlank { stringResource(R.string.owner_legacy) }
                        OwnerTitle(stringResource(R.string.owner_confirm_revoke, label))
                        grant.album?.let { Text(it) }
                        Text(stringResource(R.string.owner_revoke_help))
                        Button(
                            enabled = !busy,
                            colors =
                                ButtonDefaults.buttonColors(
                                    containerColor = MaterialTheme.colorScheme.error
                                ),
                            onClick = {
                                runRequest(write = true) {
                                    api.revokeAccess(grant)
                                    show(OwnerPage.HOME)
                                    feedback = R.string.owner_revoked
                                    data = api.ownerDashboard()
                                }
                            },
                        ) {
                            Text(stringResource(R.string.owner_revoke))
                        }
                    }
                }
        }
    }
}

@Composable
internal fun OwnerTitle(text: String) {
    Text(
        text,
        Modifier.semantics { heading() },
        style = MaterialTheme.typography.titleMedium,
        color = MaterialTheme.colorScheme.primary,
    )
}

@Composable
private fun OwnerSignIn(
    address: String,
    onAddress: (String) -> Unit,
    busy: Boolean,
    connect: (String) -> Unit,
) {
    var token by remember { mutableStateOf("") }
    OwnerTitle(stringResource(R.string.owner_vpn_only))
    Text(stringResource(R.string.owner_help))
    OutlinedTextField(
        value = address,
        onValueChange = { if (it.length <= 512) onAddress(it) },
        modifier = Modifier.fillMaxWidth(),
        singleLine = true,
        enabled = !busy,
        label = { Text(stringResource(R.string.owner_address)) },
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
    )
    OutlinedTextField(
        value = token,
        onValueChange = { if (it.length <= 4096) token = it },
        modifier = Modifier.fillMaxWidth(),
        singleLine = true,
        enabled = !busy,
        label = { Text(stringResource(R.string.owner_token)) },
        visualTransformation = PasswordVisualTransformation(),
        keyboardOptions =
            KeyboardOptions(keyboardType = KeyboardType.Password, autoCorrectEnabled = false),
    )
    Text(stringResource(R.string.owner_ephemeral), style = MaterialTheme.typography.bodyMedium)
    Button(
        onClick = {
            connect(token.trim())
            token = ""
        },
        enabled = !busy && address.isNotBlank() && token.isNotBlank(),
    ) {
        Text(stringResource(R.string.admin_connect))
    }
}

@Composable
internal fun OwnerOverview(
    dashboard: OwnerDashboard,
    busy: Boolean,
    onRefresh: () -> Unit,
    onInvite: () -> Unit,
    onLink: () -> Unit,
    onScan: () -> Unit,
    onRevoke: (OwnerGrant) -> Unit,
) {
    OwnerTitle(stringResource(R.string.owner_health))
    Text(
        stringResource(R.string.owner_counts, dashboard.photos, dashboard.albums),
        style = MaterialTheme.typography.headlineSmall,
    )
    Text(stringResource(indexStateLabel(dashboard.index.state)))
    dashboard.index.indexedAt?.let {
        Text(
            stringResource(R.string.index_last_success, indexDate(it)),
            style = MaterialTheme.typography.bodyMedium,
        )
    }
    if (!dashboard.thumbnails) Text(stringResource(R.string.owner_no_previews))
    if (dashboard.index.emptyListing) Text(stringResource(R.string.index_empty_archive))
    Row(verticalAlignment = Alignment.CenterVertically) {
        TextButton(onClick = onRefresh, enabled = !busy, modifier = Modifier.weight(1f)) {
            Text(stringResource(R.string.index_refresh))
        }
        TextButton(
            onClick = onScan,
            enabled = !busy && dashboard.index.state != IndexState.RUNNING,
            modifier = Modifier.weight(1f),
        ) {
            Text(stringResource(R.string.index_start))
        }
    }
    OwnerTitle(stringResource(R.string.owner_links))
    Text(
        dashboard.publicOrigin?.let { stringResource(R.string.owner_link_browser_address, it) }
            ?: stringResource(R.string.owner_no_public),
        style = MaterialTheme.typography.bodyMedium,
    )
    Button(onClick = onLink, enabled = !busy) { Text(stringResource(R.string.owner_create_link)) }
    GrantList(dashboard.links, busy, onRevoke)
    OwnerTitle(stringResource(R.string.owner_access))
    OutlinedButton(onClick = onInvite, enabled = !busy) {
        Text(stringResource(R.string.owner_invite))
    }
    GrantList(dashboard.access, busy, onRevoke)
}

@Composable
private fun GrantList(grants: List<OwnerGrant>, busy: Boolean, onRevoke: (OwnerGrant) -> Unit) {
    if (grants.isEmpty())
        Text(stringResource(R.string.owner_empty), style = MaterialTheme.typography.bodyMedium)
    grants.forEach { grant ->
        Surface(
            shape = MaterialTheme.shapes.medium,
            color = MaterialTheme.colorScheme.surfaceContainer,
        ) {
            Column(
                Modifier.fillMaxWidth().padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        grant.label.ifBlank { stringResource(R.string.owner_legacy) },
                        Modifier.weight(1f),
                        style = MaterialTheme.typography.titleMedium,
                    )
                    TextButton(onClick = { onRevoke(grant) }, enabled = !busy) {
                        Text(
                            stringResource(R.string.owner_revoke),
                            color = MaterialTheme.colorScheme.error,
                        )
                    }
                }
                grant.album?.let {
                    val access =
                        stringResource(
                            if (grant.public) R.string.owner_link_browser
                            else R.string.owner_link_private_network
                        )
                    Text("$it · $access")
                }
                val activity =
                    when {
                        grant.kind == GrantKind.INVITATION -> stringResource(R.string.owner_waiting)
                        grant.lastSeen != null ->
                            stringResource(
                                if (grant.kind == GrantKind.ALBUM) R.string.owner_link_last_use
                                else R.string.owner_today,
                                indexDate(grant.lastSeen),
                            )
                        else -> stringResource(R.string.owner_never)
                    }
                Text(activity, style = MaterialTheme.typography.bodyMedium)
                Text(
                    stringResource(R.string.owner_until, indexDate(grant.expiresAt)),
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
        }
    }
}

@Composable
private fun Delivery(delivery: OwnerResult, done: () -> Unit) {
    val context = LocalContext.current
    val result = delivery.payload
    val title =
        when {
            result.invitation -> R.string.owner_invite_ready
            delivery.publicAlbum -> R.string.owner_link_browser_ready
            else -> R.string.owner_link_private_ready
        }
    OwnerTitle(stringResource(title))
    Text(stringResource(R.string.owner_until, indexDate(result.expiresAt)))
    if (!result.invitation) {
        Text(
            stringResource(
                if (delivery.publicAlbum) R.string.owner_link_browser_delivery
                else R.string.owner_link_private_requirement
            )
        )
    }
    Text(stringResource(R.string.owner_deliver))
    SelectionContainer { Text(result.text, style = MaterialTheme.typography.bodyMedium) }
    Button(
        onClick = {
            val send =
                Intent(Intent.ACTION_SEND)
                    .setType("text/plain")
                    .putExtra(Intent.EXTRA_TEXT, result.text)
            context.startActivity(Intent.createChooser(send, null))
        }
    ) {
        Text(
            stringResource(
                if (result.invitation) R.string.share_original else R.string.owner_link_share
            )
        )
    }
    TextButton(onClick = done) { Text(stringResource(R.string.done)) }
}
