package org.chromantis.android

import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.unit.IntSize
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class MapViewportTest {
    private val view = MapViewport(IntSize(400, 640), 34f)

    @Test
    fun pinTracksMovingFingersAcrossFrames() {
        val point = PlacePin(41.28, 1.5).mapPoint()
        var camera = MapCamera(PlacePin(40.0, 0.0).mapPoint(), 24f)
        val pan = Offset(-4f, 3f)
        repeat(8) {
            val pivot = view.screenPoint(point, camera)
            camera = view.move(camera, pivot, pan, 1.12f)
            assertTrue((view.screenPoint(point, camera) - pivot - pan).getDistance() < .02f)
        }
    }

    @Test
    fun zoomStopsAtTheWorldAndAtTheDetailLimit() {
        val close = view.move(MapCamera(), view.midpoint, Offset.Zero, 10000f)
        assertEquals(maxMapZoom, close.zoom, 0f)
        assertEquals(MapCamera(), view.move(close, Offset.Zero, Offset.Zero, .0001f))
        assertEquals(close, view.move(close, view.midpoint, Offset.Zero, Float.NaN))
        assertEquals(close, view.move(close, Offset.Unspecified, Offset.Zero, 1f))
        assertEquals(close, view.move(close, view.midpoint, Offset(Float.NaN, 0f), 1f))
        assertEquals(close, view.move(close, view.midpoint, Offset.Zero, Float.POSITIVE_INFINITY))
        assertEquals(MapCamera(), view.bounded(Offset(Float.NaN, 0f), 4f))
        assertEquals(MapCamera(), view.bounded(Offset.Zero, Float.NaN))
        assertEquals(MapCamera(zoom = 1f), view.move(MapCamera(), view.midpoint, Offset.Zero, 1f))
    }

    @Test
    fun fitsDateLineAndSeparatesNearbyPins() {
        val points = listOf(PlacePin(0.0, 179.0), PlacePin(0.0, -179.0)).map { it.mapPoint() }
        val fit = view.fit(points)
        assertTrue(fit.zoom > 50f)
        for (point in points) assertTrue(view.screenPoint(point, fit).x in 30f..370f)
        val places =
            listOf(
                RegisteredPlace(1, "Uno", PlacePin(1.0, 1.0), 2),
                RegisteredPlace(2, "Dos", PlacePin(1.0, 1.05), 1),
            )
        val all = view.markers(places, MapCamera(), 34f, 0)
        assertEquals(2, all.single().places.size)
        val near = view.fit(places.map { it.pin!!.mapPoint() }, maxMapZoom)
        assertEquals(2, view.markers(places, near, 34f, 0).size)
        assertEquals(MapCamera(), view.fit(emptyList()))
    }
}
