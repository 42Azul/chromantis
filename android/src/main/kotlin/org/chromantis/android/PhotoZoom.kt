package org.chromantis.android

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculateCentroid
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp

internal class PhotoZoomState {
    var scale by mutableFloatStateOf(1f)
        private set

    var pan by mutableStateOf(Offset.Zero)
        private set

    val isZoomed: Boolean
        get() = scale > 1f

    private var viewport = IntSize.Zero
    private var image = IntSize.Zero
    private val center: Offset
        get() = Offset(viewport.width / 2f, viewport.height / 2f)

    fun resize(viewport: IntSize, image: IntSize) {
        this.viewport = viewport
        this.image = image
        pan = bound(pan, scale)
    }

    fun reset() {
        scale = 1f
        pan = Offset.Zero
    }

    fun toggle(focus: Offset = center) {
        if (isZoomed) reset() else transform(2f, focus, Offset.Zero)
    }

    fun transform(magnification: Float, focus: Offset, movement: Offset) {
        val target = (scale * magnification).coerceIn(1f, 4f)
        if (target == 1f) {
            reset()
        } else {
            // Keep the image point under the previous centroid under the moving centroid.
            val anchor = focus - center
            pan = bound(anchor + (pan - anchor) * (target / scale) + movement, target)
            scale = target
        }
    }

    private fun bound(target: Offset, scale: Float): Offset {
        if (scale == 1f || image.width == 0 || image.height == 0) return Offset.Zero
        val fit =
            minOf(viewport.width.toFloat() / image.width, viewport.height.toFloat() / image.height)
        val dx = ((image.width * fit * scale - viewport.width) / 2f).coerceAtLeast(0f)
        val dy = ((image.height * fit * scale - viewport.height) / 2f).coerceAtLeast(0f)
        return Offset(
            if (dx == 0f) 0f else target.x.coerceIn(-dx, dx),
            if (dy == 0f) 0f else target.y.coerceIn(-dy, dy),
        )
    }
}

@Composable
internal fun PhotoZoomControl(zoom: PhotoZoomState, enabled: Boolean) {
    IconButton(enabled = enabled, onClick = { zoom.toggle() }) {
        Icon(
            painterResource(if (zoom.isZoomed) R.drawable.ic_fit else R.drawable.ic_zoom),
            stringResource(if (zoom.isZoomed) R.string.gallery_fit else R.string.gallery_zoom),
        )
    }
}

@Composable
internal fun ZoomablePhoto(bitmap: Bitmap, label: String, zoom: PhotoZoomState, active: Boolean) {
    val gesturesEnabled by rememberUpdatedState(active)
    val image = remember(bitmap) { bitmap.asImageBitmap() }
    Box(
        Modifier.fillMaxSize()
            .clipToBounds()
            .onSizeChanged { zoom.resize(it, IntSize(bitmap.width, bitmap.height)) }
            .pointerInput(bitmap, zoom) {
                var previousTap = Offset.Zero
                var previousTapTime: Long? = null
                val doubleTapDistance = 48.dp.toPx()
                awaitEachGesture {
                    val down = awaitFirstDown(requireUnconsumed = false)
                    if (!gesturesEnabled) {
                        previousTapTime = null
                        return@awaitEachGesture
                    }
                    var pinching = false
                    var dragged = false
                    do {
                        val event = awaitPointerEvent()
                        if (!gesturesEnabled || event.changes.any { it.isConsumed }) {
                            previousTapTime = null
                            break
                        }
                        if (event.changes.count { it.pressed } > 1) pinching = true
                        val primary = event.changes.firstOrNull { it.id == down.id }
                        if (
                            primary != null &&
                                (primary.position - down.position).getDistance() >
                                    viewConfiguration.touchSlop
                        ) {
                            dragged = true
                        }

                        // At fit, leave one-finger movement to the pager. Once a second
                        // finger joins, own the gesture until all fingers lift, even at fit.
                        if (pinching || (zoom.isZoomed && dragged)) {
                            val focus = event.calculateCentroid(useCurrent = false)
                            if (focus != Offset.Unspecified) {
                                zoom.transform(event.calculateZoom(), focus, event.calculatePan())
                            }
                            event.changes.forEach { it.consume() }
                        }

                        if (event.changes.none { it.pressed }) {
                            if (pinching && zoom.scale <= 1.04f) zoom.reset()
                            if (
                                primary != null &&
                                    !pinching &&
                                    !dragged &&
                                    primary.uptimeMillis - down.uptimeMillis <
                                        viewConfiguration.longPressTimeoutMillis
                            ) {
                                val time = previousTapTime
                                if (
                                    time != null &&
                                        primary.uptimeMillis - time in
                                            viewConfiguration
                                                .doubleTapMinTimeMillis..viewConfiguration
                                                    .doubleTapTimeoutMillis &&
                                        (primary.position - previousTap).getDistance() <=
                                            doubleTapDistance
                                ) {
                                    zoom.toggle(primary.position)
                                    previousTapTime = null
                                    primary.consume()
                                } else {
                                    previousTap = primary.position
                                    previousTapTime = primary.uptimeMillis
                                }
                            } else previousTapTime = null
                        }
                    } while (event.changes.any { it.pressed })
                }
            }
    ) {
        Image(
            image,
            label,
            Modifier.fillMaxSize().graphicsLayer {
                scaleX = zoom.scale
                scaleY = zoom.scale
                translationX = zoom.pan.x
                translationY = zoom.pan.y
            },
            contentScale = ContentScale.Fit,
        )
    }
}
