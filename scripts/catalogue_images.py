"""Clasifica las vistas previas de Chromantis con modelos locales, álbum por álbum."""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import logging
import os
import re
import sys
import tempfile
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from chromantis.app import siglip
from chromantis.app.mcp_curation import MAX_ALBUMS
from chromantis.app.visual_curation import APPLY, IMAGE, LIST, MAX_BATCH, MAX_PAGE, PREVIEW, STATS
from chromantis.app.visual_preview import PREVIEW_BYTES
from scripts.catalogue_albums import LIST as ALBUMS
from scripts.catalogue_albums import BatchError, PrivateArguments, handle, read_private_json


def download_assets(directory: Path) -> None:
    """The only online model step; runs separately from the archive connection."""
    for name, digest in siglip.ASSETS.items():
        target = directory / name
        if target.is_file():
            continue
        model, revision = {
            "siglip-base": (siglip.MODEL, siglip.REVISION),
            "rtdetr": (siglip.DETECTOR, siglip.DETECTOR_REVISION),
            "clip": (siglip.CLIP, siglip.CLIP_REVISION),
        }[target.parent.name]
        asset = "onnx/" + target.name if name.endswith(".onnx") else "tokenizer.json"
        url = f"https://huggingface.co/{model}/resolve/{revision}/{asset}"
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as file:
            path = Path(file.name)
            try:
                checksum = hashlib.sha256()
                with urllib.request.urlopen(url, timeout=90) as response:
                    while block := response.read(1024 * 1024):
                        if file.tell() + len(block) > 1024**3:
                            raise BatchError("La descarga excede el límite.")
                        file.write(block)
                        checksum.update(block)
                if checksum.hexdigest() != digest:
                    raise BatchError("La suma de la descarga no coincide con la versión verificada.")
                file.close()
                os.link(path, target)
            finally:
                path.unlink(missing_ok=True)
    siglip.verify_assets(directory)


async def call(client, tool: str, arguments: dict) -> dict:
    result = await client.call_tool(tool, arguments)
    if result.is_error or not isinstance(result.structured_content, dict):
        raise BatchError(f"No se pudo confirmar {tool}. Consulta la cobertura antes de reanudar.")
    return result.structured_content


async def albums(client, selected: str | None):
    if selected:
        yield selected
        return
    live = next(t for t in (await client.list_tools()).tools if t.name == ALBUMS)
    filters = {"limit": MAX_ALBUMS} if "after" in live.input_schema["properties"] else {}
    after = 0
    while True:
        page = await call(client, ALBUMS, filters)
        if len(page["albums"]) > MAX_ALBUMS:
            raise BatchError("Demasiados álbumes en la página.")
        for item in page["albums"]:
            key = item["album"]
            if not handle(key) or int(key[6:]) <= after:
                raise BatchError("Orden de álbumes inesperado.")
            after = int(key[6:])
            yield key
        if page.get("next_after") is None:
            return
        if not filters or not page["albums"] or page["next_after"] != f"album-{after}":
            raise BatchError("Cursor de álbumes inesperado.")
        filters["after"] = page["next_after"]


