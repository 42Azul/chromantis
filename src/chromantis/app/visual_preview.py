"""Bounded, uncached JPEG previews for visual curation and guest viewing."""

from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from stat import S_ISREG

from chromantis.source.adapters import LocalArchiveSource


# Match the existing thumbnail bounds, with an additional cap on the MCP payload.
SOURCE_BYTES = 32 * 1024 * 1024
MAX_PIXELS = 30_000_000
MAX_JPEG_PIXELS = 60_000_000
THUMBNAIL_EDGE = 480
PREVIEW_BYTES = 192 * 1024
FileStamp = tuple[int, int, int, int, int]


class PreviewUnavailable(ValueError):
    pass


def fits_preview(image, edge: int) -> bool:
    """Request a reduced baseline JPEG from the decoder before allocating pixel storage."""
    pixels = image.width * image.height
    if pixels <= MAX_PIXELS:
        return True
    if (image.format != "JPEG" or pixels > MAX_JPEG_PIXELS or image.mode != "RGB"
            or image.info.get("progressive") or image.info.get("progression")):
        return False
    # draft() is a hint. Only proceed if libjpeg actually selected a smaller raster.
    image.draft("RGB", (edge, edge))
    return image.width * image.height <= MAX_PIXELS


class VisualPreview:
    def __init__(self, root: Path):
        if not root.is_absolute() or not root.is_dir():
            raise ValueError("Choose an existing absolute local archive directory for visual curation.")
        try:
            from PIL import Image, ImageOps
        except ImportError:
            raise ValueError("Install '.[thumbnails]' to enable visual curation.") from None
        self.source = LocalArchiveSource(str(root))
        self.image = Image
        self.image_ops = ImageOps

    @contextmanager
    def _open(self, path: str):
        root = self.source.root_path
        # Reuse archive path normalization and confinement. Reject even in-root symlinks.
        absolute = self.source._absolute_path(path)
        if absolute != root / path:
            raise ValueError("The indexed path was redirected.")
        parts = absolute.relative_to(root).parts
        directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            # Resolve relative to opened directories so a concurrent symlink swap cannot redirect the read.
            for part in parts[:-1]:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
                os.close(directory)
                directory = child
            descriptor = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
            with os.fdopen(descriptor, "rb") as source:
                yield source
        finally:
            os.close(directory)

    @staticmethod
    def _stamp(source, size: int, modified_at: str) -> FileStamp:
        info = os.fstat(source.fileno())
        if (not S_ISREG(info.st_mode) or info.st_size != size or size > SOURCE_BYTES
                or datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat() != modified_at):
            raise PreviewUnavailable("The source image changed or is unavailable; check the archive and reindex.")
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns

    def stamp(self, path: str, size: int, modified_at: str) -> FileStamp:
        try:
            with self._open(path) as source:
                return self._stamp(source, size, modified_at)
        except (OSError, ValueError, RuntimeError):
            raise PreviewUnavailable("The source image is unavailable or changed; check the archive and reindex.") from None

    def render(self, path: str, size: int, modified_at: str, *, large: bool = False) -> tuple[bytes, FileStamp]:
        try:
            with self._open(path) as source:
                stamp = self._stamp(source, size, modified_at)
                content = source.read(SOURCE_BYTES + 1)
                if len(content) != size or self._stamp(source, size, modified_at) != stamp:
                    raise PreviewUnavailable("The source image changed during inspection.")
            with self.image.open(BytesIO(content), formats=("JPEG", "PNG", "GIF", "WEBP")) as image:
                # Some phones pair a still JPEG with a gain map or depth image.
                # Pillow flags the MPO pair as animated. Decode only the primary
                # still, never the auxiliary image, with the same size limits.
                primary_still = image.format == "MPO" and image.n_frames == 2 and image.tell() == 0
                edge = 1920 if large else THUMBNAIL_EDGE
                if not fits_preview(image, edge) or (
                    getattr(image, "is_animated", False) and not primary_still
                ):
                    raise PreviewUnavailable("The image exceeds the preview limits or is animated.")
                # Let libjpeg reduce the source before decoding a small preview.
                image.thumbnail((edge, edge), reducing_gap=2.0 if large else 1.1)
                upright = self.image_ops.exif_transpose(image).convert("RGB")
                upright.info.clear()
                out = BytesIO()
                upright.save(out, "JPEG", quality=86 if large else 72, optimize=True)
                preview = out.getvalue()
            if len(preview) > (3 * 1024 * 1024 if large else PREVIEW_BYTES):
                raise PreviewUnavailable("The JPEG exceeds the preview byte limit.")
            return preview, stamp
        except PreviewUnavailable:
            raise
        except (self.image.DecompressionBombError, self.image.DecompressionBombWarning,
                OSError, SyntaxError, ValueError, RuntimeError):
            raise PreviewUnavailable("No bounded JPEG preview is available for this image.") from None
