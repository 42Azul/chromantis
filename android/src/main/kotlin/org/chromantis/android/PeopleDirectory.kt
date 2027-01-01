package org.chromantis.android

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp

@Composable
internal fun PeopleDirectory(
    api: ChromantisApi,
    onExpired: () -> Unit,
    onConfirmed: () -> Unit,
    onOpen: (Entry) -> Unit,
) {
    var draft by rememberSaveable { mutableStateOf("") }
    var name by rememberSaveable { mutableStateOf("") }
    val focus = LocalFocusManager.current
    fun filter() {
        name = draft.trim()
        focus.clearFocus()
    }
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        OutlinedTextField(
            value = draft,
            onValueChange = { if (it.length <= 100) draft = it },
            label = { Text(stringResource(R.string.people_filter)) },
            singleLine = true,
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = { filter() }),
            modifier = Modifier.weight(1f),
        )
        TextButton(onClick = ::filter) { Text(stringResource(R.string.search)) }
    }
    Row(Modifier.fillMaxWidth()) {
        TextButton(onClick = onConfirmed) { Text(stringResource(R.string.confirmed_photo_search)) }
        if (name.isNotEmpty()) {
            TextButton(
                onClick = {
                    draft = ""
                    name = ""
                    focus.clearFocus()
                }
            ) {
                Text(stringResource(R.string.clear_folder_name))
            }
        }
    }
    key(name) {
        EntryScreen(load = { api.peoplePage(name, it) }, onExpired = onExpired, onOpen = onOpen)
    }
}

@Composable
internal fun PersonDirectoryDetail(
    api: ChromantisApi,
    id: String,
    onExpired: () -> Unit,
    onPhotos: () -> Unit,
    onAlbums: () -> Unit,
) {
    var editing by remember { mutableStateOf(false) }
    var originalAlias by remember { mutableStateOf<String?>(null) }
    var revision by remember { mutableIntStateOf(0) }
    if (editing) {
        AddPersonAlias(
            api,
            id,
            originalAlias = originalAlias,
            onClose = { editing = false },
            onSaved = {
                revision++
                editing = false
            },
        )
    }
    Button(onClick = onPhotos) { Text(stringResource(R.string.confirmed_photo_search)) }
    TextButton(onClick = onAlbums) { Text(stringResource(R.string.person_albums)) }
    TextButton(
        onClick = {
            originalAlias = null
            editing = true
        }
    ) {
        Text(stringResource(R.string.add_person_alias))
    }
    key(revision) {
        LoadContent(onExpired, load = { api.personAliases(id) }) { aliases ->
            LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                item {
                    Text(
                        stringResource(
                            if (aliases.isEmpty()) R.string.person_no_aliases
                            else R.string.person_aliases
                        )
                    )
                }
                items(aliases) { alias ->
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(alias, Modifier.weight(1f))
                        TextButton(
                            onClick = {
                                originalAlias = alias
                                editing = true
                            }
                        ) {
                            Text(stringResource(R.string.correct_alias_action, alias))
                        }
                    }
                }
            }
        }
    }
}
