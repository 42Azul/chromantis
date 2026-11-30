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
) {
    var token by remember { mutableStateOf("") }
    var admin by remember { mutableStateOf<ChromantisApi?>(null) }
    var alias by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<Int?>(null) }
    val scope = rememberCoroutineScope()
    AlertDialog(
        onDismissRequest = { if (!busy) onClose() },
        title = { Text(stringResource(R.string.add_person_alias)) },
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
                        enabled = !busy,
                    )
                }
                error?.let { Text(stringResource(it)) }
            }
        },
        confirmButton = {
            Button(
                enabled = !busy && if (admin == null) token.isNotBlank() else alias.isNotBlank(),
                onClick = {
                    busy = true
                    error = null
                    val client = admin
                    scope.launch {
                        if (client == null) {
                            attempt { api.administrativeClient(token) }
                                .onSuccess {
                                    admin = it
                                    token = ""
                                }
                                .onFailure { error = errorLabel(it) }
                        } else {
                            attempt { client.addAlias(id, alias) }
                                .onSuccess { onSaved() }
                                .onFailure { error = errorLabel(it) }
                        }
                        busy = false
                    }
                },
            ) {
                Text(
                    stringResource(
                        if (admin == null) R.string.admin_connect else R.string.save_album
                    )
                )
            }
        },
        dismissButton = {
            TextButton(onClick = onClose, enabled = !busy) { Text(stringResource(R.string.cancel)) }
        },
    )
}
