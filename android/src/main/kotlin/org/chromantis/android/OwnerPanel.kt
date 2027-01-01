package org.chromantis.android

import android.content.Context
import android.content.Intent
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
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
    LIBRARY,
    INVITE,
    ALBUM,
    PLACES,
    ACTIVITY,
    REVOKE,
    REVOKE_LIBRARY,
    SCAN,
    DELIVER,
}

private class OwnerResult(val payload: OwnerDelivery, val publicAlbum: Boolean, val album: Entry?)

@Composable
internal fun OwnerAlbumButton(album: Entry, familyApi: ChromantisApi) {
    // Hide the shortcut until this phone has successfully opened the owner panel.
    // The preference only controls its visibility. Every action still needs a fresh login.
    val context = LocalContext.current
    if (
        context
            .getSharedPreferences("private_owner", Context.MODE_PRIVATE)
            .getString("origin", null) == familyApi.origin
    ) {
        OwnerButton(album, familyApi)
    }
}

@Composable
internal fun OwnerButton(album: Entry? = null, familyApi: ChromantisApi? = null) {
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
            Surface(Modifier.fillMaxSize()) { OwnerPanel(album, familyApi) { open = false } }
        }
    }
}

@Composable
internal fun OwnerPanel(initialAlbum: Entry?, familyApi: ChromantisApi? = null, close: () -> Unit) {
    val context = LocalContext.current
    // The address is entered by the owner. Never take it from an imported family invitation.
    val settings = remember { context.getSharedPreferences("private_owner", Context.MODE_PRIVATE) }
    var address by remember { mutableStateOf(settings.getString("origin", "").orEmpty()) }
    var client by remember { mutableStateOf<ChromantisApi?>(null) }
    var data by remember { mutableStateOf<OwnerDashboard?>(null) }
    var page by remember { mutableStateOf(OwnerPage.HOME) }
    var delivery by remember { mutableStateOf<OwnerResult?>(null) }
    var revoking by remember { mutableStateOf<OwnerGrant?>(null) }
    var revokingLibrary by remember { mutableStateOf<OwnerLibraryGrant?>(null) }
    var activity by remember { mutableStateOf<OwnerActivityPage?>(null) }
    var activityBefore by remember { mutableStateOf<Long?>(null) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<Int?>(null) }
    var feedback by remember { mutableStateOf<Int?>(null) }
    val scope = rememberCoroutineScope()
    val scroll = rememberScrollState()
    fun show(next: OwnerPage) {
        if (next != OwnerPage.DELIVER) delivery = null
        if (next != OwnerPage.REVOKE) revoking = null
        if (next != OwnerPage.REVOKE_LIBRARY) revokingLibrary = null
        if (next != OwnerPage.ACTIVITY) {
            activity = null
            activityBefore = null
        }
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
                            failure.hasStatus(404) && page == OwnerPage.ACTIVITY ->
                                R.string.owner_activity_unavailable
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
    fun deliver(
        publicAlbum: Boolean = false,
        album: Entry? = null,
        create: suspend () -> OwnerDelivery,
    ) {
        runRequest(write = true) {
            delivery = OwnerResult(create(), publicAlbum, album)
            show(OwnerPage.DELIVER)
        }
    }
    fun revoke(api: ChromantisApi, remove: suspend () -> Unit) {
        runRequest(write = true) {
            remove()
            show(OwnerPage.HOME)
            feedback = R.string.owner_revoked
            data = api.ownerDashboard()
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
                        val owner = ChromantisApi.privateOwner(address, token)
                        val loaded = owner.ownerDashboard()
                        settings.edit().putString("origin", owner.origin).apply()
                        client = owner
                        data = loaded
                        if (initialAlbum != null && familyApi?.origin == owner.origin)
                            show(OwnerPage.ALBUM)
                    }
                }
            } else {
                fun loadActivity(before: Long?) {
                    runRequest {
                        activity = api.ownerActivity(before)
                        activityBefore = before
                        scroll.scrollTo(0)
                    }
                }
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
                            onLibrary = { show(OwnerPage.LIBRARY) },
                            onPlaces = { show(OwnerPage.PLACES) },
                            onRevokeLibrary = {
                                revokingLibrary = it
                                show(OwnerPage.REVOKE_LIBRARY)
                            },
                            onActivity = {
                                show(OwnerPage.ACTIVITY)
                                loadActivity(null)
                            },
                        )
                    OwnerPage.LIBRARY ->
                        LibraryGrantForm(api.origin, busy) { label, maxDevices ->
                            deliver { api.createLibraryGrant(label, maxDevices) }
                        }
                    OwnerPage.INVITE ->
                        InviteDevice(api.origin, busy) { label, origin ->
                            deliver { api.inviteDevice(label, origin) }
                        }
                    OwnerPage.ALBUM ->
                        ShareAlbumForm(
                            api,
                            initialAlbum?.takeIf { familyApi?.origin == api.origin },
                            dashboard,
                            busy,
                        ) { album, label, days, publicOrigin ->
                            deliver(publicAlbum = publicOrigin != null, album = album) {
                                api.shareAlbum(album, label, days, publicOrigin)
                            }
                        }
                    OwnerPage.PLACES ->
                        OwnerPlaces(api, familyApi) {
                            client = null
                            data = null
                            show(OwnerPage.HOME)
                            error = R.string.owner_denied
                        }
                    OwnerPage.ACTIVITY ->
                        OwnerActivity(activity, activityBefore, busy, ::loadActivity)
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
                        val device = grant.kind == GrantKind.DEVICE
                        val title =
                            if (device) R.string.owner_confirm_revoke_device
                            else R.string.owner_confirm_revoke
                        OwnerTitle(stringResource(title, label))
                        grant.album?.let { Text(it) }
                        grant.grantLabel?.let {
                            Text(stringResource(R.string.owner_device_grant, it))
                        }
                        Text(
                            stringResource(
                                when {
                                    grant.grantId != null ->
                                        R.string.owner_revoke_granted_device_help
                                    grant.kind == GrantKind.INVITATION ->
                                        R.string.owner_revoke_invite_help
                                    else -> R.string.owner_revoke_help
                                }
                            )
                        )
                        RevokeButton(
                            busy,
                            if (device) R.string.owner_revoke_device else R.string.owner_revoke,
                        ) {
                            revoke(api) { api.revokeAccess(grant) }
                        }
                    }
                    OwnerPage.REVOKE_LIBRARY -> {
                        val grant = requireNotNull(revokingLibrary)
                        OwnerTitle(
                            stringResource(R.string.owner_confirm_revoke_library, grant.label)
                        )
                        Text(stringResource(R.string.owner_revoke_library_help))
                        RevokeButton(busy, R.string.owner_revoke_library) {
                            revoke(api) { api.revokeLibraryGrant(grant.id) }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun RevokeButton(busy: Boolean, label: Int = R.string.owner_revoke, revoke: () -> Unit) {
    Button(
        enabled = !busy,
        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error),
        onClick = revoke,
    ) {
        Text(stringResource(label))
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
    var confirmed by remember(address) { mutableStateOf(false) }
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
    Row(
        Modifier.fillMaxWidth().heightIn(min = 48.dp).toggleable(
            confirmed,
            enabled = !busy,
            role = Role.Checkbox,
        ) {
            confirmed = it
        },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Checkbox(checked = confirmed, onCheckedChange = null, enabled = !busy)
        Text(stringResource(R.string.owner_confirm_private_origin))
    }
    Button(
        onClick = {
            connect(token.trim())
            token = ""
        },
        enabled = !busy && confirmed && address.isNotBlank() && token.isNotBlank(),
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
    onLibrary: () -> Unit = {},
    onRevokeLibrary: (OwnerLibraryGrant) -> Unit = {},
    onActivity: () -> Unit = {},
    onPlaces: () -> Unit = {},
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
    OutlinedButton(onClick = onPlaces, enabled = !busy) {
        Text(stringResource(R.string.owner_places))
    }
    OwnerTitle(stringResource(R.string.owner_links))
    Text(stringResource(R.string.owner_link_scope), style = MaterialTheme.typography.bodyMedium)
    Text(
        dashboard.publicOrigin?.let { stringResource(R.string.owner_link_browser_address, it) }
            ?: stringResource(R.string.owner_no_public),
        style = MaterialTheme.typography.bodyMedium,
    )
    Button(onClick = onLink, enabled = !busy) { Text(stringResource(R.string.owner_create_link)) }
    GrantList(dashboard.links, busy, onRevoke)
    OwnerTitle(stringResource(R.string.owner_library))
    Text(stringResource(R.string.owner_library_scope), style = MaterialTheme.typography.bodyMedium)
    if (dashboard.privateEnrollment) {
        Button(onClick = onLibrary, enabled = !busy) {
            Text(stringResource(R.string.owner_library_create))
        }
    } else {
        Text(stringResource(R.string.owner_enrollment_disabled))
    }
    TextButton(onClick = onInvite, enabled = !busy) { Text(stringResource(R.string.owner_invite)) }
    OutlinedButton(onClick = onActivity, enabled = !busy) {
        Text(stringResource(R.string.owner_activity))
    }
    dashboard.grants.orEmpty().forEach { grant -> LibraryGrantCard(grant, busy, onRevokeLibrary) }
    OwnerTitle(stringResource(R.string.owner_access))
    GrantList(dashboard.access, busy, onRevoke)
}

@Composable
private fun LibraryGrantCard(
    grant: OwnerLibraryGrant,
    busy: Boolean,
    onRevoke: (OwnerLibraryGrant) -> Unit,
) {
    Surface(
        shape = MaterialTheme.shapes.medium,
        color = MaterialTheme.colorScheme.surfaceContainer,
    ) {
        Column(
            Modifier.fillMaxWidth().padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            Text(grant.label, style = MaterialTheme.typography.titleMedium)
            Text(
                if (grant.enrollmentOpen)
                    stringResource(R.string.owner_library_open_until, indexDate(grant.expiresAt))
                else stringResource(R.string.owner_library_closed),
                style = MaterialTheme.typography.bodyMedium,
            )
            Text(
                stringResource(
                    R.string.owner_library_device_count,
                    grant.issuedDevices,
                    grant.maxDevices,
                    grant.activeDevices,
                ),
                style = MaterialTheme.typography.bodyMedium,
            )
            TextButton(onClick = { onRevoke(grant) }, enabled = !busy) {
                Text(
                    stringResource(R.string.owner_revoke_library),
                    color = MaterialTheme.colorScheme.error,
                )
            }
        }
    }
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
                            stringResource(
                                if (grant.kind == GrantKind.DEVICE) R.string.owner_revoke_device
                                else R.string.owner_revoke
                            ),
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
                grant.grantLabel?.let { Text(stringResource(R.string.owner_device_grant, it)) }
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
                    stringResource(
                        if (grant.kind == GrantKind.DEVICE) R.string.owner_device_until
                        else R.string.owner_until,
                        indexDate(grant.expiresAt),
                    ),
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
            result.registration -> R.string.owner_library_ready
            result.invitation -> R.string.owner_invite_ready
            delivery.publicAlbum -> R.string.owner_link_browser_ready
            else -> R.string.owner_link_private_ready
        }
    OwnerTitle(stringResource(title))
    result.label?.let { Text(stringResource(R.string.owner_delivery_label, it)) }
    delivery.album?.let { Text(albumDisplayTitle(it.title)) }
    val expiry =
        if (result.registration) R.string.owner_library_open_until else R.string.owner_until
    Text(stringResource(expiry, indexDate(result.expiresAt)))
    when {
        result.registration -> {
            Text(stringResource(R.string.owner_library_registration_delivery))
            Text(stringResource(R.string.owner_library_forwarding))
        }
        result.invitation -> Text(stringResource(R.string.owner_invite_help))
        delivery.publicAlbum -> Text(stringResource(R.string.owner_link_browser_delivery))
        else -> Text(stringResource(R.string.owner_link_private_details))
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
                if (result.invitation || result.registration) R.string.owner_share_code
                else R.string.owner_link_share
            )
        )
    }
    TextButton(onClick = done) { Text(stringResource(R.string.done)) }
}
