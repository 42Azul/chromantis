"""Revisa nombres de álbumes de Chromantis mediante un servidor MCP por stdio."""

from __future__ import annotations

import argparse
import asyncio
import fcntl
import hashlib
import json
import logging
import os
import re
import stat
import sys
import tempfile
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chromantis.app.folder_curation import COMPACT_PREFIX, folder_date
from chromantis.app.mcp_curation import ALBUM_PATTERN, MAX_ALBUMS, PROPOSAL_ID
from chromantis.parsing.path_parser import normalize_text


LIST = "list_curation_albums"
INSPECT = "inspect_curation_album"
PROPOSE = "propose_curation_album"
APPLY = "apply_curation_proposals"
ACTIVITIES = {
    "boda": "Boda", "cumple": "Cumpleaños", "cumpleanos": "Cumpleaños",
    "excursion": "Excursión", "navidad": "Navidad", "paseo": "Paseo",
    "playa": "Playa", "vacaciones": "Vacaciones", "viaje": "Viaje",
}
SPANISH_TAGS = {"boda", "cumpleanos", "excursion", "navidad", "playa", "viaje"}
EVENTS = {
    normalize_text(tag): tag for tag in (
        "barbacoa", "bautizo", "carnaval", "cena", "comida", "comunión", "concierto", "desfile",
        "feria", "fiesta", "graduación", "nochebuena", "nochevieja", "paseo", "piscina",
        "senderismo", "teatro", "vacaciones",
    )
}
# Used only after an explicit location preposition, when there is no directory match.
PLACES = {
    normalize_text(place): place for place in (
        "Alicante", "Barcelona", "Benidorm", "Bilbao", "Granada", "Madrid",
        "Málaga", "Palma de Mallorca", "San Sebastián", "Santiago de Compostela",
        "Sevilla", "Toledo", "Valencia", "Valladolid", "Zaragoza",
    )
}
SEP = r"[ _-]+"
WORD = r"[^\W\d_]+"
PHRASE = rf"{WORD}(?:{SEP}{WORD})*"
DESCRIPTION = re.compile(
    rf"(?P<activity>{WORD})(?:{SEP}de{SEP}(?P<person>{PHRASE}?))?"
    rf"(?:{SEP}(?P<preposition>en|a){SEP}(?P<place>{PHRASE}))?",
    re.IGNORECASE,
)


class BatchError(Exception):
    """Un mensaje fijo que se puede mostrar sin revelar datos privados."""


def quote(value, evidence):
    return {"value": value, "evidence": evidence}


def recognized_description(name, from_folder):
    if not name.isprintable() or len(name) > 255:
        return None
    phrase = name.strip(" _-")
    if from_folder:
        evidence = from_folder["evidence"]
        if phrase.startswith(evidence) and phrase[len(evidence):len(evidence) + 1] in (" ", "_", "-"):
            phrase = phrase[len(evidence):].lstrip(" _-")
        elif phrase.endswith(evidence) and phrase[-len(evidence) - 1:-len(evidence)] in (" ", "_", "-"):
            phrase = phrase[:-len(evidence)].rstrip(" _-")
    match = DESCRIPTION.fullmatch(phrase)
    if not match or normalize_text(match["activity"]) not in ACTIVITIES:
        return None
    return match


