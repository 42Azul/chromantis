package org.chromantis.android

import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.isFinite
import androidx.compose.ui.unit.IntSize
import kotlin.math.asinh
import kotlin.math.min
import kotlin.math.tan

// Keep the projection in sync with android/tools/build_map.py. Both poles are finite.
internal fun PlacePin.mapPoint() =
    Offset(
        longitude.toFloat(),
        (-1.25 * Math.toDegrees(asinh(tan(Math.toRadians(latitude * .8))))).toFloat(),
    )

private val halfHeight = PlacePin(-90.0, 0.0).mapPoint().y
internal const val maxMapZoom = 4096f

private fun wrapped(degrees: Float): Float =
    when {
        degrees > 180f -> degrees - 360f
        degrees < -180f -> degrees + 360f
        else -> degrees
    }

internal data class MapCamera(val center: Offset = Offset.Zero, val zoom: Float = 1f)

internal class MapViewport(size: IntSize, margin: Float) {
    val midpoint = Offset(size.width / 2f, size.height / 2f)
    private val radius =
        Offset((midpoint.x - margin).coerceAtLeast(1f), (midpoint.y - margin).coerceAtLeast(1f))
    private val worldScale = min(radius.x / 180f, radius.y / halfHeight)

    fun scale(camera: MapCamera) = worldScale * camera.zoom

    fun screenPoint(point: Offset, camera: MapCamera): Offset {
        if (!point.isFinite || !camera.center.isFinite || !camera.zoom.isFinite()) return midpoint
        val delta = point - camera.center
        return midpoint + Offset(wrapped(delta.x), delta.y) * scale(camera)
    }

    fun bounded(center: Offset, zoom: Float): MapCamera {
        if (!center.isFinite || !zoom.isFinite() || zoom <= 1f) return MapCamera()
        val level = zoom.coerceAtMost(maxMapZoom)
        val limit = (halfHeight - radius.y / (worldScale * level)).coerceAtLeast(0f)
        return MapCamera(Offset(wrapped(center.x % 360f), center.y.coerceIn(-limit, limit)), level)
    }

    fun move(camera: MapCamera, pivot: Offset, pan: Offset, factor: Float): MapCamera {
        if (
            !factor.isFinite() ||
                factor <= 0f ||
                !pivot.isFinite ||
                !pan.isFinite ||
                !camera.center.isFinite ||
                !camera.zoom.isFinite()
        )
            return camera
        val level = (camera.zoom * factor).coerceIn(1f, maxMapZoom)
        val anchor = pivot - midpoint
        val next = camera.center + anchor / scale(camera) - (anchor + pan) / (worldScale * level)
        return bounded(next, level)
    }

    fun fit(points: List<Offset>, maximum: Float = 96f): MapCamera {
        val finite = points.filter { it.isFinite }
        if (finite.isEmpty() || !maximum.isFinite()) return MapCamera()
        // The complement of the largest gap also fits points on opposite sides of the date line.
        val xs = finite.map { it.x }.sorted()
        var left = xs.first()
        var gap = 360f - (xs.last() - left)
        for (i in 1 until xs.size) {
            val distance = xs[i] - xs[i - 1]
            if (distance > gap) {
                gap = distance
                left = xs[i]
            }
        }
        val width = (360f - gap).coerceAtLeast(0f)
        val top = finite.minOf { it.y }
        val bottom = finite.maxOf { it.y }
        val center = Offset(left + width / 2f, (top + bottom) / 2f)
        val fit = min(radius.x * 2f / width, radius.y * 2f / (bottom - top))
        return bounded(center, min(maximum, fit / worldScale))
    }
}

internal data class MapMarker(val tip: Offset, val places: List<RegisteredPlace>)

internal fun MapViewport.markers(
    places: List<RegisteredPlace>,
    camera: MapCamera,
    radius: Float,
    selectedId: Long,
): List<MapMarker> {
    val groups = mutableListOf<MapMarker>()
    for (place in places) {
        val point = place.pin?.mapPoint() ?: continue
        val tip = screenPoint(point, camera)
        if (
            tip.x !in -radius..(midpoint.x * 2f + radius) ||
                tip.y !in 0f..(midpoint.y * 2f + radius)
        )
            continue
        val index = groups.indexOfFirst { (it.tip - tip).getDistance() < radius }
        if (index < 0) groups += MapMarker(tip, listOf(place))
        else {
            val group = groups[index]
            val anchor =
                if (place.id == selectedId) tip
                else if (group.places.any { it.id == selectedId }) group.tip
                else group.tip + (tip - group.tip) / (group.places.size + 1f)
            groups[index] = MapMarker(anchor, group.places + place)
        }
    }
    return groups
}
