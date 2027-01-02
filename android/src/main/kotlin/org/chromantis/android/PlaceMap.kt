package org.chromantis.android

import android.graphics.Paint
import android.view.MotionEvent
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculateCentroid
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.listSaver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.isFinite
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.input.pointer.PointerEventType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

@Composable
internal fun PlaceMap(
    api: ChromantisApi,
    onExpired: () -> Unit,
    onOpen: (RegisteredPlace) -> Unit,
) {
    val assets = LocalContext.current.assets
    Column(Modifier.fillMaxSize()) {
        LoadContent(
            onExpired = onExpired,
            load = {
                val places = api.mapPlaces().filter { it.pin != null }
                val earth =
                    withContext(Dispatchers.IO) {
                        assets.open("earth.bin").use { EarthMap(it.readBytes()) }
                    }
                earth to places
            },
            failureLabel = {
                if (it.hasStatus(404)) R.string.place_map_unavailable else errorLabel(it)
            },
        ) { (earth, places) ->
            WorldPlaceMap(earth, places, onOpen)
        }
    }
}

private val cameraSaver =
    listSaver<MapCamera, Float>(
        save = { listOf(it.center.x, it.center.y, it.zoom) },
        restore = { MapCamera(Offset(it[0], it[1]), it[2]) },
    )

