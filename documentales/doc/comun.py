"""Piezas comunes (copiadas de done-not-perfect: config, plantillas, audio, variedad, publicar)."""
from __future__ import annotations

import datetime as dt
import hashlib
import re
import unicodedata
import wave
from pathlib import Path

import numpy as np

SR = 48000
_COMILLAS = {"“": '"', "”": '"', "„": '"', "«": '"', "»": '"', "‘": "'", "’": "'", " ": " ", " ": " ", " ": " "}


class ErrorConfig(Exception):
    """El guion no es válido. `errores` contiene cada problema."""

    def __init__(self, errores: list[str], archivo: str | None = None):
        self.errores = errores
        cabecera = f"El archivo '{archivo}' no es válido" if archivo else "La configuración no es válida"
        lineas = "\n".join(f"  - {e}" for e in errores)
        super().__init__(f"{cabecera} ({len(errores)} error(es)):\n{lineas}")


def normalizar(texto: str) -> str:
    """Comillas curvas (las del teclado del iPhone) → rectas; espacios raros → normales."""
    for a, b in _COMILLAS.items():
        texto = texto.replace(a, b)
    return texto


def clave(nombre: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", sin_tildes.lower()).strip("_")


def numero(texto: str, sal: str = "") -> int:
    """Número estable (no cambia entre ejecuciones, a diferencia de hash())."""
    return int(hashlib.sha1(f"{sal}:{texto}".encode()).hexdigest()[:12], 16)


def guardar_wav(ruta: Path, x: np.ndarray) -> None:
    datos = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(datos.tobytes())


def texto_errores(problemas: list[tuple[str, list[str]]]) -> str:
    fecha = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    solo_avisos = all(e.startswith("Aviso:") for _, errores in problemas for e in errores)
    if solo_avisos:  # el vídeo se hizo bien: son solo avisos para revisar
        lineas = ["El documental se hizo bien. Solo hay estos avisos (no hace falta corregir nada):", ""]
        for archivo, errores in problemas:
            lineas.append(f"Archivo: {archivo}")
            lineas += [f"  {i}. {e[len('Aviso:'):].strip()}" for i, e in enumerate(errores, 1)]
            lineas.append("")
        return "\n".join(lineas)
    lineas = ["Hay que corregir algo antes de poder hacer el documental.", ""]
    for archivo, errores in problemas:
        lineas.append(f"Archivo: {archivo}")
        for i, e in enumerate(errores, 1):
            lineas.append(f"  {i}. {e}")
        lineas.append("")
    lineas += [
        "Cómo arreglarlo:",
        "  1. En github.com abre el archivo de arriba (carpeta documentales/episodios) y pulsa el lápiz (Editar).",
        "  2. Corrige lo que dice cada punto.",
        "  3. Guarda (Commit changes). El documental se vuelve a hacer solo.",
        "  Las comillas curvas del iPhone (“ ”) se aceptan.",
        "",
        f"(Comprobado el {fecha}.)",
    ]
    return "\n".join(lineas) + "\n"
