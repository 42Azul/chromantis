package org.chromantis.android

import androidx.compose.foundation.layout.Column
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.PasswordVisualTransformation
import kotlinx.coroutines.launch

@Composable
internal fun StartIndexScan(
    api: ChromantisApi,
    onClose: () -> Unit,
    onStarted: () -> Unit,
    onInspect: () -> Unit,
) {
    var token by remember { mutableStateOf("") }
    var owner by remember { mutableStateOf<ChromantisApi?>(null) }
    var conflict by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<Int?>(null) }
    val scope = rememberCoroutineScope()
    AlertDialog(
        onDismissRequest = { if (!busy) onClose() },
        title = { Text(stringResource(R.string.index_start)) },
        text = {
            Column {
                Text(stringResource(R.string.index_owner_explanation))
                if (owner == null) {
                    OutlinedTextField(
                        value = token,
                        onValueChange = { if (it.length <= 4096) token = it },
                        label = { Text(stringResource(R.string.admin_token)) },
                        singleLine = true,
                        visualTransformation = PasswordVisualTransformation(),
                        enabled = !busy,
                    )
                } else {
                    Text(stringResource(R.string.index_confirm_start))
                }
                error?.let { Text(stringResource(it)) }
            }
        },
        confirmButton = {
            Button(
                enabled = !busy && (owner != null || token.isNotBlank()),
                onClick = {
                    if (conflict) {
                        onInspect()
                        return@Button
                    }
                    busy = true
                    error = null
                    scope.launch {
                        val client = owner
                        if (client == null) {
                            attempt { api.ownerClient(token) }
                                .onSuccess {
                                    owner = it
                                    token = ""
                                }
                                .onFailure { error = errorLabel(it) }
                        } else {
                            attempt { client.startIndexScan() }
                                .onSuccess { onStarted() }
                                .onFailure {
                                    conflict = it.hasStatus(409)
                                    error =
                                        if (conflict) R.string.index_already_running
                                        else errorLabel(it)
                                }
                        }
                        busy = false
                    }
                },
            ) {
                Text(
                    stringResource(
                        when {
                            conflict -> R.string.index_view_status
                            owner == null -> R.string.admin_connect
                            else -> R.string.index_confirm_action
                        }
                    )
                )
            }
        },
        dismissButton = {
            TextButton(onClick = onClose, enabled = !busy) { Text(stringResource(R.string.cancel)) }
        },
    )
}
