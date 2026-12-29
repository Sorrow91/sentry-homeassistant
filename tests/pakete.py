"""Nennt die Pakete, die Home Assistant sonst erst beim Start nachlädt. Die Tests brauchen sie vorher."""

import json
from pathlib import Path

import homeassistant.components

ORDNER = Path(homeassistant.components.__path__[0])
EIGENES = Path(__file__).parent.parent / "custom_components" / "sentry_alarm" / "manifest.json"


def manifest(name: str) -> dict:
    return json.loads((ORDNER / name / "manifest.json").read_text())


offen = [json.loads(EIGENES.read_text()), *(manifest(n) for n in ("esphome", "usb", "hassio"))]
gesehen: set[str] = set()
pakete: set[str] = set()
while offen:
    m = offen.pop()
    pakete.update(m.get("requirements", []))
    for n in (*m.get("dependencies", []), *m.get("after_dependencies", [])):
        if n not in gesehen:
            gesehen.add(n)
            offen.append(manifest(n))
print(*sorted(pakete), sep="\n")