@Composable
internal fun WorldPlaceMap(
    earth: EarthMap,
    places: List<RegisteredPlace>,
    onOpen: (RegisteredPlace) -> Unit,
) {
    // Zero means "fit the collection" until the first gesture, including after a resize.
    var requested by
        rememberSaveable(stateSaver = cameraSaver) { mutableStateOf(MapCamera(zoom = 0f)) }
    var selectedId by rememberSaveable { mutableLongStateOf(0L) }
    var canvasSize by remember { mutableStateOf(IntSize.Zero) }
    var choices by remember { mutableStateOf<List<RegisteredPlace>?>(null) }
    val density = LocalDensity.current
    val margin = with(density) { 34.dp.toPx() }
    val view = remember(canvasSize, margin) { MapViewport(canvasSize, margin) }
    val points = remember(places) { places.mapNotNull { it.pin?.mapPoint() } }
    val fitted = remember(view, points) { view.fit(points) }
    val selected = places.firstOrNull { it.id == selectedId }
    val palette = MaterialTheme.colorScheme
    val description = stringResource(R.string.place_map_description)

    fun current(): MapCamera =
        if (requested.zoom == 0f) fitted else view.bounded(requested.center, requested.zoom)

    fun move(pivot: Offset, pan: Offset, factor: Float) {
        // Read state on every event: a pinch can send several updates between frames.
        requested = view.move(current(), pivot, pan, factor)
    }

    val camera = current()
    val markers = view.markers(places, camera, margin, selectedId)
    val level = stringResource(R.string.place_map_level, camera.zoom)
    val transform by rememberUpdatedState<(Offset, Offset, Float) -> Unit>(::move)
    val tap by
        rememberUpdatedState<(Offset) -> Unit> { position ->
            val target =
                markers
                    .minByOrNull { (it.tip - Offset(0f, margin * .32f) - position).getDistance() }
                    ?.takeIf {
                        (it.tip - Offset(0f, margin * .32f) - position).getDistance() <=
                            margin * .75f
                    }
            when {
                target == null -> selectedId = 0
                target.places.size == 1 -> selectedId = target.places.single().id
                else -> {
                    val members = target.places.mapNotNull { it.pin?.mapPoint() }
                    val close = view.fit(members, maxMapZoom)
                    if (members.distinct().size > 1 && close.zoom > camera.zoom * 1.1f) {
                        selectedId = 0
                        requested = close
                    } else choices = target.places
                }
            }
        }

    @Composable
    fun MapSurface(modifier: Modifier) {
        Canvas(
            modifier
                .clip(MaterialTheme.shapes.large)
                .onSizeChanged { canvasSize = it }
                .semantics {
                    contentDescription = description
                    stateDescription = level
                }
                .pointerInput(Unit) {
                    var previousTap = Offset.Zero
                    var previousTime = 0L
                    awaitEachGesture {
                        val down = awaitFirstDown()
                        down.consume()
                        val active = mutableSetOf(down.id)
                        val primaryId = down.id
                        var transformed = false
                        var slopPending = true
                        do {
                            val event = awaitPointerEvent()
                            val changes = event.changes
                            if (
                                event.motionEvent?.action == MotionEvent.ACTION_CANCEL ||
                                    changes.any { it.isConsumed } ||
                                    changes.isEmpty()
                            ) {
                                previousTime = 0L
                                break
                            }
                            val released = changes.filter { !it.pressed && it.id in active }
                            active.removeAll { id -> released.any { it.id == id } }
                            active.addAll(changes.filter { it.pressed }.map { it.id })
                            val focus =
                                changes.firstOrNull { it.id == primaryId }
                                    ?: changes.firstOrNull { it.id in active }
                                    ?: released.firstOrNull()
                                    ?: break
                            if (!focus.position.isFinite) {
                                previousTime = 0L
                                break
                            }
                            if (
                                active.size > 1 ||
                                    (focus.position - down.position).getDistance() >
                                        viewConfiguration.touchSlop
                            ) {
                                transformed = true
                                previousTime = 0L
                            }
                            if (transformed) {
                                var pan = event.calculatePan()
                                if (slopPending) {
                                    // Ignore movement before touch slop so the first drag never
                                    // jumps.
                                    slopPending = false
                                    val total = focus.position - down.position
                                    val distance = total.getDistance()
                                    pan =
                                        if (
                                            distance > viewConfiguration.touchSlop &&
                                                distance < pan.getDistance()
                                        )
                                            pan * (distance - viewConfiguration.touchSlop) /
                                                distance
                                        else Offset.Zero
                                }
                                val pivot = event.calculateCentroid(useCurrent = false)
                                if (pan.isFinite && pivot.isFinite) {
                                    transform(pivot, pan, event.calculateZoom())
                                }
                            } else if (
                                event.type == PointerEventType.Release &&
                                    released.size == 1 &&
                                    active.isEmpty() &&
                                    focus.uptimeMillis - down.uptimeMillis <
                                        viewConfiguration.longPressTimeoutMillis
                            ) {
                                if (
                                    previousTime != 0L &&
                                        focus.uptimeMillis - previousTime in
                                            viewConfiguration
                                                .doubleTapMinTimeMillis..viewConfiguration
                                                    .doubleTapTimeoutMillis &&
                                        (focus.position - previousTap).getDistance() < 48.dp.toPx()
                                ) {
                                    transform(focus.position, Offset.Zero, 2f)
                                    previousTime = 0L
                                } else {
                                    previousTap = focus.position
                                    previousTime = focus.uptimeMillis
                                    tap(focus.position)
                                }
                            }
                            changes.forEach { it.consume() }
                        } while (event.changes.any { it.pressed })
                        if (transformed) previousTime = 0L
                    }
                }
        ) {
            // onSizeChanged can commit during layout, leaving one frame with a stale viewport.
            if (
                canvasSize == IntSize.Zero ||
                    (view.midpoint - Offset(size.width / 2f, size.height / 2f)).getDistance() > 1f
            )
                return@Canvas
            earth.draw(this, view, camera, palette, markers, selectedId)
            for (marker in markers) drawMapPin(
                marker,
                marker.places.any { it.id == selectedId },
                palette,
            )
        }
    }

    @Composable
    fun Controls(modifier: Modifier) {
        Column(modifier.verticalScroll(rememberScrollState()).padding(vertical = 4.dp)) {
            FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
                TextButton(
                    onClick = { move(view.midpoint, Offset.Zero, 2f) },
                    enabled = camera.zoom < maxMapZoom,
                ) {
                    Text(stringResource(R.string.place_map_zoom_in))
                }
                TextButton(
                    onClick = { move(view.midpoint, Offset.Zero, .5f) },
                    enabled = camera.zoom > 1f,
                ) {
                    Text(stringResource(R.string.place_map_zoom_out))
                }
                if (places.isNotEmpty()) {
                    TextButton(onClick = { requested = MapCamera(zoom = 0f) }) {
                        Text(stringResource(R.string.place_map_fit))
                    }
                }
                TextButton(enabled = camera.zoom > 1f, onClick = { requested = MapCamera() }) {
                    Text(stringResource(R.string.place_map_reset))
                }
            }
            if (places.isNotEmpty()) {
                OutlinedButton(onClick = { choices = places }, modifier = Modifier.fillMaxWidth()) {
                    LibraryIcon(R.drawable.ic_place)
                    Spacer(Modifier.width(6.dp))
                    Text(stringResource(R.string.place_choose_marker))
                }
            }
            if (selected == null) {
                Text(
                    stringResource(
                        if (places.isEmpty()) R.string.place_map_empty else R.string.place_map_help
                    ),
                    modifier = Modifier.padding(vertical = 6.dp),
                    color = palette.onSurfaceVariant,
                    style = MaterialTheme.typography.bodyMedium,
                )
            } else {
                Column(Modifier.fillMaxWidth().semantics { liveRegion = LiveRegionMode.Polite }) {
                    Text(selected.name, style = MaterialTheme.typography.titleMedium)
                    Text(
                        pluralStringResource(
                            R.plurals.album_count,
                            selected.albumCount,
                            selected.albumCount,
                        )
                    )
                }
                if (selected.albumCount > 0) {
                    Button(onClick = { onOpen(selected) }) {
                        Text(stringResource(R.string.place_map_view_albums))
                    }
                }
            }
            Text(
                stringResource(R.string.place_map_credit),
                style = MaterialTheme.typography.bodySmall,
                color = palette.onSurfaceVariant,
            )
        }
    }

    // Only the controls scroll. A drag on the map always belongs to the map.
    BoxWithConstraints(Modifier.fillMaxSize()) {
        if (maxWidth > 520.dp && maxHeight < 360.dp) {
            Row(Modifier.fillMaxSize(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                MapSurface(Modifier.weight(1f).fillMaxHeight())
                Controls(Modifier.width(216.dp))
            }
        } else {
            val panelHeight = minOf(232.dp, maxHeight * .48f)
            Column(Modifier.fillMaxSize()) {
                MapSurface(Modifier.fillMaxWidth().weight(1f))
                Controls(Modifier.fillMaxWidth().heightIn(max = panelHeight))
            }
        }
    }

    choices?.let { options ->
        RegisteredPlacePicker(
            title = R.string.place_choose_marker,
            load = { options },
            onDenied = { choices = null },
            onDismiss = { choices = null },
            onSelect = { place ->
                selectedId = place.id
                place.pin?.let { pin ->
                    requested = view.bounded(pin.mapPoint(), maxOf(current().zoom, 128f))
                }
                choices = null
            },
        )
    }
}

