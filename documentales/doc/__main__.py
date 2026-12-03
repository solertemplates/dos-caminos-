"""Documentales largos de Dos Caminos (16:9, ~9 min). Adaptado de done-not-perfect (dnp/doc).

    python -m doc episodios/01_la_llamada.txt --destino salida/videos
    python -m doc --todos --solo-validar
    python -m doc --prueba episodios/01_la_llamada.txt   # solo los primeros 60 s

Los errores y los avisos van a ERRORES.txt en la carpeta de destino (el workflow los pone en la publicación).
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import traceback
from pathlib import Path

from .comun import ErrorConfig, texto_errores
from .guion import cargar

RAIZ = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("DOC_CACHE", Path.home() / ".cache" / "doscaminos-doc"))


def franjas_negras(mp4: Path, ancho: int, alto: int) -> list[float]:
    """Segundos (1 por segundo) en los que el borde de arriba/abajo (o los lados) sale negro y el centro no:
    señal de que un clip se rellenó con negro en vez de ampliarse y recortarse."""
    import subprocess

    import numpy as np

    w, h = ancho // 10, alto // 10
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-vf", f"fps=1,scale={w}:{h}", "-f", "rawvideo",
                        "-pix_fmt", "gray", "-"], capture_output=True, check=True)
    n = len(r.stdout) // (w * h)
    malos = []
    for k, f in enumerate(np.frombuffer(r.stdout[: n * w * h], np.uint8).reshape(n, h, w).astype(np.float32)):
        centro = f[h // 4: 3 * h // 4, w // 4: 3 * w // 4].mean()
        bordes = [f[:2].mean(), f[-2:].mean(), f[:, :2].mean(), f[:, -2:].mean()]
        if centro > 35 and min(bordes) < 6:
            malos.append(float(k))
    return malos


def comprobar(mp4: Path, mini: Path, duracion: float, prueba: bool, linea=None, vertical: bool = False):
    from .verificar import Resultado, verificar

    ancho, alto = (1080, 1920) if vertical else (1920, 1080)
    rango = (duracion, duracion) if (prueba or vertical) else (480, 600)  # ~9 min (entre 8 y 10); Short: 60 s
    res = verificar(mp4, mini, ancho, alto, 30, duracion, rango=rango,
                    tam_miniatura=(1080, 1920) if vertical else (1280, 720), silencio=True, bucle=False)
    negros = franjas_negras(mp4, ancho, alto)
    res.append(Resultado("Sin franjas negras (el clip llena todo el cuadro)", not negros,
                         "ninguna" if not negros else f"en {', '.join(f'{t:.0f} s' for t in negros[:8])}"))
    mb = mp4.stat().st_size / 1e6
    res.append(Resultado("Tamaño menor de 95 MB", 0 < mb < 95, f"{mb:.1f} MB"))
    if linea is not None and linea.frases:  # la voz llega hasta el final (sin planos mudos de relleno)
        fin_voz = max(ini + loc.duracion for _, loc, ini in linea.frases)
        res.append(Resultado("La voz llega hasta el final", duracion - fin_voz <= 4.0,
                             f"la voz acaba en {fin_voz:.1f} s de {duracion:.1f} s"
                             + ("" if duracion - fin_voz <= 4.0 else ": añade frases al guion")))
    return res

def procesar_uno(g, nombre, destino, salida, generar, renderizar, problemas, avisos_todos):
    try:
        resultado = renderizar(g, salida / g.id, CACHE)
    except ErrorConfig as e:
        problemas.append((nombre, e.errores))
        return
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        problemas.append((nombre, [f"No se pudo hacer {g.id} ({type(e).__name__}: {e})."]))
        return
    fallos = []
    for idioma, r in resultado.items():
        for c in comprobar(r["mp4"], r["miniatura"], r["linea"].duracion, g.modo == "prueba", r["linea"], g.vertical):
            print(f"  [{g.id} {idioma}] {'✅' if c.ok else '❌'} {c.nombre}: {c.detalle}")
            if not c.ok:
                fallos.append(f"[{g.id} {idioma}] El vídeo no pasó '{c.nombre}': {c.detalle}")
    avisos = sorted(set(next(iter(resultado.values()))["avisos"]))
    avisos_todos += [(f"{nombre} ({g.id})", avisos)] if avisos else []
    if fallos:
        problemas.append((nombre, fallos))
        return
    if destino is not None:
        destino.mkdir(parents=True, exist_ok=True)
        for idioma, r in resultado.items():
            n = g.nombre(idioma)
            shutil.copy(r["mp4"], destino / f"{n}.mp4")
            shutil.copy(r["miniatura"], destino / f"{n}_miniatura.png")
            (destino / f"{n}_textos.txt").write_text(generar(g, idioma, r["linea"], r["musica"], r.get("efectos")), encoding="utf-8")
            if r.get("voces"):
                (destino / f"{n}_voces.txt").write_text(r["voces"] + "\n", encoding="utf-8")
        for mp3 in (salida / g.id / "voces").glob("*.mp3"):
            shutil.copy(mp3, destino / mp3.name)  # las muestras de cada voz, para escucharlas
    print(f"✅ {nombre}: hecho {', '.join(g.nombre(i) for i in resultado)}")


def procesar(archivos: list[Path], destino: Path | None, salida: Path, solo_prueba: bool = False, solo: str = "") -> int:
    from .montaje import renderizar
    from .textos import generar

    problemas, avisos_todos = [], []
    for ruta in archivos:
        nombre = os.path.relpath(ruta, RAIZ) if ruta.is_absolute() else str(ruta)
        try:
            original = cargar(ruta)
            if solo_prueba:
                original.modo = "prueba"
        except ErrorConfig as e:
            problemas.append((nombre, e.errores))
            continue
        # Lo que sale de cada guion: el documental (16:9) y sus Shorts verticales (9:16, 60 s), o un Short suelto.
        if original.vertical:
            trabajos = [original]
        else:
            shorts = original.shorts()
            if original.modo == "completo" and len(shorts) < 3:
                avisos_todos.append((nombre, [f"De cada documental salen 3 Shorts y el guion tiene {len(shorts)}: "
                                              "añade bloques == SHORT n | título."]))
            trabajos = [original.largo()] + (shorts[:1] if original.modo == "prueba" else shorts)
        if solo:  # p. ej. «short1»: solo ese vídeo (los demás no se rehacen)
            trabajos = [t for t in trabajos if t.id.endswith(solo) or t.id == solo]
        for g in trabajos:
            procesar_uno(g, nombre, destino, salida, generar, renderizar, problemas, avisos_todos)
    if destino is not None:
        destino.mkdir(parents=True, exist_ok=True)
        todo = problemas + [(n, [f"Aviso: {a}" for a in av]) for n, av in avisos_todos]
        if todo:
            (destino / "ERRORES.txt").write_text(texto_errores(todo), encoding="utf-8")
    return len(problemas)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Documentales largos de Dos Caminos.")
    ap.add_argument("archivos", nargs="*")
    ap.add_argument("--todos", action="store_true")
    ap.add_argument("--destino", default=None)
    ap.add_argument("--salida", default="salida/trabajo")
    ap.add_argument("--solo-validar", action="store_true", help="solo comprueba que los guiones estén bien")
    ap.add_argument("--prueba", action="store_true", help="solo los primeros 60 s")
    ap.add_argument("--solo", default=os.environ.get("DOC_SOLO", ""), help="solo un vídeo: doc01 (documental) o short1")
    args = ap.parse_args(argv)
    archivos = [Path(a) for a in args.archivos if a.strip().endswith(".txt")]
    if args.todos or not archivos:
        archivos = sorted((RAIZ / "episodios").glob("*.txt"))
    archivos = [a for a in archivos if a.exists()]
    if not archivos:
        print("No hay documentales que procesar.")
        return 0
    if args.solo_validar:
        malos = 0
        for a in archivos:
            try:
                g = cargar(a)
                print(f"✅ {a.name}: {len(g.frases())} frases, modo {g.modo}, idiomas {', '.join(g.idiomas)}")
            except ErrorConfig as e:
                malos += 1
                print(f"❌ {e}")
        return 1 if malos else 0
    return 1 if procesar(archivos, Path(args.destino) if args.destino else None, Path(args.salida), args.prueba, args.solo.strip()) else 0


if __name__ == "__main__":
    sys.exit(main())
