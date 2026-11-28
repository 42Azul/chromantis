package org.chromantis.android

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.AssistChip
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp

@Composable
internal fun ConfirmedPhotoSearch(
    api: ChromantisApi,
    onExpired: () -> Unit,
    exactTag: String? = null,
    initialBookmark: PhotoSearchBookmark? = null,
    onSaveBookmark: ((PhotoSearchBookmark) -> Unit)? = null,
    onOpen: (Entry) -> Unit,
) {
    val savedPersonSearch = initialBookmark?.takeIf { it.personFirst }
    var draft by rememberSaveable { mutableStateOf(savedPersonSearch?.person.orEmpty()) }
    var draftTag by rememberSaveable { mutableStateOf(savedPersonSearch?.tag.orEmpty()) }
    var person by rememberSaveable { mutableStateOf(initialBookmark?.person.orEmpty()) }
    var tag by rememberSaveable { mutableStateOf(savedPersonSearch?.tag.orEmpty()) }
    var draftYear by rememberSaveable { mutableStateOf("") }
    var year by rememberSaveable { mutableStateOf(initialBookmark?.year) }
    var showPeople by rememberSaveable { mutableStateOf(false) }
    val focus = LocalFocusManager.current
    val validYear = draftYear.toIntOrNull()?.takeIf { it in 1000..9999 }
    fun applyYear() {
        val value = validYear ?: return
        focus.clearFocus()
        year = value
    }
    fun submit() {
        if (draft.isBlank()) return
        focus.clearFocus()
        person = draft.trim()
        tag = draftTag.trim()
    }
    if (exactTag != null) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(stringResource(R.string.exact_tag_results, exactTag), Modifier.weight(1f))
            onSaveBookmark?.let { SavePhotoSearch(PhotoSearchBookmark(exactTag, person, year), it) }
        }
    }
    Text(stringResource(R.string.confirmed_photo_explanation))
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        OutlinedTextField(
            value = draft,
            onValueChange = { if (it.length <= 100) draft = it },
            label = { Text(stringResource(R.string.people_filter)) },
            singleLine = true,
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = { submit() }),
            modifier = Modifier.weight(1f),
        )
        TextButton(onClick = ::submit, enabled = draft.isNotBlank()) {
            Text(stringResource(R.string.search))
        }
    }
    if (exactTag == null && person.isEmpty()) {
        TextButton(
            onClick = {
                focus.clearFocus()
                showPeople = true
            }
        ) {
            Text(stringResource(R.string.choose_search_person))
        }
    }
    if (showPeople) {
        AlertDialog(
            onDismissRequest = { showPeople = false },
            title = { Text(stringResource(R.string.choose_search_person)) },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    LoadContent(onExpired, load = { api.people() }) { people ->
                        var query by rememberSaveable { mutableStateOf("") }
                        PhotoPersonPicker(people, query, { query = it }) { selected ->
                            draft = selected.name
                            submit()
                            showPeople = false
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { showPeople = false }) {
                    Text(stringResource(R.string.cancel))
                }
            },
        )
    }
    if (exactTag == null) {
        OutlinedTextField(
            value = draftTag,
            onValueChange = { if (it.length <= 40) draftTag = it },
            label = { Text(stringResource(R.string.confirmed_photo_tag)) },
            singleLine = true,
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = { submit() }),
            modifier = Modifier.fillMaxWidth(),
        )
    } else if (person.isNotEmpty()) {
        val label = stringResource(R.string.filter_person, person)
        val description = stringResource(R.string.remove_search_filter, label)
        AssistChip(
            onClick = {
                person = ""
                draft = ""
            },
            label = { Text(label) },
            trailingIcon = { LibraryIcon(R.drawable.ic_close, Modifier.size(16.dp)) },
            modifier = Modifier.semantics { contentDescription = description },
        )
    }
    if (exactTag != null || person.isNotEmpty()) {
        val activeYear = year
        if (activeYear == null) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(
                    value = draftYear,
                    onValueChange = {
                        if (it.length <= 4 && it.all { digit -> digit in '0'..'9' }) draftYear = it
                    },
                    label = { Text(stringResource(R.string.photo_album_year)) },
                    singleLine = true,
                    keyboardOptions =
                        KeyboardOptions(
                            keyboardType = KeyboardType.Number,
                            imeAction = ImeAction.Search,
                        ),
                    keyboardActions = KeyboardActions(onSearch = { applyYear() }),
                    modifier = Modifier.weight(1f),
                )
                TextButton(onClick = ::applyYear, enabled = validYear != null) {
                    Text(stringResource(R.string.apply_photo_year))
                }
            }
        } else {
            val label = stringResource(R.string.filter_year, activeYear.toString())
            val description = stringResource(R.string.remove_search_filter, label)
            AssistChip(
                onClick = {
                    year = null
                    draftYear = ""
                },
                label = { Text(label) },
                trailingIcon = { LibraryIcon(R.drawable.ic_close, Modifier.size(16.dp)) },
                modifier = Modifier.semantics { contentDescription = description },
            )
        }
    }
    if (exactTag == null && person.isNotEmpty()) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(stringResource(R.string.confirmed_photo_results, person), Modifier.weight(1f))
            onSaveBookmark?.let {
                SavePhotoSearch(PhotoSearchBookmark(tag, person, year, personFirst = true), it)
            }
        }
        if (tag.isNotEmpty()) Text(stringResource(R.string.confirmed_photo_tag_result, tag))
    }
    if (exactTag != null || person.isNotEmpty()) {
        val activeTag = exactTag ?: tag
        key(person, activeTag, year) {
            EntryScreen(
                load = {
                    if (person.isEmpty()) api.taggedPhotos(activeTag, it, year)
                    else api.confirmedPhotos(person, it, activeTag, year)
                },
                onExpired = onExpired,
                onOpen = onOpen,
                photoApi = api,
                allowCollage = activeTag.isNotBlank(),
            )
        }
    }
}

@Composable
private fun SavePhotoSearch(bookmark: PhotoSearchBookmark, onSave: (PhotoSearchBookmark) -> Unit) {
    var saved by rememberSaveable(bookmark) { mutableStateOf(false) }
    TextButton(
        onClick = {
            onSave(bookmark)
            saved = true
        },
        enabled = !saved,
    ) {
        val label = if (saved) R.string.photo_search_saved else R.string.save_photo_search
        Text(stringResource(label))
    }
}
