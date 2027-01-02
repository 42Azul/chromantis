"""Rebuild the offline map from the public Natural Earth 5.1.2 GeoJSON release."""

import argparse
import hashlib
import json
import struct
import urllib.request
from pathlib import Path

import numpy as np
import shapely

ROOT = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_10m_"
SOURCES = {
    "land": "1ac90796408bc6ad6911d69448485d3c4dbf2190370080368a09976e1c9f7416",
    "lakes": "2d036f53dedec578001c5c30c2959ee7d4eebc1306900fa4367c49929ec8f2d9",
    "rivers_lake_centerlines": "bb854a900ecbd3b408df46d5e16e3e0f974ba55993f9d8b5c26e855273c0905a",
    "roads": "66a0c7b438e92fd124822cc5921cfa11042f48c294ade5e0f03f2c6640fd0248",
    "admin_1_states_provinces_lines": "1a1f30ccaaf4cc9c4bde34266f0b8cbb955d3a4cf254b756912255f2ec7c75b6",
    "admin_0_boundary_lines_land": "74d9c16229c095fde65943a9919e337682f044bcebccb120764f38edf3b70f4a",
    "populated_places": "9b8e3de09048ef00dfc70357dbb9fa324493f214b5e0ae4daf1aa79a8d10116b",
}
OUTPUT = Path(__file__).resolve().parents[1] / "src/main/assets/earth.bin"


def features(directory, layer):
    source = directory / f"ne_10m_{layer}.geojson"
    if not source.exists():
        with urllib.request.urlopen(ROOT + layer + ".geojson", timeout=90) as response:
            data = response.read(64 * 1024 * 1024)
    else:
        data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCES[layer]:
        raise ValueError(f"Unexpected Natural Earth data for {layer}")
    if not source.exists():
        source.write_bytes(data)
    return [f for f in json.loads(data)["features"] if f["geometry"]]


def project(points):
    # Miller cylindrical projection, in degrees with the north pole at the top.
    points[:, 1] = -1.25 * np.degrees(np.arcsinh(np.tan(np.radians(points[:, 1] * 0.8))))
    return points


def cities(directory):
    items = features(directory, "populated_places")
    items.sort(key=lambda f: (f["properties"]["MIN_ZOOM"], -f["properties"]["POP_MAX"]))
    yield struct.pack(">H", len(items))
    for item in items:
        attrs = item["properties"]
        x, y = project(np.array([item["geometry"]["coordinates"]], dtype=float))[0]
        name = attrs["NAME_ES"].encode("utf-8")
        yield struct.pack(">fffB", x, y, 2 ** (attrs["MIN_ZOOM"] - 1), len(name)) + name


def tiles(layer, data, size, tolerance):
    simplified = shapely.simplify(data, tolerance, preserve_topology=False)
    parts = shapely.get_parts(simplified)
    tree = shapely.STRtree(parts)
    for x in range(-180, 180, size):
        for y in range(-150, 150, size):
            bounds = (x, y, x + size, y + size)
            indexes = np.sort(tree.query(shapely.box(*bounds)))
            if not len(indexes):
                continue
            shapes = shapely.get_parts(shapely.clip_by_rect(parts[indexes], *bounds))
            if layer < 2:
                shapes = shapely.get_rings(shapes)
            chunk = bytearray()
            for shape in shapes:
                xy = shapely.get_coordinates(shape)
                if len(xy) < 2:
                    continue
                # The endpoints of adjacent tiles quantize to the same map position.
                coords = np.rint((xy - (x, y)) * (60000 / size)).clip(0, 60000).astype(">u2")
                chunk += struct.pack(">H", len(coords)) + coords.tobytes()
            if chunk:
                yield struct.pack(">BBhhI", layer, size, x, y, len(chunk)) + chunk


def build(directory):
    directory.mkdir(exist_ok=True, parents=True)
    result = bytearray(b"NE01")
    result.extend(b"".join(cities(directory)))
    for index, name in enumerate(SOURCES):
        if name == "populated_places":
            continue
        items = features(directory, name)
        if name == "roads":
            items = [f for f in items if f["properties"]["type"] == "Major Highway"]
        data = shapely.from_geojson([json.dumps(f["geometry"]) for f in items])
        parts = shapely.get_parts(shapely.transform(data, project))
        before = len(result)
        if name in {"land", "lakes", "admin_0_boundary_lines_land"}:
            result.extend(b"".join(tiles(index, parts, 30, 0.10)))
        result.extend(b"".join(tiles(index, parts, 5, 0.0035 if name == "land" else 0.008)))
        print(name, len(result) - before, flush=True)
    OUTPUT.write_bytes(result)
    print(OUTPUT.name, len(result), hashlib.sha256(result).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="Local directory for the original public GeoJSON")
    build(parser.parse_args().cache)
