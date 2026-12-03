"""Música real con licencia libre para YouTube: Kevin MacLeod (incompetech.com), CC BY 4.0.
Copiado de done-not-perfect y adaptado a los documentales de Dos Caminos.

* La música acompaña lo que pasa: cada sección pide un ambiente y una frase puede cambiarlo («musica: triste»):
  triste en el dolor o la despedida, tensión en el suspense, esperanza cuando algo sale bien…
* La música SOLO cambia en los giros («giro: sí»), en los cambios de ambiente y al empezar una sección; nunca la
  misma canción dos trozos seguidos.
* Entra y sale poco a poco (entra en 1,5 s, se apaga en 3 s, y casi un segundo de respiro antes de la siguiente).
  Solo el primer segundo del vídeo entra de golpe (el gancho ataca).
* Siempre suave y por debajo de la voz.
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
    "triste": ["Heartbreaking", "Sad Trio", "Lasting Hope", "Despair and Triumph", "Bittersweet"],
    "epico": ["Crossing the Chasm", "Ascending the Vale", "Impact Prelude", "Rising Tide", "Heroic Age"],
    "tension": ["Volatile Reaction", "Long Note Four", "Darkest Child", "Hitman"],
    "esperanza": ["Inspired", "Heartwarming", "Dreams Become Real", "Ascending the Vale"],
}
FUNDIDO_SALIDA = 3.0  # se va apagando poco a poco
RESPIRO = 0.9  # casi un segundo sin música antes de la siguiente
FUNDIDO_ENTRADA = 1.5  # entra poco a poco
MIN_TROZO = 4.0  # dos cambios muy seguidos: se queda el primero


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
    """Trozos de música [(inicio, fin)]: la música SOLO cambia en `obligatorios` (giros, cambios de ambiente y
    secciones nuevas). Cada trozo acaba RESPIRO s antes de que empiece el siguiente (casi un segundo sin música).
    (`posibles` ya no se usa: la música no cambia en mitad de una escena.)"""
    inicios = [0.0]
    for p in sorted(obligatorios):
        if duracion - p < MIN_TROZO or p - inicios[-1] < 0.5:
            continue
        if p - inicios[-1] < MIN_TROZO and len(inicios) > 1:
            inicios[-1] = p  # dos cambios muy seguidos (un giro justo antes de un capítulo): manda el segundo
        elif p - inicios[-1] >= MIN_TROZO:
            inicios.append(p)
    return [(a, duracion if k == len(inicios) - 1 else inicios[k + 1] - RESPIRO) for k, a in enumerate(inicios)]


def pieza(cruda: np.ndarray, dur: float, desde: float, golpe: bool, ultimo: bool = False) -> np.ndarray:
    """Un trozo de canción de `dur` s empezando en `desde` s, con fundidos lentos (de golpe solo al empezar el vídeo)."""
    n = max(1, int(round(dur * SR)))
    i0 = int(desde * SR) % max(1, len(cruda) - n) if len(cruda) > n else 0
    x = cruda[i0:i0 + n]
    while len(x) < n:  # canción más corta que el trozo: vuelve a empezar
        x = np.concatenate([x, cruda[: n - len(x)]])
    x = x.copy()
    rms = np.sqrt(np.mean(x ** 2)) + 1e-9
    x *= (0.2 / rms)
    fe = min(len(x), int((0.02 if golpe else FUNDIDO_ENTRADA) * SR))
    fs = min(len(x), int(min(0.4 if ultimo else FUNDIDO_SALIDA, dur * 0.4) * SR))  # la última, hasta el final
    if fe:
        x[:fe] *= np.linspace(0, 1, fe)[:, None]
    if fs:
        x[-fs:] *= (np.linspace(1, 0, fs) ** 1.6)[:, None]  # se apaga poco a poco
    return x
