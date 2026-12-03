"""Clips PROHIBIDOS: Dos Caminos no puede usar ningún clip de Pixabay que ya salga en done-not-perfect.

La lista está en documentales/clips_prohibidos.txt (un id de Pixabay por línea; lo que va detrás de # es un
comentario). Se llena de dos formas:

1. Los clips que done-not-perfect registró de verdad (sus archivos *_clips.json).
2. Por seguridad, también los primeros resultados de Pixabay de CADA búsqueda que hace done-not-perfect
   (sus guiones y sus planos neutros): son los clips que su programa elige. Así quedan fuera aunque no estén
   registrados (por ejemplo, los de sus vídeos completos de 9 minutos).

Uso (lo hace solo el workflow «Documentales largos» antes de cada vídeo):

    python -m doc.prohibidos --dnp /ruta/a/done-not-perfect --clips-json carpeta_con_clips_json
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import time
from pathlib import Path

ARCHIVO = Path(__file__).resolve().parent.parent / "clips_prohibidos.txt"
POR_BUSQUEDA = 12  # cuántos de los primeros resultados de cada búsqueda de done-not-perfect se prohíben
CABECERA = """# Clips de Pixabay PROHIBIDOS en Dos Caminos (ya se usan, o los elegiría, done-not-perfect).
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


def busquedas_dnp(dnp: Path) -> list[str]:
    """Todas las búsquedas que hace done-not-perfect: líneas clip:/objeto: de sus guiones y sus planos neutros."""
    consultas = []
    for f in sorted(list(dnp.glob("episodios_largos/*.txt")) + list(dnp.glob("episodios_largos/**/*.txt"))):
        for linea in f.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"\s*(clip|objeto)\s*:\s*(.+)", linea, re.I)
            if m:
                consultas += [c.strip().lower() for c in m.group(2).split("|") if c.strip()]
    clips_py = dnp / "dnp" / "doc" / "clips.py"
    if clips_py.exists():
        arbol = ast.parse(clips_py.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Assign) and any(getattr(t, "id", "") == "NEUTROS" for t in nodo.targets):
                for lista in ast.literal_eval(nodo.value).values():
                    consultas += [c.lower() for c in lista]
    return list(dict.fromkeys(consultas))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Actualiza la lista de clips prohibidos (los de done-not-perfect).")
    ap.add_argument("--dnp", required=True, help="carpeta con done-not-perfect")
    ap.add_argument("--clips-json", default="", help="carpeta con los *_clips.json de done-not-perfect")
    ap.add_argument("--por-busqueda", type=int, default=POR_BUSQUEDA)
    a = ap.parse_args(argv)
    import os

    from .clips import Buscador

    ids: dict[int, str] = {}
    for linea in (ARCHIVO.read_text(encoding="utf-8").splitlines() if ARCHIVO.exists() else []):
        m = re.match(r"\s*(\d+)\s*(?:#\s*(.*))?", linea)
        if m and not linea.lstrip().startswith("#"):
            ids[int(m.group(1))] = (m.group(2) or "a mano").strip()
    usados = de_clips_json(Path(a.clips_json)) if a.clips_json else set()
    for i in usados:
        ids[i] = "usado en done-not-perfect"
    buscador = Buscador(Path(os.environ.get("DOC_CACHE", ".cache-doc")))
    consultas = busquedas_dnp(Path(a.dnp))
    cubiertos = set()
    for k, q in enumerate(consultas):
        antes = time.time()
        try:
            hits = buscador.pixabay(q)
        except Exception as e:  # noqa: BLE001
            print(f"  (no se pudo buscar «{q}»: {e})")
            continue
        for c in hits[: a.por_busqueda]:
            ids.setdefault(c.id, f"búsqueda de done-not-perfect: {q}")
            if c.id in usados:
                cubiertos.add(c.id)
        if time.time() - antes > 0.2:  # pidió a Pixabay (no venía de la caché): máximo 100 peticiones por minuto
            time.sleep(0.65)
        if k % 50 == 0:
            print(f"  {k}/{len(consultas)} búsquedas de done-not-perfect revisadas…")
    guardar(ids)
    print(f"Clips prohibidos: {len(ids)} ({len(usados)} registrados en done-not-perfect; {len(cubiertos)} de ellos "
          f"también salen entre los primeros resultados de sus {len(consultas)} búsquedas).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
