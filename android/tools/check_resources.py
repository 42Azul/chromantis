"""Fail before SDK setup on malformed resources, missing Kotlin references or a corrupt map."""

import hashlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path

src = Path(__file__).resolve().parents[1] / "src"
main = src / "main"
values = set()
for xml in main.rglob("*.xml"):
    root = ET.parse(xml).getroot()
    if xml.parent.name == "values":
        for item in root:
            if item.tag not in {"string", "plurals", "color"}:
                continue
            key = f"{item.tag}.{item.attrib['name']}"
            if key in values:
                raise SystemExit(f"{xml}: duplicate {key}")
            values.add(key)
    elif xml.parent.name == "drawable":
        values.add(f"drawable.{xml.stem}")

for kotlin in src.rglob("*.kt"):
    for line, text in enumerate(kotlin.read_text().splitlines(), 1):
        for name in re.findall(r"(?<!\.)\bR\.((?:string|plurals|drawable|color)\.\w+)", text):
            if name not in values:
                raise SystemExit(f"{kotlin}:{line}: missing R.{name}")

assets = main / "assets"
digest = hashlib.sha256((assets / "earth.bin").read_bytes()).hexdigest()
if f"SHA-256: {digest}" not in (assets / "natural-earth-attribution.txt").read_text().splitlines():
    raise SystemExit("Unexpected offline map checksum")
print(f"Verified Android XML, {len(values)} resources, Kotlin references and the offline map.")
