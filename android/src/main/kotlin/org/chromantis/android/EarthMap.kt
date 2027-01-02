package org.chromantis.android

import android.graphics.Paint
import androidx.compose.material3.ColorScheme
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.nio.ByteBuffer
import kotlin.math.round

private data class City(val point: Offset, val zoom: Float, val label: String)

private data class MapTile(
    val layer: Int,
    val size: Int,
    val x: Int,
    val y: Int,
    val start: Int,
    val end: Int,
)

/** Only the visible sections of the bundled map are expanded into drawing commands. */
internal class EarthMap(bytes: ByteArray) {
    private val source = ByteBuffer.wrap(bytes).asReadOnlyBuffer()
    private val cities: List<City>
    private val tiles = mutableListOf<MapTile>()

    init {
        require(source.int == 0x4e453031) // NE01, see tools/build_map.py
        cities =
            List(source.short.toInt()) {
                val location = Offset(source.float, source.float)
                val zoom = source.float
                val name = ByteArray(source.get().toInt())
                source.get(name)
                City(location, zoom, name.decodeToString())
            }
        while (source.hasRemaining()) {
            val layer = source.get().toInt()
            val size = source.get().toInt()
            val x = source.short.toInt()
            val y = source.short.toInt()
            val length = source.int
            require(layer in 0..5 && (size == 5 || size == 30) && length in 1..source.remaining())
            val start = source.position()
            tiles += MapTile(layer, size, x, y, start, start + length)
            source.position(start + length)
        }
    }

