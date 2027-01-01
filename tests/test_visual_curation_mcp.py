from __future__ import annotations

import asyncio
import base64
import importlib.util
import os
import sys
import tempfile
import unittest
from contextlib import closing
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from chromantis.app import siglip
from chromantis.app.service import ApplicationService
from chromantis.app.visual_curation import APPLY, LIST, MODEL, PREVIEW, STATS, VERSION, VisualCurationTools
from chromantis.app.visual_preview import PREVIEW_BYTES, SOURCE_BYTES, THUMBNAIL_EDGE, VisualPreview
from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import PathParser
from chromantis.search.service import SearchService
from chromantis.source import ArchiveScanner, LocalArchiveSource


ROOT = Path(__file__).resolve().parents[1]
SCOPE = "2021/Synthetic"
OTHER = "2022/Other"


@unittest.skipUnless(importlib.util.find_spec("PIL"), "install optional .[thumbnails]")
class VisualCurationTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.archive = self.root / "archive"
        self.first = self.archive / SCOPE / "private-first.jpg"
        self.second = self.archive / SCOPE / "private-second.jpg"
        self.other = self.archive / OTHER / "private-other.jpg"
        for path in (self.first, self.second, self.other):
            self.write_jpeg(path)
        self.database = self.root / "index.db"
        self.repository = Repository(str(self.database))
        self.repository.init_schema()
        self.scanner = ArchiveScanner(LocalArchiveSource(str(self.archive)), self.repository, PathParser())
        self.scanner.scan()

    @staticmethod
    def write_jpeg(path: Path, color: str = "teal") -> None:
        from PIL import Image

        path.parent.mkdir(parents=True, exist_ok=True)
        exif = Image.Exif()
        exif[274] = 6
        exif[315] = "private-exif-artist"
        with Image.new("RGB", (1100, 620), color) as image:
            image.save(path, exif=exif, comment=b"private-comment")

    def tools(self, albums=None, *, write: bool = True) -> VisualCurationTools:
        return VisualCurationTools(self.database, VisualPreview(self.archive), albums, allow_apply=write)

    @staticmethod
    def handles(tools: VisualCurationTools, **filters) -> list[str]:
        return [row["image"] for row in tools.call(LIST, filters)[0]["images"]]

    def test_scoped_pagination_and_revision_bound_resume(self) -> None:
        scoped = self.tools([SCOPE])
        first_page, image = scoped.call(LIST, {"limit": 1})
        self.assertIsNone(image)
        self.assertEqual(len(first_page["images"]), 1)
        self.assertEqual(set(first_page["images"][0]), {"image", "indexed_year"})
        first_handle = first_page["images"][0]["image"]
        cursor = first_page["next_after"]
        restarted = self.tools([SCOPE])
        self.assertEqual(len(self.handles(restarted, after=cursor)), 1)
        with self.assertRaisesRegex(ValueError, "recent page"):
            restarted.call(PREVIEW, {"image": first_handle})
        with self.assertRaisesRegex(ValueError, "scope"):
            self.tools().call(LIST, {"after": cursor})
        with self.assertRaisesRegex(ValueError, "scope"):
            scoped.call(LIST, {"after": cursor, "year": 2021})
        self.assertEqual(self.tools().call(STATS, {})[0]["counts"]["total"], 3)
        self.assertEqual(scoped.call(STATS, {})[0]["counts"]["total"], 2)
        self.scanner.scan(incremental=True)
        with self.assertRaisesRegex(ValueError, "library changed"):
            scoped.call(PREVIEW, {"image": first_handle})
        with self.assertRaisesRegex(ValueError, "no longer matches"):
            restarted.call(LIST, {"after": cursor})

    def test_safe_preview_limits_orientation_and_no_source_metadata(self) -> None:
        from PIL import Image

        tools = self.tools([SCOPE])
        first, second = self.handles(tools)
        result, preview = tools.call(PREVIEW, {"image": first})
        self.assertEqual(result, {"image": first, "state": "missing", "media_type": "image/jpeg"})
        self.assertLessEqual(len(preview), PREVIEW_BYTES)
        with Image.open(BytesIO(preview)) as image:
            self.assertEqual(image.format, "JPEG")
            self.assertEqual(image.mode, "RGB")
            self.assertEqual(image.height, THUMBNAIL_EDGE)
            self.assertLess(image.width, image.height)
            self.assertFalse(image.getexif())
            self.assertFalse({"comment", "icc_profile", "xmp", "exif"} & image.info.keys())
        self.assertNotIn(b"private", preview)
        outside = self.root / "outside.jpg"
        self.second.rename(outside)
        self.second.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "No bounded JPEG") as raised:
            tools.call(PREVIEW, {"image": second})
        self.assertNotIn(str(outside), str(raised.exception))

    def test_album_filter_and_local_tagger_provenance(self) -> None:
        scope = [OTHER, SCOPE]
        local = VisualCurationTools(
            self.database, VisualPreview(self.archive), scope, allow_apply=True, local_tagger=True,
        )
        self.assertEqual(local.call(STATS, {"album": "album-1"})[0]["counts"]["total"], 1)
        self.assertEqual(local.call(STATS, {"album": "album-2"})[0]["counts"]["total"], 2)
        with self.assertRaises(ValueError):
            local.call(LIST, {"album": "album-3"})
        page = local.call(LIST, {"album": "album-2", "limit": 1})[0]
        with self.assertRaises(ValueError):
            local.call(LIST, {"album": "album-1", "after": page["next_after"]})
        first = page["images"][0]["image"]
        local.call(PREVIEW, {"image": first})
        with self.assertRaises(ValueError):
            local.call(APPLY, {"entries": [{"image": first, "tags": ["desconocido"]}]})
        local.call(APPLY, {"entries": [{"image": first, "tags": ["perro"]}]})
        with closing(self.repository.connect()) as connection:
            row = connection.execute("SELECT model,version FROM image_enrichment").fetchone()
            self.assertEqual(tuple(row), (siglip.MODEL, siglip.VERSION))
        manual = self.tools(scope)
        self.assertEqual(manual.call(STATS, {})[0]["counts"]["described"], 1)
        remaining, = self.handles(manual, album="album-2")
        manual.call(PREVIEW, {"image": remaining})
        manual.call(APPLY, {"entries": [{"image": remaining, "defer_reason": "sensitive"}]})
        protected, = self.handles(local, album="album-2", state="deferred")
        local.call(PREVIEW, {"image": protected})
        with self.assertRaisesRegex(ValueError, "manual"):
            local.call(APPLY, {"entries": [{"image": protected, "tags": ["coche"]}]})

    def test_weak_visual_evidence_does_not_force_a_tag(self):
        labels = list(siglip.PROMPTS)
        logits = [-12.0] * (len(labels) + 2)
        scores = [0.20] * len(logits)
        logits[labels.index("playa")] = -3.0
        self.assertEqual(siglip.select_labels(logits, scores), [])
        scores[labels.index("playa")] = 0.30
        self.assertEqual(siglip.select_labels(logits, scores), ["playa"])
        self.assertEqual(siglip.select_labels(logits, scores, ["playa", "barco"]), ["playa", "barco"])

    def test_second_pass_needs_both_views_and_both_encoders(self):
        labels = list(siglip.PROMPTS)
        self.assertLessEqual(siglip.REVIEW_LABELS, siglip.VOCABULARY)
        scores = [[-12.0] * (len(labels) + 2) for _ in range(2)]
        cosines = [[0.15] * (len(labels) + 2) for _ in range(2)]
        for row in scores:
            row[labels.index("playa")] = -5.5
        for row in cosines:
            row[labels.index("playa")] = 0.26
        self.assertEqual(siglip.review_label(scores, cosines), ["playa"])
        cosines[1][labels.index("río")] = 0.27
        self.assertEqual(siglip.review_label(scores, cosines), [])
        for row in scores:
            row[-1] = -7.5
        for row in cosines:
            row[-1] = 0.22
        self.assertEqual(siglip.review_label(scores, cosines), ["al aire libre"])
        scores[0][labels.index("documento")] = -6
        self.assertEqual(siglip.review_label(scores, cosines), [])

    def test_follow_up_only_saves_untouched_automatic_ambiguity_and_keeps_provenance(self):
        baseline = VisualCurationTools(
            self.database, VisualPreview(self.archive), [SCOPE], allow_apply=True, local_tagger=True,
        )
        handles = self.handles(baseline)
        for handle in handles:
            baseline.call(PREVIEW, {"image": handle})
        baseline.call(APPLY, {"entries": [{"image": h, "defer_reason": "ambiguous"} for h in handles]})
        review = VisualCurationTools(
            self.database, VisualPreview(self.archive), [SCOPE], allow_apply=True,
            local_tagger=True, review_ambiguous=True,
        )
        filters = {"state": "deferred", "defer_reason": "ambiguous"}
        with self.assertRaises(ValueError):
            self.handles(review)
        first, second = self.handles(review, **filters)
        for handle in (first, second):
            review.call(PREVIEW, {"image": handle})
        for tags in (["persona"], ["río", "playa"]):
            with self.assertRaises(ValueError):
                review.call(APPLY, {"entries": [{"image": first, "tags": tags}]})
        # A family edit while inference is running supersedes this client's entire batch.
        with self.repository.write_transaction() as db:
            db.execute("INSERT INTO photo_manual_tags SELECT id,'viaje','manual' FROM images WHERE file_path=?",
                       (self.second.relative_to(self.archive).as_posix(),))
        entry = {"image": first, "tags": ["río"]}
        with self.assertRaises(ValueError):
            review.call(APPLY, {"entries": [entry, {"image": second, "tags": ["barco"]}]})
        self.assertEqual(len(self.handles(review, **filters)), 1)
        self.assertEqual(review.call(APPLY, {"entries": [entry]})[0]["saved"], 1)
        self.assertFalse(self.handles(review, **filters))
        self.assertEqual(baseline.call(STATS, {})[0]["counts"]["described"], 1)
        with self.repository.session() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM image_enrichment WHERE error='ambiguous'").fetchone()[0], 2)
        app = ApplicationService(self.repository, include_enrichment=True)
        self.assertEqual(app.visual_tags(limit=10, offset=0), [{"tag": "río", "count": 1}])
        tagged, = app.search_visual_images("rio", limit=1, offset=0)
        hit, = app.search_family_photos("ríos", limit=1, offset=0)
        self.assertEqual(tagged.path, hit.path)
        self.assertEqual(hit.path, self.first.relative_to(self.archive).as_posix())

    def test_phone_mpo_renders_only_the_primary_still_without_auxiliary_data(self) -> None:
        from PIL import Image

        with Image.new("RGB", (800, 600), "red") as primary, Image.new("RGB", (40, 30), "blue") as aux:
            primary.save(self.first, "MPO", save_all=True, append_images=[aux])
        self.scanner.scan(incremental=True)
        tools = self.tools([SCOPE])
        _, preview = tools.call(PREVIEW, {"image": self.handles(tools)[0]})
        with Image.open(BytesIO(preview)) as result:
            self.assertEqual((result.format, result.size), ("JPEG", (THUMBNAIL_EDGE, 360)))
            self.assertGreater(result.getpixel((0, 0))[0], 240)
            self.assertFalse(result.getexif())
            self.assertNotIn("mp", result.info)

    def test_jpeg_over_pixel_budget_requires_decoder_downsampling(self):
        from PIL import Image
        from chromantis.app.visual_preview import fits_preview

        with patch("chromantis.app.visual_preview.MAX_PIXELS", 200_000):
            with Image.open(self.first) as original:
                self.assertFalse(fits_preview(original, 480))  # Too short for a 2× downsample.
            with Image.open(self.first) as original:
                self.assertTrue(fits_preview(original, 240))
                self.assertEqual(original.size, (550, 310))
            with Image.new("RGB", (1100, 620)) as image:
                image.save(self.first, progressive=True)
            with Image.open(self.first) as original:
                self.assertFalse(fits_preview(original, 240))

    def test_corrupt_animated_and_oversized_sources_stay_out_of_results(self) -> None:
        from PIL import Image

        corrupt = self.archive / SCOPE / "corrupt.jpg"
        corrupt.write_bytes(b"synthetic invalid image")
        animated = self.archive / SCOPE / "moving.gif"
        with Image.new("RGB", (12, 12), "blue") as first, Image.new("RGB", (12, 12), "red") as second:
            first.save(animated, save_all=True, append_images=[second])
        oversized = self.archive / SCOPE / "oversized.jpg"
        with oversized.open("wb") as file:
            file.truncate(SOURCE_BYTES + 1)
        self.scanner.scan(incremental=True)
        tools = self.tools([SCOPE])
        self.assertEqual(
            tools.call(STATS, {})[0]["counts"],
            {"total": 5, "missing": 4, "deferred": 0, "described": 0, "ineligible": 1},
        )
        _, _, corrupt_handle, animated_handle = self.handles(tools)
        for handle in (corrupt_handle, animated_handle):
            with self.assertRaisesRegex(ValueError, "preview"):
                tools.call(PREVIEW, {"image": handle})
            with self.assertRaisesRegex(ValueError, "Inspect each photo"):
                tools.call(APPLY, {"entries": [{"image": handle, "tags": ["playa"]}]})

    def test_atomic_save_resume_coverage_and_search_preserve_other_metadata(self) -> None:
        with closing(self.repository.connect()) as connection, connection:
            connection.execute(
                "INSERT INTO photo_manual_tags SELECT id, 'manual', 'manual' FROM images WHERE file_path = ?",
                (self.first.relative_to(self.archive).as_posix(),),
            )
        candidate = self.repository.list_enrichment_candidates(str(self.archive), "other", "1", 1)[0]
        self.repository.save_image_enrichment(candidate, "other", "1", "Other caption", "Other OCR", ("other",))
        tools = self.tools([SCOPE])
        first, second = self.handles(tools)
        entry = {"image": first, "caption": "Un velero sobre el agua.", "tags": ["Velero", "mar abierto"]}
        deferred = {"image": second, "defer_reason": "ambiguous"}
        tools.call(PREVIEW, {"image": first})
        with self.assertRaisesRegex(ValueError, "Inspect each photo"):
            tools.call(APPLY, {"entries": [entry, deferred]})
        self.assertEqual(tools.call(STATS, {})[0]["counts"]["missing"], 2)
        tools.call(PREVIEW, {"image": second})
        for invalid in (
            entry | {"date": "2021"}, entry | {"caption": "Madrid 2021"}, entry | {"tags": ["mar", "Mar"]},
            deferred | {"caption": "Paisaje"},
        ):
            with self.assertRaises(ValueError):
                tools.call(APPLY, {"entries": [invalid]})
        self.assertEqual(tools.call(APPLY, {"entries": [entry, deferred]})[0], {"saved": 2, "unchanged": 0})
        self.assertEqual(tools.call(APPLY, {"entries": [entry, deferred]})[0], {"saved": 0, "unchanged": 2})
        with self.assertRaisesRegex(ValueError, "already exists"):
            tools.call(APPLY, {"entries": [entry | {"caption": "Un barco."}]})
        self.scanner.scan(incremental=True)
        resumed = self.tools([SCOPE])
        coverage = resumed.call(STATS, {})[0]
        self.assertEqual(coverage["counts"], {"total": 2, "missing": 0, "deferred": 1, "described": 1, "ineligible": 0})
        self.assertEqual(coverage["deferred_by_reason"]["ambiguous"], 1)
        self.assertEqual(self.handles(resumed), [])
        self.assertEqual(self.handles(resumed, state="deferred", defer_reason="sensitive"), [])
        (pending,) = self.handles(resumed, state="deferred", defer_reason="ambiguous")
        resumed.call(PREVIEW, {"image": pending})
        resumed.call(APPLY, {"entries": [{"image": pending, "tags": ["nubes"]}]})
        self.assertEqual(resumed.call(STATS, {})[0]["counts"]["described"], 2)
        with closing(self.repository.connect()) as connection:
            self.assertEqual(tuple(connection.execute("SELECT tag, origin FROM photo_manual_tags").fetchone()),
                             ("manual", "manual"))
            self.assertEqual(tuple(connection.execute(
                "SELECT caption, ocr_text FROM image_enrichment WHERE model = 'other'"
            ).fetchone()), ("Other caption", "Other OCR"))
            descriptions = connection.execute(
                "SELECT ocr_text, error FROM image_enrichment WHERE model = ? AND version = ?", (MODEL, VERSION),
            )
            self.assertEqual([tuple(row) for row in descriptions], [("", None), ("", None)])
        self.assertEqual(SearchService(self.repository).search_images("velero"), [])
        (found,) = SearchService(self.repository, include_enrichment=True).search_images("velero")
        self.assertIn("enrichment", found.reason)

    def test_source_change_after_inspection_prevents_batch_and_stale_search(self) -> None:
        tools = self.tools([SCOPE])
        first, second = self.handles(tools)
        for handle in (first, second):
            tools.call(PREVIEW, {"image": handle})
        entry = {"image": first, "tags": ["laguna"]}
        info = self.second.stat()
        substitute = self.root / "substitute.jpg"
        substitute.write_bytes(self.second.read_bytes())
        os.utime(substitute, ns=(info.st_atime_ns, info.st_mtime_ns))
        substitute.replace(self.second)
        with self.assertRaisesRegex(ValueError, "changed after inspection"):
            tools.call(APPLY, {"entries": [entry, {"image": second, "tags": ["montaña"]}]})
        self.assertEqual(tools.call(STATS, {})[0]["counts"]["missing"], 2)
        tools.call(APPLY, {"entries": [entry]})
        original_stamp = self.first.stat()
        original_photo = self.first.read_bytes()
        self.write_jpeg(self.first, "orange")
        self.scanner.scan(incremental=True)
        self.first.write_bytes(original_photo)
        os.utime(self.first, ns=(original_stamp.st_atime_ns, original_stamp.st_mtime_ns))
        self.scanner.scan(incremental=True)
        self.assertEqual(self.tools([SCOPE]).call(STATS, {})[0]["counts"]["missing"], 2)
        self.assertEqual(SearchService(self.repository, include_enrichment=True).search_images("laguna"), [])

    @unittest.skipUnless(importlib.util.find_spec("mcp"), "install optional .[mcp]")
    def test_real_stdio_exposes_jpeg_and_separate_write_opt_in(self) -> None:
        from mcp import Client, StdioServerParameters
        from mcp.types import ImageContent

        async def exercise() -> None:
            arguments = [
                str(ROOT / "scripts" / "folder_curation_mcp.py"), "--database", str(self.database), "serve",
                "--album", SCOPE, "--visual-root", str(self.archive), "--proposals", str(self.root / "proposals"),
            ]
            for enabled in (False, True):
                extra = ["--allow-visual-apply"] if enabled else ["--allow-apply"]
                params = StdioServerParameters(command=sys.executable, args=arguments + extra)
                async with Client(params, mode="legacy") as client:
                    names = {tool.name for tool in (await client.list_tools()).tools}
                    self.assertIn(PREVIEW, names)
                    self.assertEqual(APPLY in names, enabled)
                    self.assertEqual("apply_curation_proposals" in names, not enabled)
                    listed = await client.call_tool(LIST, {"limit": 1})
                    handle = listed.structured_content["images"][0]["image"]
                    result = await client.call_tool(PREVIEW, {"image": handle})
                    self.assertFalse(result.is_error, result.content)
                    self.assertEqual(result.structured_content["image"], handle)
                    (preview,) = [item for item in result.content if isinstance(item, ImageContent)]
                    self.assertEqual(preview.mime_type, "image/jpeg")
                    self.assertTrue(base64.b64decode(preview.data, validate=True).startswith(b"\xff\xd8"))
                    if enabled:
                        applied = await client.call_tool(APPLY, {"entries": [{"image": handle, "tags": ["barco"]}]})
                        self.assertEqual(applied.structured_content, {"saved": 1, "unchanged": 0})

        asyncio.run(asyncio.wait_for(exercise(), timeout=20))


if __name__ == "__main__":
    unittest.main()