def dated_title_changes(album, phrase, places):
    """Keep the original Spanish wording when the only edit is removing a verified date prefix."""
    changes = {}
    if (len(phrase) > 100 or not re.fullmatch(r"[\w .,'’¿?¡!()&+-]+", phrase)
            or not any(ch.isalpha() for ch in phrase)
            or re.search(r"\b(?:ignore|ignora|instrucciones|prompt|contraseña|token|ejecuta)\b", phrase, re.I)):
        return changes
    title = re.sub(r"^Cumple(?= de |$)", "Cumpleaños", phrase)
    if not album["title_is_curated"] and title != album["title"]:
        changes["title"] = quote(title, phrase)

    person_keys = {normalize_text(person["evidence"]) for person in album["people_candidates"]}
    # Do not split off part of a compound place, or pick one of several destinations.
    location = re.search(
        r"\b(?:en|viaje a|excursi[oó]n a|visita a|paseo por|ruta por) (.+)$", phrase, re.I,
    )
    evidence = location[1] if location else phrase
    key = normalize_text(evidence)
    candidates = [p for p in album["place_candidates"] if normalize_text(p["evidence"]) == key]
    if (not album["place_id"] and evidence[0].isupper() and key not in person_keys
            and len(candidates) <= 1):
        if candidates and album["place"] in (None, candidates[0]["name"]):
            changes["place_id"] = candidates[0]["id"]
        elif not candidates and not album["place"] and key in places:
            changes["place"] = quote(places[key], evidence)

    head = re.match(WORD + r"(?= |$)", phrase)
    if head and len(album["manual_tags"]) < 20:
        word = normalize_text(head[0])
        label = normalize_text(ACTIVITIES.get(word, word))
        suggestion = album["tag_suggestions"].get(label)
        if (label not in album["manual_tags"] and not any(
                item["state"] == "corrected" and item["tag"] == label
                for item in album["tag_suggestions"].values())):
            if (suggestion and suggestion["state"] == "pending" and label in SPANISH_TAGS
                    and suggestion["evidence"] == word):
                changes["tags"] = [quote(ACTIVITIES[word].lower(), head[0])]
            elif not suggestion and word in EVENTS:
                changes["tags"] = [quote(EVENTS[word], head[0])]

    people = []
    for candidate in album["people_candidates"]:
        name = candidate["evidence"]
        if (candidate["already_linked"] or len(name) < 3 or not name.istitle()
                or normalize_text(name) in places or any(
                    normalize_text(p["evidence"]) == normalize_text(name) for p in album["place_candidates"])):
            continue
        # A named subject or explicit companion is album evidence, never a face assignment.
        if re.search(r"(?:^| con |^(?:Cumple(?:años)?|Boda|Graduación) de )" + re.escape(name)
                     + r"(?=$| en | con | y | por |, )", phrase):
            people.append(candidate["id"])
    if 1 <= len(people) <= 8:
        changes["person_ids"] = people
    return changes


def proposed_changes(album, *, places=None):
    """Only add missing metadata; ambiguous descriptions can still supply an exact date."""
    changes = {}
    omitted = set()
    name = album["folder_name"]
    places = PLACES if places is None else places
    from_folder = folder_date(name, album["indexed_year"], month_day_prefix=True)
    if from_folder != album["folder_date"]:
        from_folder = None
    if from_folder and from_folder == album["folder_date"] and album["date"] is None and not album["date_is_curated"]:
        changes["use_folder_date"] = True
    prefix = COMPACT_PREFIX.match(name)
    if from_folder and prefix and from_folder["evidence"] == prefix[1]:
        phrase = name[prefix.end():].strip()
        changes.update(dated_title_changes(album, phrase, places))
        return changes, omitted
    match = recognized_description(name, from_folder)
    if not match:
        return changes, {"descripción_fuera_de_regla"}

    activity = normalize_text(match["activity"])
    title = ACTIVITIES[activity]
    if person := match["person"]:
        # A unique directory match is insufficient unless the whole phrase clearly
        # names the person in the role of celebrant or spouse.
        proper_name = re.split(SEP, person)
        people = [
            item for item in album["people_candidates"]
            if item["evidence"] == person
        ]
        if (activity in {"boda", "cumple", "cumpleanos"} and len(people) == 1
                and all(part[0].isupper() and part.lower() not in {"a", "de", "en", "o", "y"}
                        for part in proper_name)
                and normalize_text(person) not in places
                and not any(normalize_text(item["evidence"]) == normalize_text(person)
                            for item in album["place_candidates"])):
            title += " de " + " ".join(proper_name)
            if not people[0]["already_linked"]:
                changes["person_ids"] = [people[0]["id"]]
        else:
            omitted.add("persona_dudosa")

    if place := match["place"]:
        key = normalize_text(place)
        candidates = [
            item for item in album["place_candidates"]
            if normalize_text(item["evidence"]) == key
        ]
        label = candidates[0]["name"] if len(candidates) == 1 else places.get(key)
        if ((match["preposition"].lower() == "a" and activity != "viaje")
                or not label or len(candidates) > 1
                or any(normalize_text(person["evidence"]) == key for person in album["people_candidates"])):
            omitted.add("lugar_dudoso")
        else:
            title += " " + match["preposition"].lower() + " " + label
            if album["place_id"] is None:
                if candidates and album["place"] in (None, label):
                    changes["place_id"] = candidates[0]["id"]
                elif not candidates and album["place"] is None:
                    changes["place"] = quote(label, place)

    if not omitted and len(title) <= 100 and title != album["title"] and not album["title_is_curated"]:
        changes["title"] = quote(title, match[0])

    label = normalize_text(ACTIVITIES[activity])
    suggestion = album["tag_suggestions"].get(label)
    if (not omitted and label in SPANISH_TAGS and suggestion and suggestion["state"] == "pending"
            and suggestion["evidence"] == activity and label not in album["manual_tags"]
            and not any(tag["state"] == "corrected" and tag["tag"] == label
                        for tag in album["tag_suggestions"].values())):
        changes["tags"] = [quote(ACTIVITIES[activity].lower(), match["activity"])]
    return changes, omitted