    fun draw(
        scope: DrawScope,
        view: MapViewport,
        camera: MapCamera,
        palette: ColorScheme,
        markers: List<MapMarker>,
        selectedId: Long,
    ) =
        with(scope) {
            val dark = palette.surface.luminance() < 0.5f
            val water = if (dark) Color(0xFF142E39) else Color(0xFFBDDFE8)
            val land = if (dark) Color(0xFF31493E) else Color(0xFFE7EAD9)
            val river = if (dark) Color(0xFF6494A8) else Color(0xFF83B7CB)
            val boundary = lerp(land, palette.onSurface, 0.54f)
            val road = if (dark) Color(0xFF8F795F) else Color(0xFFD8B692)
            drawRect(water)
            val scale = view.scale(camera)
            val fine = camera.zoom >= 10f
            val data = source.duplicate()
            val path = Path().apply { fillType = PathFillType.EvenOdd }
            val padX = 8.dp.toPx()
            val padY = 8.dp.toPx()
            var coordinates = FloatArray(512)
            var current = -1
            fun paintLayer() {
                when (current) {
                    0 -> drawPath(path, land)
                    1 -> drawPath(path, water)
                    2 -> drawPath(path, river, style = Stroke(1.dp.toPx()))
                    3 -> drawPath(path, road, style = Stroke(1.3.dp.toPx()))
                    4 -> drawPath(path, boundary.copy(alpha = .55f), style = Stroke(.65.dp.toPx()))
                    5 -> drawPath(path, boundary, style = Stroke(1.15.dp.toPx()))
                }
                path.rewind()
            }
            for (tile in tiles) {
                if ((tile.size == 5) != fine || (tile.layer == 3 && camera.zoom < 48f)) continue
                if (tile.layer == 4 && camera.zoom < 16f) continue
                val extent = tile.size * scale
                val top = view.midpoint.y + (tile.y - camera.center.y) * scale
                if (top > size.height || top + extent < 0f) continue
                val dx = tile.x - camera.center.x
                val base = round((dx + tile.size / 2f) / 360f).toInt()
                val step = extent / 60000f
                // At low zoom both wrapped copies of the world can intersect the viewport.
                for (wrap in base - 1..base + 1) {
                    val left = view.midpoint.x + (dx - wrap * 360f) * scale
                    if (left > size.width || left + extent < 0f) continue
                    if (current != tile.layer) {
                        paintLayer()
                        current = tile.layer
                    }
                    // Draw in screen pixels so a close zoom never scales a world-sized layer.
                    data.position(tile.start)
                    while (data.position() < tile.end) {
                        val points = data.char.code
                        if (points < 2 || points * 4 > data.remaining()) break
                        val needed = points * 2
                        if (coordinates.size < needed) coordinates = FloatArray(needed)
                        var minX = Float.MAX_VALUE
                        var maxX = -Float.MAX_VALUE
                        var minY = Float.MAX_VALUE
                        var maxY = -Float.MAX_VALUE
                        for (i in 0 until points) {
                            val x = data.char.code.toFloat()
                            val y = data.char.code.toFloat()
                            coordinates[i * 2] = x
                            coordinates[i * 2 + 1] = y
                            if (x < minX) minX = x
                            if (x > maxX) maxX = x
                            if (y < minY) minY = y
                            if (y > maxY) maxY = y
                        }
                        if (
                            left + maxX * step < -padX ||
                                left + minX * step > size.width + padX ||
                                top + maxY * step < -padY ||
                                top + minY * step > size.height + padY
                        )
                            continue
                        path.moveTo(left + coordinates[0] * step, top + coordinates[1] * step)
                        for (i in 1 until points) {
                            path.lineTo(
                                left + coordinates[i * 2] * step,
                                top + coordinates[i * 2 + 1] * step,
                            )
                        }
                        if (current < 2) path.close()
                    }
                }
            }
            paintLayer()
            val occupied =
                markers.mapTo(mutableListOf()) {
                    Rect(it.tip - Offset(0f, 10.dp.toPx()), 17.dp.toPx())
                }
            val pen = Paint(Paint.ANTI_ALIAS_FLAG)
            fun label(text: String, point: Offset, pin: Boolean): Boolean {
                pen.textSize = (if (pin) 13.sp else 11.sp).toPx()
                pen.isFakeBoldText = pin
                val width = pen.measureText(text)
                val height = pen.textSize
                val gap = 4.dp.toPx()
                val area =
                    Rect(point.x, point.y - height / 2f, point.x + width, point.y + height / 2f)
                if (
                    area.left < gap ||
                        area.right > size.width - gap ||
                        area.top < gap ||
                        area.bottom > size.height - gap ||
                        occupied.any { it.overlaps(area.inflate(gap)) }
                )
                    return false
                occupied += area
                val baseline = point.y - (pen.ascent() + pen.descent()) / 2f
                pen.style = Paint.Style.STROKE
                pen.strokeJoin = Paint.Join.ROUND
                pen.strokeWidth = 3.dp.toPx()
                pen.color = land.toArgb()
                drawContext.canvas.nativeCanvas.drawText(text, point.x, baseline, pen)
                pen.style = Paint.Style.FILL
                pen.color =
                    if (pin) palette.onSurface.toArgb()
                    else lerp(land, palette.onSurface, .77f).toArgb()
                drawContext.canvas.nativeCanvas.drawText(text, point.x, baseline, pen)
                return true
            }
            for (marker in markers.sortedByDescending { it.places.first().id == selectedId }) {
                val place = marker.places.singleOrNull() ?: continue
                val right = marker.tip + Offset(23.dp.toPx(), -10.dp.toPx())
                if (!label(place.name, right, true)) {
                    label(
                        place.name,
                        right - Offset(46.dp.toPx() + pen.measureText(place.name), 0f),
                        true,
                    )
                }
            }
            if (camera.zoom >= 3f) {
                for (city in cities) {
                    if (city.zoom > camera.zoom) break
                    val point = view.screenPoint(city.point, camera)
                    if (point.x !in 0f..size.width || point.y !in 0f..size.height) continue
                    if (markers.any { (it.tip - point).getDistance() < 32.dp.toPx() }) continue
                    if (label(city.label, point + Offset(5.dp.toPx(), 0f), false))
                        drawCircle(boundary, 2.dp.toPx(), point)
                }
            }
        }
}
