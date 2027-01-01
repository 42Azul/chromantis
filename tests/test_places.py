from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from chromantis.api.server import _dispatch
from chromantis.app import ApplicationService
from chromantis.app.folder_curation import FolderCuration
from chromantis.app.mcp_curation import FolderCurationTools
from chromantis.app.places import (
    create_place,
    link_album,
    list_album_places,
    list_places,
    parse_bbox,
    place_candidates,
    set_pin,
)
from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import PathParser
from chromantis.source import ArchiveScanner, LocalArchiveSource


FIRST = "2003(2)/2003-04-14_Cumple en Madrid"
SECOND = "2021/2021-08-18_Viaje a Madrid"
LEGACY = "2024/Paseo en Madrid"


class PlacesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        archive = self.root / "archive"
        for album in (FIRST, SECOND, LEGACY):
            folder = archive / album
            folder.mkdir(parents=True)
            (folder / "fixture.jpg").touch()
        self.repository = Repository(str(self.root / "index.db"))
        self.repository.init_schema()
        self.scanner = ArchiveScanner(LocalArchiveSource(str(archive)), self.repository, PathParser())
        self.scanner.scan()
        self.app = ApplicationService(self.repository, static_owner_chat_ids=(1,))

    def edit(self, album, changes):
        current = self.app.get_album_review(1, path=album)
        return self.app.edit_album_context(1, album, current["id"], current["context_revision"], changes)

    def request(self, path, *, token="Bearer fixture", family_secret=None):
        return _dispatch("GET", path, self.app, "fixture", (), token, None, family_secret=family_secret)

    def test_album_places_use_effective_metadata_and_page_exact_groups(self):
        self.assertEqual(list_album_places(self.repository), {"items": [], "next_offset": None})
        variant = "2024/Paseo por el centro"
        variant_folder = self.root / "archive" / variant
        variant_folder.mkdir()
        (variant_folder / "fixture.jpg").touch()
        (self.root / "archive" / FIRST / "extra.jpg").touch()
        self.scanner.scan(incremental=True)

        place = create_place(self.repository, "MÁDRID")
        create_place(self.repository, "Unused place")
        self.edit(FIRST, {"place": "Old label", "event_date": "2025-01-03"})
        link_album(self.repository, FIRST, place)
        link_album(self.repository, SECOND, place)
        self.edit(LEGACY, {"place": "MÁDRID"})
        self.edit(variant, {"place": "madrid"})
        self.root.joinpath("archive").rename(self.root / "disconnected")

        self.assertEqual(list_album_places(self.repository, name="mAdRiD", limit=1), {
            "items": [{
                "name": "MÁDRID", "place_id": place, "album_count": 2, "photo_count": 3,
                "cover_path": FIRST, "first_year": 2021, "last_year": 2025,
            }],
            "next_offset": 1,
        })
        self.assertEqual(list_album_places(self.repository, name="ÁDR", offset=1), {
            "items": [
                {"name": "MÁDRID", "place_id": None, "album_count": 1, "photo_count": 1,
                 "cover_path": LEGACY, "first_year": 2024, "last_year": 2024},
                {"name": "madrid", "place_id": None, "album_count": 1, "photo_count": 1,
                 "cover_path": variant, "first_year": 2024, "last_year": 2024},
            ],
            "next_offset": None,
        })
        for filters in ({"offset": 3}, {"name": "Unused"}, {"name": "Old label"}):
            self.assertEqual(list_album_places(self.repository, **filters), {"items": [], "next_offset": None})
        for filters in ({"name": "a" * 121}, {"limit": 0}, {"limit": 51}, {"offset": -1}, {"offset": 2**63}):
            with self.subTest(filters=filters), self.assertRaises(ValueError):
                list_album_places(self.repository, **filters)

    def test_map_lookup_and_album_search_share_a_place_id_without_migrating_ambiguous_text(self):
        place = create_place(self.repository, "Madrid", 40.4168, -3.7038)
        other = create_place(self.repository, "Madrid, Iowa", 41.8775, -93.8233)
        unpinned = create_place(self.repository, "Valencia")
        link_album(self.repository, FIRST, place)
        link_album(self.repository, SECOND, place)
        self.edit(LEGACY, {"place": "Madrid"})
        first = self.edit(FIRST, {"note": "Fixture", "place": "Madrid"})
        self.assertEqual(first["place_id"], place)
        self.scanner.scan(incremental=True)
        self.assertEqual(self.app.get_album_review(1, path=FIRST)["place_id"], place)

        route = "/api/v1/places?bbox=-5,39,-2,42"
        self.assertEqual(self.request(route, token=None)[0], 401)
        directory = "/api/v1/album-places?name=madrid"
        self.assertEqual(self.request(directory, token=None)[0], 401)
        code = self.app.family_access.invite("Synthetic")[1]
        code_secret = self.app.family_access.redeem(code)
        self.assertIsNotNone(code_secret)
        status, places = self.request(directory, token=None, family_secret=code_secret)
        self.assertEqual((status, [item["album_count"] for item in places["items"]]), (200, [1, 2]))
        self.assertTrue(all("latitude" not in item for item in places["items"]))
        status, labelled = self.request("/api/v1/folders?place_label=Madrid", token=None, family_secret=code_secret)
        self.assertEqual((status, labelled["place_label"], [i["path"] for i in labelled["items"]]),
                         (200, "Madrid", [LEGACY]))
        self.assertEqual(self.request("/api/v1/folders?place_label=madrid")[1]["items"], [])
        for invalid in (directory + "&name=Madrid", "/api/v1/folders?place_label=",
                        f"/api/v1/folders?place_label=Madrid&place_id={place}"):
            self.assertEqual(self.request(invalid)[0], 400)
        status, pins = self.request(route, token=None, family_secret=code_secret)
        self.assertEqual(status, 200)
        self.assertEqual(pins["items"], [{
            "id": place, "name": "Madrid", "latitude": 40.4168, "longitude": -3.7038, "album_count": 2,
        }])
        self.assertEqual(self.request("/api/v1/places?bbox=")[0], 400)
        self.assertEqual(self.request("/api/v1/places?bbox=0,91,1,92")[0], 400)
        self.assertEqual(self.request("/api/v1/places?limit=101")[0], 400)
        with self.app.owner_album_shares(1, write=True) as shares:
            _, share_secret = shares.create(FIRST, 1)
        status, shared = _dispatch("GET", "/api/v1/shared", self.app, "fixture", (), None, None,
                                   share_secret=share_secret)
        self.assertEqual(status, 200)
        self.assertEqual(shared["item"]["place"], "Madrid")
        self.assertNotIn("latitude", shared["item"])
        self.assertNotIn("place_id", shared["item"])

        status, albums = self.request(f"/api/v1/folders?place_id={place}")
        self.assertEqual(status, 200)
        self.assertEqual(albums["place_id"], place)
        self.assertEqual({item["path"] for item in albums["items"]}, {FIRST, SECOND})
        self.assertEqual(self.request(f"/api/v1/folders?place_id={other}")[1]["items"], [])
        text = self.request("/api/v1/folders?place=Madrid")[1]["items"]
        self.assertEqual({item["path"] for item in text}, {FIRST, SECOND, LEGACY})
        first_page = list_places(self.repository, limit=2)
        self.assertEqual(first_page["next_after"], other)
        self.assertEqual(list_places(self.repository, after=other)["items"][0]["id"], unpinned)
        self.assertEqual(list_places(self.repository, bbox=parse_bbox("170,-60,-170,60"))["items"], [])
        set_pin(self.repository, place, None, None)
        self.assertEqual(self.request(route)[1]["items"], [])
        self.assertEqual(self.request(f"/api/v1/folders?place_id={place}")[1]["items"], albums["items"])

    def test_mcp_can_convert_an_explicit_label_to_a_place_link_but_cannot_set_coordinates(self):
        place = create_place(self.repository, "Madrid", 40.4168, -3.7038)
        other = create_place(self.repository, "Barcelona")
        self.edit(FIRST, {"place": "Madrid"})
        self.root.joinpath("archive").rename(self.root / "disconnected")
        tools = FolderCurationTools(
            FolderCuration(self.repository.sqlite_path), None, self.root / "proposals", allow_apply=True,
        )
        rows = tools.call("list_curation_albums", {"year": 2003, "unlinked_place": True})["albums"]
        handle = rows[0]["album"]
        self.assertTrue(rows[0]["has_place"])
        snapshot = tools.call("inspect_curation_album", {"album": handle})
        self.assertEqual(snapshot["place_candidates"], [{"id": place, "name": "Madrid", "evidence": "Madrid"}])
        args = {"album": handle, "version": snapshot["version"]}
        for changes, message in (({"place_id": other}, "named in the folder"),
                                 ({"place_id": place, "latitude": 0}, "Unsupported")):
            with self.assertRaisesRegex(ValueError, message):
                tools.call("propose_curation_album", args | {"changes": changes})
        pending = tools.call("propose_curation_album", args | {"changes": {"place_id": place}})
        self.assertEqual(pending["proposal"]["place_link"]["id"], place)
        tools.call("apply_curation_proposals", {"proposals": [pending["proposal_file"]]})
        self.assertEqual(tools.call("list_curation_albums", {"year": 2003, "unlinked_place": True})["albums"], [])
        self.assertEqual(self.app.get_album_review(1, path=FIRST)["place_id"], place)
        self.assertIsNone(self.edit(FIRST, {"place": "La casa del pueblo"})["place_id"])

    def test_upgrade_existing_text_place_stays_searchable_and_unlinked(self):
        self.edit(LEGACY, {"place": "Madrid", "note": "Keep this"})
        with self.repository.write_transaction() as connection:
            connection.execute("DROP VIEW album_metadata")
            connection.execute("ALTER TABLE album_context RENAME TO saved_context")
            connection.execute(
                """CREATE TABLE album_context (
                       folder_id INTEGER PRIMARY KEY REFERENCES folders(id) ON DELETE CASCADE,
                       title TEXT, event_date TEXT, note TEXT, aliases_json TEXT NOT NULL,
                       revision INTEGER NOT NULL, place TEXT)"""
            )
            connection.execute(
                """INSERT INTO album_context
                   SELECT folder_id, title, event_date, note, aliases_json, revision, place FROM saved_context"""
            )
            connection.execute("DROP TABLE saved_context")
            connection.execute("DROP TABLE places")
            connection.execute(
                """CREATE VIEW album_metadata AS SELECT f.id, f.folder_path, c.place
                   FROM folders f LEFT JOIN album_context c ON f.id = c.folder_id"""
            )
        self.repository.init_schema()
        self.repository.init_schema()
        item = self.app.get_album_review(1, path=LEGACY)
        self.assertEqual((item["place"], item["note"], item["place_id"]), ("Madrid", "Keep this", None))
        self.assertEqual([album.path for album in self.app.search_folders("", place="Madrid")], [LEGACY])
        self.assertEqual(list_places(self.repository)["items"], [])

    def test_bad_pins_and_duplicate_names_are_rejected(self):
        for coordinates in ((1, None), (float("nan"), 0), (91, 0), (0, -181)):
            with self.subTest(coordinates=coordinates), self.assertRaises(ValueError):
                create_place(self.repository, "Madrid", *coordinates)
        create_place(self.repository, "Cabo de Pálos")
        with self.assertRaisesRegex(ValueError, "already exists"):
            create_place(self.repository, "cabo-de-palos")
        create_place(self.repository, "Madrid")
        iowa = create_place(self.repository, "Madrid, Iowa")
        with self.repository.session() as connection:
            self.assertEqual([candidate["id"] for candidate in place_candidates(
                connection, "Viaje a Madrid, Iowa"
            )], [iowa])