private fun DrawScope.drawMapPin(marker: MapMarker, selected: Boolean, palette: ColorScheme) {
    val count = marker.places.size
    val radius = (if (count > 1) 15.dp else if (selected) 12.dp else 9.dp).toPx()
    val head = marker.tip - Offset(0f, if (count > 1) 10.dp.toPx() else radius * 1.4f)
    val fill = if (selected) palette.tertiary else palette.primary
    val detail = if (selected) palette.onTertiary else palette.onPrimary
    if (count == 1) {
        val tip =
            Path().apply {
                moveTo(head.x - radius * .85f, head.y + radius * .5f)
                lineTo(head.x + radius * .85f, head.y + radius * .5f)
                lineTo(marker.tip.x, marker.tip.y + 2.dp.toPx())
                close()
            }
        drawPath(tip, fill)
    }
    drawCircle(detail, radius + 1.5.dp.toPx(), head)
    drawCircle(fill, radius, head)
    if (count == 1) {
        drawCircle(detail, radius * .35f, head)
    } else {
        val text =
            Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = detail.toArgb()
                textSize = 13.dp.toPx()
                textAlign = Paint.Align.CENTER
                isFakeBoldText = true
            }
        drawContext.canvas.nativeCanvas.drawText(
            if (count > 99) "99+" else count.toString(),
            head.x,
            head.y - (text.ascent() + text.descent()) / 2f,
            text,
        )
    }
}
