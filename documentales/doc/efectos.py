"""Efectos de sonido de librerías libres: Wikimedia Commons (solo dominio público, CC0 o CC BY; nunca «NC» ni «SA»).

* En el gancho: un golpe (o el efecto que pida la frase) justo en el primer segundo.
* En los giros: un efecto suave («whoosh» por defecto, o el que pida la frase con «efecto:»).
* Tipos: latido, golpe, whoosh, puerta, telefono, reloj, lluvia.
* Cada efecto se recorta (sin silencio al principio), se limita en duración y se apaga poco a poco.
* Se guardan los créditos (título, autor, licencia y enlace) para la descripción de YouTube.
* Si Commons no responde, el efecto se crea con el programa (sin derechos de nadie) y se avisa.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SR = 48000
API = "https://commons.wikimedia.org/w/api.php"
AGENTE = "dos-caminos-documentales/1.0 (https://github.com/solertemplates/dos-caminos-)"
TIPOS = {  # tipo: (búsquedas en Commons, duración máxima en s, palabras que debe tener el título)
    "latido": (["heartbeat sound", "heart beat", "heartbeat"], 3.0, {"heart", "heartbeat"}),
    "golpe": (["bass drum hit", "timpani hit", "boom impact sound", "bass drum"], 2.5, {"drum", "timpani", "boom", "impact", "hit", "thud"}),
    "whoosh": (["whoosh sound effect", "swoosh", "whoosh"], 1.6, {"whoosh", "swoosh", "woosh", "swish"}),
    "puerta": (["door slam", "door closing", "door close"], 2.0, {"door"}),
    "telefono": (["telephone ring", "phone ringing", "telephone ringing"], 3.0, {"phone", "telephone", "ring"}),
    "reloj": (["clock ticking", "clock tick", "ticking clock"], 3.0, {"clock", "tick", "ticking"}),
    "lluvia": (["rain sound", "rain on window", "rain"], 4.0, {"rain"}),
}
SINONIMOS = {"latidos": "latido", "corazon": "latido", "golpe_grave": "golpe", "impacto": "golpe", "woosh": "whoosh",
             "swoosh": "whoosh", "telefono_suena": "telefono", "teléfono": "telefono", "telefono_que_suena": "telefono",
             "puerta_que_se_cierra": "puerta", "portazo": "puerta", "tictac": "reloj"}
LICENCIAS_OK = re.compile(r"^(cc0|public domain|pd\b|pd-|cc[ -]by[ -]\d|cc[ -]by$)", re.I)


def tipo_de(texto: str) -> str | None:
    t = re.sub(r"[^a-z_]", "", (texto or "").strip().lower().replace(" ", "_").replace("é", "e").replace("ó", "o"))
    t = SINONIMOS.get(t, t)
    return t if t in TIPOS else None


@dataclass
class Efecto:
    audio: np.ndarray  # mono float32 48 kHz
    credito: str  # "" si lo creó el programa


class Efectos:
    def __init__(self, cache: Path, avisos: list | None = None):
        self.cache = cache / "efectos"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.avisos = avisos if avisos is not None else []
        self.creditos: list[str] = []
        self._hechos: dict[str, Efecto] = {}

    def _json(self, params: dict) -> dict:
        url = API + "?" + urllib.parse.urlencode(params)
        f = self.cache / f"api_{hashlib.sha1(url.encode()).hexdigest()[:20]}.json"
        if f.exists():
            return json.loads(f.read_text())
        req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(req, timeout=30) as r:
            datos = json.loads(r.read().decode())
        f.write_text(json.dumps(datos))
        return datos

    def _candidatos(self, tipo: str):
        busquedas, _, palabras = TIPOS[tipo]
        vistos, out = set(), []
        for q in busquedas:
            datos = self._json({"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                                "gsrsearch": f"{q} filetype:audio", "gsrlimit": 25, "prop": "imageinfo",
                                "iiprop": "url|size|mime|extmetadata"})
            for p in (datos.get("query", {}).get("pages", {}) or {}).values():
                titulo = p.get("title", "")
                ii = (p.get("imageinfo") or [{}])[0]
                meta = ii.get("extmetadata", {})
                lic = re.sub(r"<[^>]+>", "", meta.get("LicenseShortName", {}).get("value", "")).strip()
                if titulo in vistos or not ii.get("url") or not LICENCIAS_OK.match(lic) or re.search(r"\b(sa|nc|nd)\b", lic, re.I):
                    continue
                if not ({w for w in re.findall(r"[a-z]+", titulo.lower())} & palabras):
                    continue
                # fuera las grabaciones de alguien DICIENDO la palabra (Lingua Libre, pronunciaciones) y la música
                if re.search(r"^File:LL-|pronunc|\((ita|eng|spa|fra|deu|por|[a-z]{3})\)|spoken|speech|voice|word|"
                             r"song|music|remix|loop|feat\.|\brock\b|dnb|edm|\bmix\b|track|album|beat ?tape|instrumental|–", titulo, re.I):
                    continue
                if (ii.get("size") or 0) > 1_500_000:  # un efecto es corto; un archivo grande suele ser una canción
                    continue
                vistos.add(titulo)
                autor = " ".join(re.sub(r"<[^>]+>", " ", meta.get("Artist", {}).get("value", "")).split()) or "autor desconocido"
                pagina = ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(titulo)}"
                out.append((ii.get("size") or 0, titulo, ii["url"], lic, autor, pagina))
        return sorted(out)  # los más ligeros primero (efectos cortos)

    def _bajar(self, url: str) -> np.ndarray:
        f = self.cache / f"sfx_{hashlib.sha1(url.encode()).hexdigest()[:20]}.f32"
        if not f.exists():
            req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=60) as r:
                datos = r.read()
            dec = subprocess.run(["ffmpeg", "-v", "error", "-i", "-", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                                 input=datos, capture_output=True, check=True)
            np.frombuffer(dec.stdout, np.float32).tofile(f)
            time.sleep(0.3)
        return np.fromfile(f, np.float32)

    def efecto(self, tipo: str) -> Efecto:
        if tipo in self._hechos:
            return self._hechos[tipo]
        if tipo == "riser":  # el «riser» de la transición a la tensión: lo hace el programa (sube justo hasta el golpe)
            self._hechos[tipo] = Efecto(riser(), "")
            return self._hechos[tipo]
        maximo = TIPOS[tipo][1]
        hecho = None
        try:
            for _, titulo, url, lic, autor, pagina in self._candidatos(tipo)[:6]:
                try:
                    x = recortar(self._bajar(url), maximo)
                except Exception:  # noqa: BLE001
                    continue
                if x is None:
                    continue
                nombre = re.sub(r"^File:|\.\w+$", "", titulo)
                hecho = Efecto(x, f"\"{nombre}\" — {autor} — {lic} — {pagina}")
                break
        except Exception as e:  # noqa: BLE001
            self.avisos.append(f"Wikimedia Commons no respondió para el efecto «{tipo}» ({type(e).__name__}).")
        if hecho is None:
            self.avisos.append(f"Efecto «{tipo}»: no se encontró en Commons con licencia libre; se creó con el programa.")
            hecho = Efecto(sintetico(tipo, maximo), "")
        if hecho.credito and hecho.credito not in self.creditos:
            self.creditos.append(hecho.credito)
        self._hechos[tipo] = hecho
        return hecho


def recortar(x: np.ndarray, maximo: float) -> np.ndarray | None:
    """Sin silencio al principio, como mucho `maximo` s, apagándose poco a poco; pico a 1."""
    if len(x) < SR * 0.15:
        return None
    fuerte = np.nonzero(np.abs(x) > 0.02 * (np.max(np.abs(x)) + 1e-9))[0]
    if not len(fuerte):
        return None
    x = x[max(0, fuerte[0] - int(0.01 * SR)):]
    x = x[: int(maximo * SR)].copy()
    fs = min(len(x), int(min(0.6, maximo * 0.35) * SR))
    x[-fs:] *= np.linspace(1, 0, fs) ** 1.5
    return (x / (np.max(np.abs(x)) + 1e-9)).astype(np.float32)


def riser(dur: float = 1.4) -> np.ndarray:
    """Tono grave de fondo + un barrido que sube (de 150 a 1.400 Hz) y un ruido que crece; acaba seco (en el golpe)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    fase = 2 * np.pi * np.cumsum(150 * (1400 / 150) ** u) / SR
    rnd = np.random.default_rng(11)
    k = int(0.002 * SR)
    ruido = np.convolve(rnd.standard_normal(n), np.ones(k) / k, "same")
    grave = 0.5 * np.sin(2 * np.pi * 55 * t)
    x = (0.6 * np.sin(fase) + 1.6 * ruido) * u ** 2.2 + grave * (0.4 + 0.6 * u)
    x[-int(0.01 * SR):] *= np.linspace(1, 0, int(0.01 * SR))
    return (x / (np.max(np.abs(x)) + 1e-9)).astype(np.float32)


