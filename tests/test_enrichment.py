from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from chromantis.app.enrichment import CommandImageEnricher, enrich_images
from chromantis.app.siglip import MODEL as SIGLIP_MODEL
from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import PathParser
from chromantis.search.service import SearchService
from chromantis.source import ArchiveScanner, LocalArchiveSource


class EnrichmentTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name) / "photos"
        self.path = "2021/city/photo.jpg"
        image = root / self.path
        image.parent.mkdir(parents=True)
        image.write_bytes(b"example-test-photo")
        self.source = LocalArchiveSource(str(root))
        self.repository = Repository(str(Path(temp.name) / "old.db"))
        self.repository.init_schema()
        # Install the new table on a database that already holds real index data.
        with self.repository.session() as connection:
            connection.execute("DROP TABLE image_enrichment")
        ArchiveScanner(self.source, self.repository, PathParser()).scan()
        self.repository.init_schema()

    @staticmethod
    def provider(code: str, version: str = "1") -> CommandImageEnricher:
        return CommandImageEnricher("test-model", version, (sys.executable, "-c", code), 2)

    def test_archive_enrichment_keeps_provenance_and_optional_search_signals(self) -> None:
        provider = self.provider("""
import json
import sys
assert sys.stdin.buffer.read() == b"example-test-photo"
json.dump({"caption": "A kite in town", "ocr_text": "PAPER LANTERNS", "object_tags": ["bicycle"]}, sys.stdout)
""")
        self.assertEqual(enrich_images(self.source, self.repository, provider, 10).enriched, 1)
        self.assertEqual(enrich_images(self.source, self.repository, provider, 10).enriched, 0)
        with self.repository.connect() as connection:
            row = connection.execute("SELECT * FROM image_enrichment").fetchone()
            self.assertEqual((row["model"], row["version"]), ("test-model", "1"))
            self.assertEqual(json.loads(row["object_tags_json"]), ["bicycle"])
        self.assertEqual(SearchService(self.repository).search_images("kite"), [])
        search = SearchService(self.repository, include_enrichment=True)
        for keyword in ("kite", "lanterns", "bicycle"):
            result, = search.search_images(f"2021 city {keyword}")
            self.assertEqual(result.path, self.path)
            self.assertIn(f'enrichment~"{keyword}"', result.reason)
        self.assertEqual(search.search_images("2020 kite"), [])
        candidate = self.repository.list_enrichment_candidates(self.source.source_root, "test-model", "2", 1)[0]
        with self.repository.session() as connection:
            connection.execute("UPDATE images SET file_size = file_size + 1")
        self.assertFalse(self.repository.save_image_enrichment(candidate, "test-model", "2", "kite", "", ()))
        self.assertEqual(search.search_images("kite"), [])
        self.assertEqual(len(self.repository.list_enrichment_candidates(self.source.source_root, "test-model", "1", 1)), 1)

    def test_failed_enrichment_can_be_retried(self) -> None:
        failed = self.provider("print('invalid JSON')")
        with self.assertLogs("chromantis.app.enrichment", level="WARNING"):
            summary = enrich_images(self.source, self.repository, failed, 1)
        self.assertEqual(summary.failed, 1)
        valid = self.provider("""print('{"caption":"kite","ocr_text":"","object_tags":[]}')""")
        self.assertEqual(enrich_images(self.source, self.repository, valid, 1).enriched, 1)

    def test_scan_clears_visual_rows_only_when_photo_identity_changes(self) -> None:
        image = Path(self.source.source_root) / self.path
        sibling = image.with_name("sibling.jpg")
        sibling.write_bytes(b"synthetic sibling")
        scanner = ArchiveScanner(self.source, self.repository, PathParser())
        scanner.scan()
        original = image.read_bytes()
        stamp = image.stat()
        candidates = {
            candidate.path: candidate for candidate in self.repository.list_enrichment_candidates(
                self.source.source_root, "test-model", "1", 2,
            )
        }
        first = candidates[self.path]
        second = candidates[sibling.relative_to(self.source.source_root).as_posix()]
        self.assertTrue(self.repository.save_image_enrichment(first, "test-model", "1", "kite", "", ()))
        self.assertTrue(self.repository.save_image_enrichment(first, "test-model", "2", "", "", (), "retry"))
        self.assertTrue(self.repository.save_image_enrichment(first, SIGLIP_MODEL, "1", "", "", ("mar",)))
        self.assertTrue(self.repository.save_image_enrichment(second, "test-model", "1", "beach", "", ()))
        person = self.repository.create_person("Synthetic Person")
        folder = image.parent.relative_to(self.source.source_root).as_posix()
        self.repository.link_person_to_folder(person.id, folder)
        with self.repository.session() as connection:
            connection.execute("INSERT INTO photo_manual_tags VALUES (?, 'picnic', 'manual')", (second.image_id,))

        def visual_rows():
            with closing(self.repository.connect()) as connection:
                return connection.execute(
                    "SELECT image_id, model, version FROM image_enrichment ORDER BY image_id, model, version"
                ).fetchall()

        original_rows = visual_rows()
        self.assertEqual(scanner.scan(incremental=True).summary.unchanged_images, 2)
        self.assertEqual(visual_rows(), original_rows)
        scanner.scan()  # A full scan runs the update even when the identity is unchanged.
        self.assertEqual(visual_rows(), original_rows)

        image.write_bytes(original + b"replacement")
        with patch.object(self.repository, "_replace_image_tags", side_effect=RuntimeError("test scan failure")):
            with self.assertRaisesRegex(RuntimeError, "test scan failure"):
                scanner.scan(incremental=True)
        self.assertEqual(visual_rows(), original_rows)

        scanner.scan(incremental=True)
        self.assertEqual([tuple(row) for row in visual_rows()], [(second.image_id, "test-model", "1")])
        self.assertEqual(self.repository.get_person_detail(person.id).folder_paths, (folder,))
        with closing(self.repository.connect()) as connection:
            self.assertEqual(
                [tuple(row) for row in connection.execute("SELECT image_id, tag FROM photo_manual_tags")],
                [(second.image_id, "picnic")],
            )

        image.write_bytes(original)
        os.utime(image, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        scanner.scan(incremental=True)
        self.assertFalse(self.repository.save_image_enrichment(first, "test-model", "1", "kite", "", ()))
        self.assertEqual(SearchService(self.repository, include_enrichment=True).search_images("kite"), [])

    def test_schema_upgrade_replaces_legacy_cleanup_and_preserves_rows_until_root_changes(self) -> None:
        with self.repository.session() as connection:
            connection.execute("DROP TRIGGER reset_image_enrichment")
            connection.execute("""
                CREATE TRIGGER reset_visual_curation
                AFTER UPDATE OF photo_identity ON images
                WHEN OLD.photo_identity IS NOT NEW.photo_identity
                BEGIN
                    DELETE FROM image_enrichment WHERE image_id = NEW.id
                        AND model IN ('chromantis-mcp-visual', 'Xenova/siglip-base-patch16-224');
                END
            """)
        candidate, = self.repository.list_enrichment_candidates(self.source.source_root, "test-model", "1", 1)
        self.assertTrue(self.repository.save_image_enrichment(candidate, "test-model", "1", "kite", "", ()))
        self.repository.init_schema()
        self.repository.init_schema()
        with closing(self.repository.connect()) as connection:
            self.assertEqual(connection.execute("SELECT caption FROM image_enrichment").fetchone()[0], "kite")
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'trigger' AND name = 'reset_visual_curation'"
            ).fetchone())
        archive = Path(self.source.source_root)
        moved = archive.rename(archive.with_name("moved"))
        ArchiveScanner(LocalArchiveSource(str(moved)), self.repository, PathParser()).scan(incremental=True)
        with closing(self.repository.connect()) as connection:
            self.assertIsNone(connection.execute("SELECT 1 FROM image_enrichment").fetchone())

    def test_enrichment_can_be_resumed_within_one_album(self) -> None:
        second = Path(self.source.source_root) / "2021/city/second.jpg"
        second.write_bytes(b"selected album")
        other = Path(self.source.source_root) / "2021/city_other/untouched.jpg"
        other.parent.mkdir()
        other.write_bytes(b"other album")
        ArchiveScanner(self.source, self.repository, PathParser()).scan()
        provider = self.provider("""print('{"caption":"","ocr_text":"kite","object_tags":[]}')""")
        with patch.object(self.source, "read_bytes", wraps=self.source.read_bytes) as read:
            self.assertEqual(enrich_images(self.source, self.repository, provider, 1, album="2021/city").enriched, 1)
            self.assertEqual(enrich_images(self.source, self.repository, provider, 1, album="2021/city").enriched, 1)
            self.assertEqual(enrich_images(self.source, self.repository, provider, 1, album="2021/city").enriched, 0)
            self.assertEqual({args[0] for args, _ in read.call_args_list}, {self.path, "2021/city/second.jpg"})
        pending = self.repository.list_enrichment_candidates(self.source.source_root, provider.model, provider.version, 1)
        self.assertEqual([candidate.path for candidate in pending], ["2021/city_other/untouched.jpg"])