async def inspect_image(client, key: str, state: str = "missing") -> bytes | None:
    result = await client.call_tool(PREVIEW, {"image": key})
    if result.is_error:
        return None  # The source may have moved. Leave it missing for the operator.
    images = [item for item in result.content if item.type == "image"]
    if (len(images) != 1 or images[0].mime_type != "image/jpeg" or not result.structured_content
            or result.structured_content.get("image") != key or result.structured_content.get("state") != state
            or len(images[0].data) > 4 * ((PREVIEW_BYTES + 2) // 3)):
        raise BatchError("El servidor devolvió una vista previa inesperada.")
    data = base64.b64decode(images[0].data, validate=True)
    if not data.startswith(b"\xff\xd8") or len(data) > PREVIEW_BYTES:
        raise BatchError("El archivo recibido no es una vista previa válida.")
    return data


async def process_page(client, tagger, keys: list[str], apply: bool, totals: Counter, *, review: bool = False) -> None:
    """Only queue this album's bounded page. Overlap local inference with two remote decodes."""
    slots = asyncio.Semaphore(2)

    async def get(key):
        async with slots:
            return await inspect_image(client, key, "deferred" if review else "missing")

    async with asyncio.TaskGroup() as group:
        pending = [group.create_task(get(key)) for key in keys]
        for start in range(0, len(keys), MAX_BATCH):
            batch = {}
            for index in range(start, min(start + MAX_BATCH, len(keys))):
                image = await pending[index]
                if image is None:
                    totals["sin_vista"] += 1
                else:
                    batch[keys[index]] = image
            if not batch:
                continue
            labels = await asyncio.to_thread(tagger.review if review else tagger.classify, list(batch.values()))
            entries = []
            for key, tags in zip(batch, labels, strict=True):
                if tags:
                    entries.append({"image": key, "tags": tags})
                    totals["etiquetadas"] += 1
                    totals["etiquetas"] += len(tags)
                else:
                    if not review:
                        entries.append({"image": key, "defer_reason": "ambiguous"})
                    totals["aplazadas"] += 1
            if apply and entries:
                saved = await call(client, APPLY, {"entries": entries})
                if saved["saved"] + saved["unchanged"] != len(entries):
                    raise BatchError("No se confirmó el lote completo.")
                totals["guardadas"] += saved["saved"]


async def catalogue(client, options, totals):
    filters = {"year": options.year} if options.year else {}
    selection = dict(filters, album=options.album) if options.album else filters
    status = await call(client, STATS, selection)
    print(json.dumps({"cobertura_inicial": status["counts"]}), flush=True)
    review = options.review_ambiguous
    state = "deferred" if review else "missing"
    if options.coverage or not status["counts"][state]:
        return
    writer = status.get("writer", {})
    version = siglip.REVIEW_VERSION if review else siglip.VERSION
    if (review or options.apply) and (writer.get("model"), writer.get("version")) != (siglip.MODEL, version):
        raise BatchError("Comprueba --local-tagger, --review-ambiguous y la versión del servidor.")
    if options.apply and writer.get("enabled") is not True:
        raise BatchError("La escritura exige --allow-visual-apply.")
    tagger = await asyncio.to_thread(siglip.SiglipTagger, options.assets, options.threads, cuda=options.cuda)
    async for album in albums(client, options.album):
        if totals["examinadas"] >= options.max_images:
            break
        after = None
        while totals["examinadas"] < options.max_images:
            limit = min(MAX_PAGE, options.max_images - totals["examinadas"])
            args = dict(filters, album=album, state=state, limit=limit)
            if review:
                args["defer_reason"] = "ambiguous"
            if after:
                args["after"] = after
            page = await call(client, LIST, args)
            keys = [row["image"] for row in page["images"]]
            if (page["state"] != state or len(keys) > limit or len(set(keys)) != len(keys)
                    or (review and any(row.get("defer_reason") != "ambiguous" for row in page["images"]))
                    or not all(re.fullmatch(IMAGE["pattern"], key) for key in keys)):
                raise BatchError("Identificadores de fotos inesperados.")
            if not keys:
                break
            if not after:
                totals["álbumes"] += 1
            await process_page(client, tagger, keys, options.apply, totals, review=review)
            totals["examinadas"] += len(keys)
            if totals["examinadas"] // 500 > (totals["examinadas"] - len(keys)) // 500:
                print(json.dumps(dict(totals), ensure_ascii=False), flush=True)
            if totals["sin_vista"] > max(12, totals["examinadas"] // 10):
                raise BatchError("Demasiadas fotos inaccesibles. Comprueba el montaje y el índice.")
            if not page["next_after"]:
                break
            if page["next_after"] == after or len(keys) != limit:
                raise BatchError("Cursor de fotos inesperado.")
            after = page["next_after"]
    if options.apply:
        after = await call(client, STATS, selection)
        print(json.dumps({"cobertura_final": after["counts"]}), flush=True)


async def run(options, totals):
    from mcp import Client, StdioServerParameters
    from mcp.client.stdio import stdio_client

    argv = read_private_json(options.server_argv_json)
    if (not isinstance(argv, list) or not argv or not argv[0]
            or any(not isinstance(arg, str) or "\0" in arg for arg in argv)):
        raise BatchError("Se necesita una lista JSON de argumentos para el servidor.")
    params = StdioServerParameters(command=argv[0], args=argv[1:])
    with open(os.devnull, "w") as silent:
        async with Client(stdio_client(params, errlog=silent), mode="legacy",
                          cache=None, read_timeout_seconds=90) as client:
            await catalogue(client, options, totals)


def main() -> int:
    parser = PrivateArguments(description=__doc__, allow_abbrev=False)
    parser.add_argument("--assets", type=Path, default=ROOT / "data/vision", help="Directorio de los modelos.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--download", action="store_true", help="Solo descarga y verifica los modelos públicos.")
    mode.add_argument("--server-argv-json", type=Path, help="Archivo JSON privado para iniciar el servidor MCP.")
    writes = parser.add_mutually_exclusive_group()
    writes.add_argument("--apply", action="store_true", help="Guarda etiquetas y aplazamientos mediante MCP.")
    writes.add_argument("--coverage", action="store_true", help="Solo cuenta fotos. No carga los modelos.")
    parser.add_argument("--album", help="Identificador devuelto por list_curation_albums.")
    parser.add_argument("--year", type=int, help="Limita la revisión al año indicado.")
    parser.add_argument("--max-images", type=int, default=100, help="Fotos por ejecución: 1–100000.")
    parser.add_argument("--threads", type=int, default=3, help="Hilos de CPU por modelo: 1–16.")
    parser.add_argument("--cuda", action="store_true", help="Exige una GPU con ONNX Runtime y CUDA.")
    parser.add_argument("--review-ambiguous", action="store_true",
                        help="Contrasta dos vistas de cada foto aplazada por el clasificador local.")
    options = parser.parse_args()
    if (not 1 <= options.threads <= 16 or not 1 <= options.max_images <= 100000
            or options.album is not None and not handle(options.album)
            or options.year is not None and not 1 <= options.year <= 9999
            or options.download and (options.apply or options.coverage or options.review_ambiguous)):
        parser.error("")
    logging.disable(logging.CRITICAL)
    totals = Counter()
    try:
        if options.download:
            download_assets(options.assets)
            print("Modelos verificados.")
            return 0
        asyncio.run(run(options, totals))
    except KeyboardInterrupt:
        print("Interrumpido. SQLite conserva los lotes confirmados.", file=sys.stderr)
        return 130
    except Exception as error:
        while isinstance(error, BaseExceptionGroup):
            error = error.exceptions[0]
        print(str(error) if isinstance(error, BatchError) else (
            f"No se pudo completar el proceso ({type(error).__name__}). Comprueba la conexión y los modelos."
        ), file=sys.stderr)
        return 1
    print(json.dumps({"modo": "aplicar" if options.apply else "lectura", **totals}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
