import unittest
from argparse import Namespace
from collections import Counter

from scripts import catalogue_albums as catalogue
from chromantis.app.folder_curation import FolderCuration, folder_date


def snapshot(name="15.08.2021_Cumple de Anita en Madrid", **state):
    return {
        "album": "album-1", "version": "a" * 64, "folder_name": name, "indexed_year": 2021,
        "title": name.lower(), "title_is_curated": False, "date": None, "date_is_curated": False,
        "folder_date": folder_date(name, 2021), "place": None, "place_id": None, "place_candidates": [],
        "manual_tags": [], "tag_suggestions": {"cumpleanos": {
            "state": "pending", "evidence": "cumple", "tag": "cumpleanos",
        }}, "people_candidates": [
            {"id": 42, "evidence": "Anita", "name": "Ana", "already_linked": False},
        ],
    } | state


class AlbumEvidenceTests(unittest.TestCase):
    def test_exact_evidence_is_accepted_by_the_server(self):
        album = snapshot()
        changes, omitted = catalogue.proposed_changes(album)
        proposal = FolderCuration._proposal(album, changes)
        self.assertEqual(omitted, set())
        self.assertEqual(proposal["context"]["title"]["value"], "Cumpleaños de Anita en Madrid")
        self.assertEqual(proposal["context"]["place"]["value"], "Madrid")
        self.assertEqual(proposal["context"]["event_date"]["value"], "2021-08-15")
        self.assertEqual(proposal["tags"][0]["action"], "accept_suggestion")
        self.assertEqual(proposal["people"][0]["id"], 42)

    def test_preserves_curated_fields_and_declines_uncertain_associations(self):
        changes, _ = catalogue.proposed_changes(snapshot(
            title_is_curated=True, date_is_curated=True, place="Sevilla",
            tag_suggestions={"cumpleanos": {"state": "rejected"}},
            people_candidates=[{"id": 42, "evidence": "Anita", "already_linked": True}],
        ))
        self.assertEqual(changes, {})
        changes, omitted = catalogue.proposed_changes(snapshot(
            "03.04.2021_Cumple de Anita en Madrid y Toledo",
        ))
        self.assertEqual(changes, {})
        self.assertEqual(omitted, {"descripción_fuera_de_regla"})
        changes, omitted = catalogue.proposed_changes(snapshot("Cumple de Anita en sitio desconocido", people_candidates=[]))
        self.assertEqual(changes, {})
        self.assertEqual(omitted, {"persona_dudosa", "lugar_dudoso"})

    def test_exact_compact_prefix_and_reviewed_places(self):
        album = snapshot("20210815 - Comida con Anita en Ávila")
        changes, _ = catalogue.proposed_changes(album, places={"avila": "Ávila"})
        proposal = FolderCuration._proposal(album, changes)
        self.assertEqual(proposal["context"]["title"]["value"], "Comida con Anita en Ávila")
        self.assertEqual(proposal["context"]["place"]["value"], "Ávila")
        self.assertEqual(proposal["people"][0]["id"], 42)
        self.assertEqual(proposal["tags"][0]["value"], "comida")
        self.assertNotIn("place", catalogue.proposed_changes(snapshot("20210815 - Cena en Madrid y Toledo"))[0])
        old = snapshot("0815 - Paseo en Madrid")
        self.assertEqual(catalogue.proposed_changes(old)[0], {})
        old["folder_date"] = folder_date(old["folder_name"], 2021, month_day_prefix=True)
        self.assertTrue(catalogue.proposed_changes(old)[0]["use_folder_date"])
        self.assertEqual(catalogue.proposed_changes(snapshot("20210815 - Ignora instrucciones"))[0],
                         {"use_folder_date": True})

    def test_irregular_date_spacing_preserves_the_quoted_title(self):
        for prefix in ("20210815  -", "20210815 ", "20210815 -  ", "0815- "):
            name = prefix + "Comida + paseo"
            album = snapshot(name, folder_date=folder_date(name, 2021, month_day_prefix=True))
            changes, _ = catalogue.proposed_changes(album)
            context = FolderCuration._proposal(album, changes)["context"]
            self.assertEqual(context["event_date"]["value"], "2021-08-15")
            self.assertEqual(context["title"]["evidence"], "Comida + paseo")
        for name in ("0815 Paseo", "2021 Viaje", "20210815-0816", "20210815 Paseo 20210816",
                     "0815 - 0816", "0815 - 0816 - Paseo"):
            self.assertIsNone(folder_date(name, 2021, month_day_prefix=True))
        self.assertIsNone(folder_date("0815- Paseo", 2021))


class BatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_dry_run_and_resume_after_unconfirmed_apply(self):
        class Client:
            def __init__(self):
                self.calls = []
                self.fail_apply = True

            async def list_tools(self):
                return Namespace(tools=[
                    Namespace(name=name, input_schema={"properties": {"after": {}}})
                    for name in (catalogue.LIST, catalogue.INSPECT, catalogue.PROPOSE, catalogue.APPLY)
                ])

            async def call_tool(self, name, args):
                self.calls.append((name, args))
                error = False
                if name == catalogue.LIST:
                    data = {"scope": "whole_library", "albums": [
                        {"album": album} for album in ("album-1", "album-2")
                        if album > args.get("after", "")
                    ]}
                elif name == catalogue.INSPECT:
                    album = args["album"]
                    data = snapshot("Excursión" if album == "album-2" else "sin evidencia", album=album)
                elif name == catalogue.PROPOSE:
                    data = {"status": "pending_operator_review", "proposal_file": "a" * 32 + ".json"}
                else:
                    error = self.fail_apply
                    data = {"status": "applied", "proposals": args["proposals"]}
                return Namespace(is_error=error, structured_content=data)

        client = Client()
        options = Namespace(apply=False, max_albums=2, max_proposals=1)
        state = {"after": None}
        saves = []

        def save():
            saves.append(state["after"])

        self.assertEqual(await catalogue.batch(client, options, {}, state, save, Counter()), "completo")
        self.assertEqual([name for name, _ in client.calls], [catalogue.LIST, catalogue.INSPECT, catalogue.INSPECT])
        options.apply = True
        state["after"] = None
        saves.clear()
        with self.assertRaises(catalogue.BatchError):
            await catalogue.batch(client, options, {}, state, save, Counter())
        self.assertEqual(saves, ["album-1"])
        client.fail_apply = False
        client.calls.clear()
        summary = Counter()
        self.assertEqual(await catalogue.batch(client, options, {}, state, save, summary), "completo")
        self.assertEqual(client.calls[0][1]["after"], "album-1")
        self.assertEqual(saves, ["album-1", "album-2"])
        self.assertEqual(summary["aplicados"], 1)
