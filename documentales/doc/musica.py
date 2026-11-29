"""Música real con licencia libre para YouTube: Kevin MacLeod (incompetech.com), CC BY 4.0.
Copiado de done-not-perfect y adaptado a los documentales de Dos Caminos.

* Cada sección pide un ambiente (suspense, intriga, emotivo, tensión, esperanza, épico).
* La música va por TROZOS de 20 s como mucho; cada trozo empieza justo en un giro («giro: sí») o en una escena
  nueva (sección o frase), y no se repite la misma canción dos trozos seguidos.
* Transiciones lentas: cada trozo se va apagando poco a poco (3 s) y hay casi un segundo de respiro (0,9 s)
  antes de que entre el siguiente.
* El gancho: suspense y a buen volumen. Después, más suave y siempre por debajo de la voz.
* Solo se genera el texto de créditos (va en la descripción de YouTube, _textos.txt).
"""
from __future__ import annotations

import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

SR = 48000
URL = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/{}.mp3"
CANCIONES = {
    "suspense": ["Hitman", "Volatile Reaction", "Long Note Three", "Dark Times", "Ossuary 6 - Air"],
    "intriga": ["Cipher", "Sneaky Snitch", "Investigations", "Hitman"],
    "emotivo": ["Heartwarming", "Dreams Become Real", "Inspired", "Touching Moments Two - Higher"],
    "epico": ["Crossing the Chasm", "Ascending the Vale", "Impact Prelude", "Rising Tide", "Heroic Age"],
    "tension": ["Volatile Reaction", "Long Note Four", "Darkest Child", "Hitman"],
    "esperanza": ["Inspired", "Heartwarming", "Dreams Become Real", "Ascending the Vale"],
}
MAX_TROZO = 20.0  # ninguna música dura más de 20 s
FUNDIDO_SALIDA = 3.0  # se va apagando poco a poco
RESPIRO = 0.9  # casi un segundo sin música antes de la siguiente
FUNDIDO_ENTRADA = 0.5


def credito(titulo: str) -> str:
    return (f"\"{titulo}\" Kevin MacLeod (incompetech.com)\n"
            "Licensed under Creative Commons: By Attribution 4.0 License\nhttp://creativecommons.org/licenses/by/4.0/")


class Discoteca:
    def __init__(self, cache: Path):
        self.cache = cache / "musica"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.usadas: list[str] = []
        self.fallos: list[str] = []
        self._audio: dict[str, np.ndarray] = {}

    def _descargar(self, titulo: str) -> Path | None:
        destino = self.cache / f"{titulo}.mp3"
        if destino.exists() and destino.stat().st_size > 100_000:
            return destino
        url = URL.format(urllib.parse.quote(titulo))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "dos-caminos-documentales/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                datos = r.read()
            if len(datos) < 100_000 or not (datos[:3] == b"ID3" or datos[:2] == b"\xff\xfb"):
                raise ValueError("no es un MP3")
            destino.write_bytes(datos)
            return destino
        except Exception as e:  # noqa: BLE001
            self.fallos.append(f"{titulo}: {e}")
            return None

    def cancion(self, ambiente: str, evitar: str | None = None) -> tuple[np.ndarray, str]:
        """(audio estéreo, título) de ese ambiente: primero las no usadas; nunca la misma que el trozo anterior."""
        orden = CANCIONES[ambiente] + [t for v in CANCIONES.values() for t in v]
        nuevas = [t for t in orden if t not in self.usadas and t != evitar]
        repetidas = [t for t in CANCIONES[ambiente] if t != evitar]
        for titulo in dict.fromkeys(nuevas + repetidas):
            if titulo in self._audio:
                self.usadas.append(titulo)
                return self._audio[titulo], titulo
            ruta = self._descargar(titulo)
            if ruta is None:
                continue
            self._audio[titulo] = leer(ruta)
            self.usadas.append(titulo)
            return self._audio[titulo], titulo
        raise RuntimeError("No se pudo descargar música de incompetech.com: " + "; ".join(self.fallos[-4:]))


def leer(ruta: Path) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()


def trozos(obligatorios: list[float], posibles: list[float], duracion: float) -> list[tuple[float, float]]:
    """Trozos de música [(inicio, fin)] de 20 s como mucho.

    * obligatorios: donde la música TIENE que cambiar (giros y secciones nuevas);
    * posibles: donde puede cambiar si hace falta para no pasar de 20 s (el principio de cada frase = escena nueva).
    Cada trozo acaba RESPIRO s antes de que empiece el siguiente (casi un segundo sin música).
    """
    obl = sorted(p for p in obligatorios if 0.5 < p < duracion - 1.0)
    pos = sorted(p for p in posibles if 0.5 < p < duracion - 1.0)
    largo = MAX_TROZO + RESPIRO
    inicios, a = [], 0.0
    while a < duracion - 1.0:
        inicios.append(a)
        sig = next((p for p in obl if p > a + 4.0), None)  # (dos cambios muy seguidos: se queda el primero)
        if sig is not None and sig - a <= largo:
            a = sig
            continue
        resto = duracion - a
        if resto <= MAX_TROZO:  # lo que queda cabe en un trozo: es el último
            break
        cand = [p for p in pos if a + 8.0 <= p <= a + largo and duracion - p >= 4.0]
        a = cand[-1] if cand else a + min(largo, resto / 2 + RESPIRO / 2)
    out = []
    for k, a in enumerate(inicios):
        fin = duracion if k == len(inicios) - 1 else inicios[k + 1] - RESPIRO
        out.append((a, min(fin, a + MAX_TROZO)))
    return out


def pieza(cruda: np.ndarray, dur: float, desde: float, gancho: bool, ultimo: bool = False) -> np.ndarray:
    """Un trozo de canción de `dur` s empezando en `desde` s, con fundidos (entrada corta, salida larga)."""
    n = max(1, int(round(dur * SR)))
    i0 = int(desde * SR) % max(1, len(cruda) - n) if len(cruda) > n else 0
    x = cruda[i0:i0 + n]
    if len(x) < n:
        x = np.concatenate([x, np.zeros((n - len(x), 2), np.float32)])
    x = x.copy()
    rms = np.sqrt(np.mean(x ** 2)) + 1e-9
    x *= (0.2 / rms)
    fe = min(len(x), int((0.05 if gancho else FUNDIDO_ENTRADA) * SR))
    fs = min(len(x), int(min(0.4 if ultimo else FUNDIDO_SALIDA, dur * 0.4) * SR))  # la última, hasta el final
    if fe:
        x[:fe] *= np.linspace(0, 1, fe)[:, None]
    if fs:
        x[-fs:] *= (np.linspace(1, 0, fs) ** 1.6)[:, None]  # se apaga poco a poco
    return x
