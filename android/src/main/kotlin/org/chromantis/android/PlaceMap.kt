package org.chromantis.android

import android.content.res.AssetManager
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import kotlin.math.min
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject

@Composable
internal fun PlaceMap(
    api: ChromantisApi,
    onExpired: () -> Unit,
    onOpen: (RegisteredPlace) -> Unit,
) {
    val assets = LocalContext.current.assets
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(bottom = 12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        LoadContent(
            onExpired = onExpired,
            load = { loadLandOutline(assets) to api.mapPlaces().filter { it.pin != null } },
            failureLabel = {
                if (it.hasStatus(404)) R.string.place_map_unavailable else errorLabel(it)
            },
        ) { (land, places) ->
            WorldPlaceMap(land, places, onOpen)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun WorldPlaceMap(
    land: Path,
    places: List<RegisteredPlace>,
    onOpen: (RegisteredPlace) -> Unit,
) {
    var centerX by rememberSaveable { mutableFloatStateOf(180f) }
    var centerY by rememberSaveable { mutableFloatStateOf(90f) }
    var zoom by rememberSaveable { mutableFloatStateOf(1f) }
    var selectedId by rememberSaveable { mutableLongStateOf(0L) }
    var canvasSize by remember { mutableStateOf(IntSize.Zero) }
    var choices by remember { mutableStateOf<List<RegisteredPlace>?>(null) }
    val density = LocalDensity.current
    val margin = with(density) { 16.dp.toPx() }
    val canvasCenter = Offset(canvasSize.width / 2f, canvasSize.height / 2f)
    val view = MapViewport(canvasCenter, margin)
    val center = view.clamp(Offset(centerX, centerY), zoom)
    val pinPoints =
        remember(places) {
            places.mapNotNull { place -> place.pin?.let { place to it.toMapPoint() } }
        }
    val selected = places.firstOrNull { it.id == selectedId }
    val palette = MaterialTheme.colorScheme
    val mapDescription = stringResource(R.string.place_map_description)

    fun moveMap(pivot: Offset, pan: Offset, factor: Float) {
        val nextZoom = (zoom * factor).coerceIn(1f, maxMapZoom)
        val nextCenter =
            view.clamp(
                center + (pivot - canvasCenter) / view.scale(zoom) -
                    (pivot + pan - canvasCenter) / view.scale(nextZoom),
                nextZoom,
            )
        zoom = nextZoom
        centerX = nextCenter.x
        centerY = nextCenter.y
    }

    val transform by rememberUpdatedState<(Offset, Offset, Float) -> Unit>(::moveMap)
    val tap by
        rememberUpdatedState<(Offset) -> Unit> { position ->
            val hits =
                pinPoints
                    .filter { (_, point) ->
                        val marker = view.screenPoint(point, center, zoom) - Offset(0f, margin / 2f)
                        (marker - position).getDistance() <= margin * 1.5f
                    }
                    .map { it.first }
            when (hits.size) {
                0 -> selectedId = 0L
                1 -> selectedId = hits.single().id
                else -> choices = hits
            }
        }

    Canvas(
        Modifier.fillMaxWidth()
            .height(242.dp)
            .clip(MaterialTheme.shapes.medium)
            .background(palette.surface)
            .onSizeChanged { canvasSize = it }
            .semantics { contentDescription = mapDescription }
            .pointerInput(Unit) {
                detectTransformGestures { pivot, pan, scale, _ -> transform(pivot, pan, scale) }
            }
            .pointerInput(Unit) {
                detectTapGestures(
                    onTap = { tap(it) },
                    onDoubleTap = { transform(it, Offset.Zero, 2f) },
                )
            }
    ) {
        val mapScale = view.scale(zoom)
        val translation = view.screenPoint(Offset.Zero, center, zoom)
        withTransform({
            translate(translation.x, translation.y)
            scale(mapScale, mapScale, pivot = Offset.Zero)
        }) {
            drawPath(land, lerp(palette.primaryContainer, palette.primary, 0.18f))
            drawPath(land, palette.outline, style = Stroke(0.7.dp.toPx() / mapScale))
        }
        pinPoints.forEach { (place, point) ->
            if (place.id != selectedId)
                drawMapPin(view.screenPoint(point, center, zoom), false, palette)
        }
        selected?.pin?.let {
            drawMapPin(view.screenPoint(it.toMapPoint(), center, zoom), true, palette)
        }
    }

    FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        TextButton(
            onClick = { moveMap(canvasCenter, Offset.Zero, 2f) },
            enabled = zoom < maxMapZoom,
        ) {
            Text(stringResource(R.string.place_map_zoom_in))
        }
        TextButton(onClick = { moveMap(canvasCenter, Offset.Zero, 0.5f) }, enabled = zoom > 1f) {
            Text(stringResource(R.string.place_map_zoom_out))
        }
        TextButton(
            enabled = zoom > 1f,
            onClick = {
                zoom = 1f
                centerX = 180f
                centerY = 90f
            },
        ) {
            Text(stringResource(R.string.place_map_reset))
        }
    }

    if (places.isNotEmpty()) {
        TextButton(onClick = { choices = places }) {
            Text(stringResource(R.string.place_choose_marker))
        }
    }
    if (selected == null) {
        Text(
            stringResource(
                if (places.isEmpty()) R.string.place_map_empty else R.string.place_map_help
            ),
            color = palette.onSurfaceVariant,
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

    choices?.let { options ->
        RegisteredPlacePicker(
            title = R.string.place_choose_marker,
            load = { options },
            onDenied = { choices = null },
            onDismiss = { choices = null },
            onSelect = { place ->
                selectedId = place.id
                place.pin?.let { pin ->
                    if (options === places) zoom = maxOf(zoom, 4f)
                    val target = view.clamp(pin.toMapPoint(), zoom)
                    centerX = target.x
                    centerY = target.y
                }
                choices = null
            },
        )
    }
}

private const val maxMapZoom = 64f

private class MapViewport(private val midpoint: Offset, private val margin: Float) {
    private val radius =
        Offset((midpoint.x - margin).coerceAtLeast(1f), (midpoint.y - margin).coerceAtLeast(1f))
    private val fitScale = min(radius.x / 180f, radius.y / 90f)

    fun scale(zoom: Float) = fitScale * zoom

    fun screenPoint(point: Offset, center: Offset, zoom: Float) =
        midpoint + (point - center) * scale(zoom)

    fun clamp(point: Offset, zoom: Float): Offset {
        val xInset = (radius.x / scale(zoom)).coerceAtMost(180f)
        val yInset = (radius.y / scale(zoom)).coerceAtMost(90f)
        return Offset(
            point.x.coerceIn(xInset, 360f - xInset),
            point.y.coerceIn(yInset, 180f - yInset),
        )
    }
}

private fun PlacePin.toMapPoint() = Offset(longitude.toFloat() + 180f, 90f - latitude.toFloat())

private fun DrawScope.drawMapPin(tip: Offset, selected: Boolean, palette: ColorScheme) {
    val radius = (if (selected) 10.dp else 8.dp).toPx()
    if (tip.x !in -radius..(size.width + radius) || tip.y !in 0f..(size.height + radius * 2)) return
    val head = tip - Offset(0f, radius * 1.25f)
    val marker =
        Path().apply {
            moveTo(tip.x, tip.y)
            cubicTo(tip.x - radius, head.y, tip.x - radius, head.y, head.x - radius, head.y)
            arcTo(
                Rect(head - Offset(radius, radius), Size(radius * 2, radius * 2)),
                180f,
                180f,
                false,
            )
            cubicTo(tip.x + radius, head.y, tip.x + radius, head.y, tip.x, tip.y)
            close()
        }
    val fill = if (selected) palette.tertiaryContainer else palette.primary
    val detail = if (selected) palette.onTertiaryContainer else palette.onPrimary
    drawPath(marker, fill)
    drawPath(marker, detail, style = Stroke(1.5.dp.toPx()))
    drawCircle(detail, radius * 0.28f, head)
}

private suspend fun loadLandOutline(assets: AssetManager): Path =
    withContext(Dispatchers.IO) {
        val features =
            assets.open("ne_110m_land.geojson").bufferedReader().use {
                JSONObject(it.readText()).getJSONArray("features")
            }
        Path().apply {
            fillType = PathFillType.EvenOdd
            for (index in 0 until features.length()) {
                val rings =
                    features
                        .getJSONObject(index)
                        .getJSONObject("geometry")
                        .getJSONArray("coordinates")
                for (ringIndex in 0 until rings.length()) {
                    val ring = rings.getJSONArray(ringIndex)
                    for (vertex in 0 until ring.length()) {
                        val position = ring.getJSONArray(vertex)
                        val point =
                            PlacePin(position.getDouble(1), position.getDouble(0)).toMapPoint()
                        if (vertex == 0) moveTo(point.x, point.y) else lineTo(point.x, point.y)
                    }
                    close()
                }
            }
        }
    }
