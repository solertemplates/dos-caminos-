"""Clips PROHIBIDOS: solo los clips de Pixabay que done-not-perfect USÓ DE VERDAD (sus archivos *_clips.json).

La lista está en documentales/clips_prohibidos.txt (un id de Pixabay por línea; lo que va detrás de # es un
comentario; se pueden añadir ids a mano). No se prohíben clips solo por parecerse: un clip parecido se puede usar,
y sale distinto porque Dos Caminos lo recorta, lo encuadra, lo mueve y lo colorea a su manera y toma otro momento
del vídeo.

Uso (lo hace solo el workflow «Documentales largos» antes de cada vídeo):

    python -m doc.prohibidos --clips-json carpeta_con_los_clips_json_de_done_not_perfect
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ARCHIVO = Path(__file__).resolve().parent.parent / "clips_prohibidos.txt"
CABECERA = """# Clips de Pixabay PROHIBIDOS en Dos Caminos: SOLO los que done-not-perfect usó de verdad.
# Un id por línea (pixabay.com/videos/id-NNNN). Lo genera «python -m doc.prohibidos»; se puede añadir a mano.
"""


def cargar(ruta: Path = ARCHIVO) -> set[int]:
    if not ruta.exists():
        return set()
    out = set()
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*(\d+)", linea.split("#", 1)[0])
        if m:
            out.add(int(m.group(1)))
    return out


def guardar(ids: dict[int, str], ruta: Path = ARCHIVO):
    lineas = [CABECERA] + [f"{i}  # {motivo}" for i, motivo in sorted(ids.items())]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def de_clips_json(carpeta: Path) -> set[int]:
    """Ids de los clips que done-not-perfect registró en sus *_clips.json."""
    out = set()
    for f in sorted(Path(carpeta).glob("**/*_clips.json")):
        try:
            texto = f.read_text(encoding="utf-8")
        except OSError:
            continue
        out |= {int(x) for x in re.findall(r"pixabay\.com/videos/[^\"\s]*?id-(\d+)", texto)}
        try:
            for r in json.loads(texto):
                if isinstance(r, dict) and str(r.get("id", "")).isdigit():
                    out.add(int(r["id"]))
        except (ValueError, TypeError):
            pass
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Actualiza la lista de clips prohibidos (los que usó done-not-perfect).")
    ap.add_argument("--clips-json", required=True, help="carpeta con los *_clips.json de done-not-perfect")
    a = ap.parse_args(argv)
    ids: dict[int, str] = {}
    # se conservan los añadidos a mano (no los de búsquedas, que ya no se prohíben)
    for linea in (ARCHIVO.read_text(encoding="utf-8").splitlines() if ARCHIVO.exists() else []):
        m = re.match(r"\s*(\d+)\s*(?:#\s*(.*))?", linea)
        if m and not linea.lstrip().startswith("#") and "búsqueda" not in (m.group(2) or ""):
            ids[int(m.group(1))] = (m.group(2) or "a mano").strip()
    for i in de_clips_json(Path(a.clips_json)):
        ids[i] = "usado en done-not-perfect"
    guardar(ids)
    print(f"Clips prohibidos: {len(ids)} (los que usó done-not-perfect de verdad).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
