"""Voces: Edge TTS (voces neuronales de Microsoft, gratis y sin clave). Copiado de done-not-perfect y adaptado.

* Dos voces: el NARRADOR principal y una voz FEMENINA para los personajes y los momentos clave (campo «voz: mujer»).
* Español: el narrador se elige comparando es-US-AlonsoNeural y es-MX-JorgeNeural con el mismo texto: se queda la
  que habla de forma más natural y ágil (más palabras por minuto al hablar, sin alargar las pausas). La comparación
  y las dos muestras se guardan para escucharlas (voces_comparacion.txt y voz_<nombre>.mp3).
* Velocidad ajustada sola a unas 168 palabras por minuto (que no suene lenta).
* Devuelve el audio de cada frase y el momento exacto de cada palabra (para los subtítulos).
* Si una voz falla, se usa otra de respaldo y se avisa. Todo se guarda en caché.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SR = 48000
CANDIDATOS_NARRADOR = {"es": ["es-US-AlonsoNeural", "es-MX-JorgeNeural"], "en": ["en-US-AndrewNeural", "en-US-BrianNeural"]}
VOZ_MUJER = {"es": ["es-MX-DaliaNeural", "es-US-PalomaNeural", "es-ES-ElviraNeural"], "en": ["en-US-AvaNeural", "en-US-EmmaNeural"]}  # Dalia: la fijada
OBJETIVO_PPM = 150  # palabras por minuto: ritmo natural de documental
MAX_ACELERAR = 5  # % como mucho: la voz nunca se acelera de más (suena natural)
PAUSA = 0.65  # segundos de pausa real entre frases
PAUSA_GIRO = 1.2  # silencio antes de un giro (deja respirar y crea tensión)
MUESTRA = {
    "es": "Dos hermanos. El mismo avión. El mismo país nuevo. Uno llamó a su madre cada domingo, aunque doliera. "
          "El otro esperó el momento perfecto. Diez años después, solo uno de ellos sabía lo que había pasado de verdad.",
    "en": "Two brothers. The same plane. The same new country. One called his mother every Sunday, even when it hurt. "
          "The other waited for the perfect moment. Ten years later, only one of them knew what had really happened.",
}


MUESTRA_MUJER = {
    "es": "Hijo… ¿por qué nunca llamaste? Yo te esperaba cada domingo, al lado del teléfono, con la cena caliente.",
    "en": "Son… why didn't you ever call? I waited for you every Sunday, next to the phone, with dinner still warm.",
}


@dataclass
class Locucion:
    audio: np.ndarray  # mono float32 a 48 kHz
    palabras: list[tuple[str, float, float]]  # (palabra, inicio, fin) en segundos
    motor: str  # "edge:<voz>"

    @property
    def duracion(self) -> float:
        return len(self.audio) / SR


def _decodificar(datos: bytes) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", "-", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                       input=datos, capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).copy()


def _recortar(audio: np.ndarray, palabras, umbral=0.006):
    """Quita el silencio del principio y del final y reajusta los tiempos de las palabras."""
    fuerte = np.nonzero(np.abs(audio) > umbral)[0]
    if not len(fuerte):
        return audio, palabras
    i0 = max(0, fuerte[0] - int(0.03 * SR))
    i1 = min(len(audio), fuerte[-1] + int(0.08 * SR))
    d = i0 / SR
    return audio[i0:i1], [(w, max(0.0, a - d), max(0.0, b - d)) for w, a, b in palabras]


async def _edge(texto: str, voz: str, velocidad: str):
    import edge_tts

    com = edge_tts.Communicate(texto, voz, rate=velocidad, boundary="WordBoundary")
    audio = bytearray()
    palabras = []
    async for trozo in com.stream():
        if trozo["type"] == "audio":
            audio += trozo["data"]
        elif trozo["type"] == "WordBoundary":
            ini = trozo["offset"] / 1e7
            palabras.append((trozo["text"], ini, ini + trozo["duration"] / 1e7))
    if not audio:
        raise RuntimeError("Edge TTS no devolvió audio")
    return bytes(audio), palabras


def edge_bruto(texto: str, voz: str, velocidad: str = "+0%"):
    return asyncio.run(_edge(texto, voz, velocidad))


def edge(texto: str, voz: str, velocidad: str = "+0%") -> Locucion:
    datos, palabras = edge_bruto(texto, voz, velocidad)
    audio, palabras = _recortar(_decodificar(datos), palabras)
    return Locucion(audio, palabras, f"edge:{voz}")


def repartir(texto: str, duracion: float) -> list[tuple[str, float, float]]:
    """Tiempos aproximados de cada palabra (proporcionales a sus letras)."""
    palabras = texto.split()
    pesos = [len(re.sub(r"\W", "", w)) + 2 for w in palabras]
    total = sum(pesos) or 1
    t, out = 0.0, []
    for w, p in zip(palabras, pesos):
        d = duracion * p / total
        out.append((w, t, t + d))
        t += d
    return out


def comparar_narradores(idioma: str, cache: Path, carpeta_muestras: Path | None = None) -> tuple[str, str]:
    """Lee el mismo texto con cada narrador candidato y elige el más natural y ágil.

    Ágil = más palabras por minuto mientras habla (sin contar las pausas); natural = pausas entre frases
    ni largas ni inexistentes (entre 0,2 y 0,7 s de media). Devuelve (voz elegida, informe).
    """
    texto = MUESTRA[idioma]
    lineas, mejor = [], None
    for voz in CANDIDATOS_NARRADOR[idioma]:
        try:
            datos, pal = edge_bruto(texto, voz)
        except Exception as e:  # noqa: BLE001
            lineas.append(f"{voz}: no respondió ({type(e).__name__}).")
            continue
        if carpeta_muestras is not None:
            carpeta_muestras.mkdir(parents=True, exist_ok=True)
            (carpeta_muestras / f"voz_{voz}.mp3").write_bytes(datos)
        audio, pal = _recortar(_decodificar(datos), pal)
        dur = len(audio) / SR
        habla = sum(b - a for _, a, b in pal) or dur
        huecos = [pal[i + 1][1] - pal[i][2] for i in range(len(pal) - 1)]
        pausas = [h for h in huecos if h > 0.2]
        media = sum(pausas) / len(pausas) if pausas else 0.0
        ppm_total, ppm_habla = len(pal) / dur * 60, len(pal) / habla * 60
        natural = 1.0 if 0.2 <= media <= 0.7 else 0.85
        nota = ppm_habla * natural + 0.3 * ppm_total
        lineas.append(f"{voz}: {ppm_total:.0f} palabras/min en total, {ppm_habla:.0f} al hablar, pausa media {media:.2f} s → nota {nota:.0f}")
        if mejor is None or nota > mejor[0]:
            mejor = (nota, voz)
    if mejor is None:
        raise RuntimeError("Edge TTS no respondió con ningún narrador: " + "; ".join(lineas))
    lineas.append(f"Elegida: {mejor[1]} (la más natural y ágil). Después se ajusta la velocidad a ~{OBJETIVO_PPM} palabras/min.")
    return mejor[1], "\n".join(lineas)


class Narrador:
    """Sintetiza frases con caché, calibra la velocidad y recuerda si tuvo que usar una voz de respaldo."""

    def __init__(self, idioma: str, cache: Path, voz: str, respaldo: list[str]):
        self.idioma = idioma
        self.cache = cache / "voz"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.velocidad = "+0%"
        self.avisos: list[str] = []
        self.voz = voz
        self.respaldo = [v for v in respaldo if v != voz]

    def _clave(self, texto, voz, vel):
        return hashlib.sha1(f"{voz}|{vel}|{texto}".encode()).hexdigest()[:20]

    def decir(self, texto: str) -> Locucion:
        ultimo = None
        for voz in [self.voz] + self.respaldo:
            k = self._clave(texto, voz, self.velocidad)
            wav, meta = self.cache / f"{k}.f32", self.cache / f"{k}.json"
            if wav.exists() and meta.exists():
                m = json.loads(meta.read_text())
                return Locucion(np.fromfile(wav, np.float32), [tuple(x) for x in m["palabras"]], m["motor"])
            for intento in range(3):
                try:
                    loc = edge(texto, voz, self.velocidad)
                    loc.audio.astype(np.float32).tofile(wav)
                    meta.write_text(json.dumps({"palabras": loc.palabras, "motor": loc.motor}))
                    if voz != self.voz:
                        self.avisos.append(f"La voz {self.voz} falló; se usó {voz}.")
                    return loc
                except Exception as e:  # noqa: BLE001 — red o servicio: se reintenta y luego se pasa al respaldo
                    ultimo = e
                    time.sleep(2 + 3 * intento)
        raise RuntimeError(f"Edge TTS falló con todas las voces ({type(ultimo).__name__}: {ultimo}).")

    def calibrar(self, frases: list[str]):
        """Velocidad natural: se ajusta hacia unas 150 palabras por minuto, pero nunca más de un +5 %."""
        # se mide con frases normales de la historia (sin comillas ni puntos suspensivos, que alargan las pausas)
        limpias = [re.sub(r"[\"«»“”…]|\.\.\.", " ", f) for f in frases]
        muestra = " ".join(limpias[:6]) or MUESTRA[self.idioma]
        if len(muestra.split()) < 20:
            muestra = (muestra + " " + MUESTRA[self.idioma]).strip()
        loc = self.decir(muestra)
        palabras = len(muestra.split())
        ppm = palabras / max(0.5, loc.duracion) * 60
        pct = int(round((OBJETIVO_PPM * 1.06 / ppm - 1) * 100))  # +6 %: las pausas entre frases también cuentan
        pct = max(-10, min(MAX_ACELERAR, pct))
        self.velocidad = f"{pct:+d}%"
        return ppm, self.velocidad


def muestras_mujer(idioma: str, carpeta: Path) -> str:
    """Graba la misma frase con cada voz femenina candidata (voz_mujer_<voz>.mp3) para elegir la más cálida."""
    carpeta.mkdir(parents=True, exist_ok=True)
    lineas = []
    for voz in VOZ_MUJER[idioma]:
        try:
            datos, _ = edge_bruto(MUESTRA_MUJER[idioma], voz)
            (carpeta / f"voz_mujer_{voz}.mp3").write_bytes(datos)
            lineas.append(f"Muestra femenina: voz_mujer_{voz}.mp3")
        except Exception as e:  # noqa: BLE001
            lineas.append(f"{voz}: no respondió ({type(e).__name__}).")
    return "\n".join(lineas)
