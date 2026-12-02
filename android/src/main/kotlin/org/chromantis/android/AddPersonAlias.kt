package org.chromantis.android

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.text.KeyboardOptions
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
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import kotlinx.coroutines.launch

@Composable
internal fun AddPersonAlias(
    api: ChromantisApi,
    id: String,
    onClose: () -> Unit,
    onSaved: () -> Unit,
    originalAlias: String? = null,
) {
    var token by remember { mutableStateOf("") }
    var admin by remember { mutableStateOf<ChromantisApi?>(null) }
    var alias by remember { mutableStateOf(originalAlias.orEmpty()) }
    var confirming by remember { mutableStateOf(false) }
    var removing by remember { mutableStateOf(false) }
    var conflict by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<Int?>(null) }
    val scope = rememberCoroutineScope()
    AlertDialog(
        onDismissRequest = { if (!busy) onClose() },
        title = {
            Text(
                stringResource(
                    if (originalAlias == null) R.string.add_person_alias
                    else R.string.correct_person_alias
                )
            )
        },
        text = {
            Column {
                if (admin == null) {
                    Text(stringResource(R.string.admin_temporary))
                    OutlinedTextField(
                        value = token,
                        onValueChange = { if (it.length <= 4096) token = it },
                        label = { Text(stringResource(R.string.admin_token)) },
                        singleLine = true,
                        visualTransformation = PasswordVisualTransformation(),
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                        enabled = !busy,
                    )
                } else {
                    OutlinedTextField(
                        value = alias,
                        onValueChange = { if (it.length <= 100) alias = it },
                        label = { Text(stringResource(R.string.new_person_alias)) },
                        singleLine = true,
                        enabled = !busy && !confirming,
                    )
                    if (originalAlias != null && !confirming) {
                        TextButton(
                            enabled = !busy,
                            onClick = {
                                removing = true
                                confirming = true
                            },
                        ) {
                            Text(stringResource(R.string.remove_person_alias))
                        }
                    }
                    if (confirming && removing) {
                        Text(stringResource(R.string.confirm_alias_remove, originalAlias.orEmpty()))
                    } else if (confirming) {
                        Text(
                            stringResource(
                                R.string.confirm_alias_change,
                                originalAlias.orEmpty(),
                                alias.trim(),
                            )
                        )
                    }
                }
                error?.let { Text(stringResource(it)) }
                if (conflict) {
                    TextButton(onClick = onSaved) {
                        Text(stringResource(R.string.reload_person_aliases))
                    }
                }
            }
        },
        confirmButton = {
            Button(
                enabled =
                    !busy &&
                        !conflict &&
                        if (admin == null) token.isNotBlank() else alias.isNotBlank(),
                onClick = {
                    busy = true
                    error = null
                    val client = admin
                    if (client != null && originalAlias != null && !confirming) {
                        confirming = true
                        busy = false
                        return@Button
                    }
                    scope.launch {
                        if (client == null) {
                            attempt { api.administrativeClient(token) }
                                .onSuccess {
                                    admin = it
                                    token = ""
                                }
                                .onFailure { error = errorLabel(it) }
                        } else {
                            attempt {
                                    when {
                                        removing ->
                                            client.removeAlias(id, requireNotNull(originalAlias))
                                        originalAlias == null -> client.addAlias(id, alias)
                                        else -> client.correctAlias(id, originalAlias, alias)
                                    }
                                }
                                .onSuccess { onSaved() }
                                .onFailure {
                                    conflict = it.hasStatus(409)
                                    error =
                                        if (conflict) R.string.person_alias_changed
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
                            admin == null -> R.string.admin_connect
                            removing -> R.string.confirm_alias_remove_action
                            confirming -> R.string.confirm_alias_save
                            else -> R.string.save_album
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