def read_private_json(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise BatchError("Usa archivos JSON privados, regulares y de tu propiedad (modo 600).")
        contents = source.read(65537)
    if len(contents) > 65536:
        raise BatchError("Un archivo JSON supera el límite de 64 KiB.")
    return json.loads(contents)


@contextmanager
def locked_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise BatchError("El directorio inmediato del progreso debe ser privado (modo 700).")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise BatchError("Ya hay un lote activo en el directorio de progreso.") from None
        yield fd
    finally:
        os.close(fd)


def checkpoint(path, directory, state):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as output:
        temp = Path(output.name)
        try:
            json.dump(state, output)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
            output.close()
            os.replace(temp, path)
            os.fsync(directory)
        finally:
            temp.unlink(missing_ok=True)


def handle(value):
    return isinstance(value, str) and re.fullmatch(ALBUM_PATTERN, value) and int(value[6:]) < 2**63


async def call(client, name, args):
    result = await client.call_tool(name, args)
    if result.is_error or not isinstance(result.structured_content, dict):
        messages = {
            LIST: "No se pudo listar la selección.",
            INSPECT: "No se pudo inspeccionar el álbum.",
            PROPOSE: "No se pudo preparar la propuesta; comprueba el límite y la revisión del servidor.",
            APPLY: "No se confirmó la aplicación; al reanudar se volverá a inspeccionar el álbum.",
        }
        raise BatchError(messages[name])
    return result.structured_content


async def batch(client, options, filters, state, save, summary):
    tools = {item.name: item for item in (await client.list_tools()).tools}
    required = {LIST, INSPECT} | ({PROPOSE, APPLY} if options.apply else set())
    if not required <= tools.keys():
        raise BatchError("El servidor no ofrece las herramientas de carpeta requeridas para este modo.")
    live = "after" in tools[LIST].input_schema.get("properties", {})
    if filters and not live:
        raise BatchError("Los filtros requieren un servidor iniciado con --all-albums.")

    while True:
        after = state["after"]
        args = dict(filters, limit=MAX_ALBUMS) if live else {}
        if live and after:
            args["after"] = after
        page = await call(client, LIST, args)
        if live != (page.get("scope") == "whole_library"):
            raise BatchError("El servidor devolvió un ámbito inesperado.")
        albums = [item["album"] for item in page["albums"]]
        next_after = page.get("next_after")
        if (len(albums) > MAX_ALBUMS or not all(handle(album) for album in albums)
                or sorted(set(albums), key=lambda album: int(album[6:])) != albums
                or (next_after is not None and (not live or not albums or next_after != albums[-1]))
                or (live and after and albums and int(albums[0][6:]) <= int(after[6:]))
                or (not live and after and after not in albums)):
            raise BatchError("El servidor devolvió identificadores o una página inesperados.")
        if not live and after:
            albums = albums[albums.index(after) + 1:]
        for album in albums:
            if summary["examinados"] >= options.max_albums or summary["propuestas"] >= options.max_proposals:
                return "límite"
            snapshot = await call(client, INSPECT, {"album": album})
            version = snapshot.get("version")
            if snapshot.get("album") != album or not isinstance(version, str) or not re.fullmatch(r"[a-f0-9]{64}", version):
                raise BatchError("El servidor devolvió una revisión de álbum inesperada.")
            changes, omitted = proposed_changes(snapshot, places=getattr(options, "places", None))
            if changes and options.apply:
                queued = await call(client, PROPOSE, {"album": album, "version": version, "changes": changes})
                filename = queued.get("proposal_file")
                if (queued.get("status") != "pending_operator_review" or not isinstance(filename, str)
                        or not re.fullmatch(PROPOSAL_ID["pattern"], filename)):
                    raise BatchError("El servidor devolvió una propuesta inesperada.")
                applied = await call(client, APPLY, {"proposals": [filename]})
                if applied.get("status") != "applied" or applied.get("proposals") != [filename]:
                    raise BatchError("No se confirmó la aplicación; al reanudar se volverá a inspeccionar el álbum.")
                summary["aplicados"] += 1
            if changes:
                summary["propuestas"] += 1
                summary.update("campo_" + key for key in changes)
            else:
                summary["sin_cambios"] += 1
            summary.update(omitted)
            summary["examinados"] += 1
            state["after"] = album
            save()
        if next_after is None:
            return "completo"
        if summary["examinados"] >= options.max_albums or summary["propuestas"] >= options.max_proposals:
            return "límite"


async def run(argv, options, filters, state, save, summary):
    try:
        from mcp import Client, StdioServerParameters
        from mcp.client.stdio import stdio_client
    except ImportError:
        raise BatchError("Instala el extra .[mcp] con Python 3.11 o posterior.") from None
    params = StdioServerParameters(command=argv[0], args=argv[1:])
    with open(os.devnull, "w") as silent:
        async with Client(stdio_client(params, errlog=silent), mode="legacy",
                          cache=None, read_timeout_seconds=30) as client:
            return await batch(client, options, filters, state, save, summary)


class PrivateArguments(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Argumentos no válidos; consulta --help.\n")


def main():
    parser = PrivateArguments(description=__doc__, allow_abbrev=False)
    parser.add_argument("--server-argv-json", type=Path, required=True, metavar="ARCHIVO",
                        help="Archivo JSON privado con la lista de argumentos del servidor stdio.")
    parser.add_argument("--progress", type=Path, required=True, metavar="ARCHIVO",
                        help="Punto de reanudación privado, guardado después de cada álbum.")
    parser.add_argument("--apply", action="store_true", help="Autoriza guardar inmediatamente cada propuesta.")
    parser.add_argument("--places-json", type=Path, metavar="ARCHIVO",
                        help="Lista JSON privada de nombres de lugares revisados para coincidencias completas.")
    parser.add_argument("--year", type=int, metavar="AÑO", help="Filtra por año indexado (solo --all-albums).")
    places = parser.add_mutually_exclusive_group()
    places.add_argument("--missing-place", action="store_true", help="Solo álbumes sin lugar (solo --all-albums).")
    places.add_argument("--unlinked-place", action="store_true", help="Solo álbumes sin vínculo (solo --all-albums).")
    parser.add_argument("--max-albums", type=int, default=100, metavar="N",
                        help="Máximo revisado por ejecución: 1–1000 (predeterminado: 100).")
    parser.add_argument("--max-proposals", type=int, default=20, metavar="N",
                        help="Máximo de propuestas por ejecución: 1–100 (predeterminado: 20).")
    options = parser.parse_args()
    if (not 1 <= options.max_albums <= 1000 or not 1 <= options.max_proposals <= 100
            or options.year is not None and not 1 <= options.year <= 9999):
        parser.error("")

    logging.disable(logging.CRITICAL)
    filters = {name: getattr(options, name) for name in ("year", "missing_place", "unlinked_place")
               if getattr(options, name)}
    summary = Counter(examinados=0, propuestas=0, aplicados=0, sin_cambios=0)
    report = {"modo": "aplicar" if options.apply else "simulación"}
    try:
        argv = read_private_json(options.server_argv_json)
        if (not isinstance(argv, list) or not argv or not argv[0]
                or any(not isinstance(arg, str) or "\0" in arg for arg in argv)):
            raise BatchError("El JSON de arranque debe ser una lista de argumentos con un ejecutable.")
        options.places = dict(PLACES)
        if options.places_json:
            extra = read_private_json(options.places_json)
            if not isinstance(extra, list) or not all(
                isinstance(label, str) and 1 <= len(label) <= 120 and label.isprintable()
                and label == label.strip() and any(ch.isalpha() for ch in label) for label in extra
            ):
                raise BatchError("Revisa la lista de nombres de lugares.")
            options.places.update({normalize_text(label): label for label in extra})
        identity = hashlib.sha256(json.dumps(
            [argv, os.getcwd(), filters, options.apply, options.places], sort_keys=True,
        ).encode())
        state = {"schema": 1, "selection": identity.hexdigest(), "after": None}
        with locked_directory(options.progress.parent) as directory:
            try:
                previous = read_private_json(options.progress)
            except FileNotFoundError:
                checkpoint(options.progress, directory, state)
            else:
                if (not isinstance(previous, dict) or previous.keys() != state.keys()
                        or previous["schema"] != state["schema"] or previous["selection"] != state["selection"]
                        or (previous["after"] is not None and not handle(previous["after"]))):
                    raise BatchError("El progreso no coincide con esta selección y este modo.")
                state = previous
            report["estado"] = asyncio.run(run(
                argv, options, filters, state, lambda: checkpoint(options.progress, directory, state), summary,
            ))
    except KeyboardInterrupt:
        report["estado"] = "interrumpido"
        code = 130
    except BatchError as error:
        report.update(estado="error", mensaje=str(error))
        code = 1
    except Exception:
        report.update(estado="error", mensaje="Falló el proceso MCP o el acceso a un archivo privado.")
        code = 1
    else:
        code = 0
    print(json.dumps(report | dict(summary), ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
