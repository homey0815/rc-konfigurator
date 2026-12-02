"""Export in die üblichen Formate.

- STEP: exakte Geometrie, zum Weiterbearbeiten in Fusion 360
- 3MF:  direkt in Bambu Studio öffnen (mm, Ausrichtung bleibt erhalten)
- STL:  für alles andere
"""

from __future__ import annotations

import json
from pathlib import Path

from build123d import Mesher, Part, export_step, export_stl

FORMATE = ("step", "3mf", "stl")


def exportieren(
    teil: Part,
    ziel: Path,
    name: str,
    formate: tuple[str, ...] = FORMATE,
    kennwerte: dict | None = None,
    hinweise: list[str] | None = None,
) -> list[Path]:
    ziel.mkdir(parents=True, exist_ok=True)
    dateien: list[Path] = []
    for fmt in formate:
        pfad = ziel / f"{name}.{fmt}"
        if fmt == "step":
            export_step(teil, str(pfad))
        elif fmt == "stl":
            export_stl(teil, str(pfad), tolerance=0.01, angular_tolerance=0.1)
        elif fmt == "3mf":
            m = Mesher()
            m.add_shape(teil, linear_deflection=0.01, angular_deflection=0.1, part_number=name)
            m.write(str(pfad))
        else:
            raise ValueError(f"Unbekanntes Format '{fmt}'. Erlaubt: {', '.join(FORMATE)}")
        dateien.append(pfad)
    if kennwerte is not None:
        pfad = ziel / f"{name}.json"
        pfad.write_text(
            json.dumps({"kennwerte": kennwerte, "hinweise": hinweise or []}, indent=2, ensure_ascii=False)
            + "\n",
            encoding="utf-8",
        )
        dateien.append(pfad)
    return dateien
