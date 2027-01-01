package org.chromantis.android

import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.unit.IntSize
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class PhotoZoomTest {
    @Test
    fun keepsThePinchFocusUnderTheMovingCentroid() {
        val zoom = PhotoZoomState()
        zoom.resize(IntSize(400, 400), IntSize(800, 800))

        zoom.transform(2f, Offset(260f, 160f), Offset(10f, -5f))

        assertEquals(2f, zoom.scale, 0f)
        assertEquals(Offset(-50f, 35f), zoom.pan)
    }

    @Test
    fun clampsPanToTheFittedImageAndClearsItAtFit() {
        val zoom = PhotoZoomState()
        zoom.resize(IntSize(400, 400), IntSize(800, 400))
        zoom.toggle()

        zoom.transform(1f, Offset(200f, 200f), Offset(900f, -900f))
        assertEquals(Offset(200f, 0f), zoom.pan)
        zoom.transform(.4f, Offset(300f, 100f), Offset(20f, 10f))
        assertFalse(zoom.isZoomed)
        assertEquals(Offset.Zero, zoom.pan)

        zoom.toggle()
        assertEquals(2f, zoom.scale, 0f)
        assertEquals(Offset.Zero, zoom.pan)
    }
}