def sintetico(tipo: str, dur: float) -> np.ndarray:
    """Por si Commons falla: el efecto hecho con el programa (latido, golpe grave, whoosh…)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    rnd = np.random.default_rng(7)

    def golpe(t0, f=55.0, caida=7.0):
        u = np.clip(t - t0, 0, None)
        return np.where(t >= t0, np.sin(2 * np.pi * f * u * (1 + 0.6 * np.exp(-u * 20))) * np.exp(-u * caida), 0)

    if tipo == "latido":
        x = sum(golpe(a, 48, 14) + 0.7 * golpe(a + 0.28, 44, 16) for a in np.arange(0, dur - 0.4, 0.85))
    elif tipo == "golpe":
        x = golpe(0, 42, 3.2) + 0.25 * rnd.standard_normal(n) * np.exp(-t * 30)
    elif tipo in ("whoosh", "lluvia"):
        ruido = rnd.standard_normal(n)
        env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2 if tipo == "whoosh" else np.ones(n) * 0.5
        k = int(0.004 * SR)
        x = np.convolve(ruido, np.ones(k) / k, "same") * env * 3
    elif tipo == "puerta":
        x = golpe(0.05, 70, 9) + 0.4 * rnd.standard_normal(n) * np.exp(-t * 40)
    elif tipo == "telefono":
        on = ((t % 2.0) < 1.0).astype(np.float32)
        x = (np.sin(2 * np.pi * 440 * t) + np.sin(2 * np.pi * 480 * t)) * on * 0.5
    else:  # reloj
        x = sum(np.where(t >= a, rnd.standard_normal(n) * np.exp(-np.clip(t - a, 0, None) * 200), 0)
                for a in np.arange(0, dur, 0.5))
    x = np.asarray(x, np.float32)
    return recortar(x, dur) if np.max(np.abs(x)) > 0 else np.zeros(n, np.float32)
