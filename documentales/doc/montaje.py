"""Montaje del documental (copiado de done-not-perfect y adaptado a Dos Caminos).

1. Voz: cada frase se sintetiza con el narrador o con la voz femenina (con el tiempo de cada palabra).
2. Clips: cada frase se parte en trozos de 3-5 s y cada trozo lleva un clip distinto que
   muestra lo que dice la voz (los mismos clips en inglés y en español).
3. Cada trozo se etaloniza igual (balance de blancos y brillo normalizados + la misma LUT de
   cine, cálida y contrastada) y lleva un movimiento suave de cámara (zoom lento, a velocidad normal).
4. Encima: subtítulos grandes palabra a palabra (verde = logros y hábitos buenos, rojo = deudas y hábitos
   malos, amarillo = riesgos, el resto blanco), títulos de capítulo con letra fina y minimalista (estilo
   Netflix, nunca Arial), franjas finas de cine, viñeta MUY suave y grano ligero. El mismo filtro en todo el vídeo.
5. Audio: voz + música real por trozos de 20 s como mucho (ver musica.py), siempre por debajo de la voz.
"""
from __future__ import annotations

import json
import math
import multiprocessing as mp
import os
import random
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .clips import Buscador, sondear
from .comun import guardar_wav
from .guion import Guion
from .musica import Discoteca, pieza, trozos
from .efectos import Efectos
from .voz import CANDIDATOS_NARRADOR, PAUSA, PAUSA_GIRO, SR, VOZ_MUJER, Narrador, comparar_narradores, muestras_mujer

ANCHO, ALTO, FPS = 1920, 1080, 30
MARGEN = 1.10  # el clip se decodifica un 10 % más grande para poder moverse sin bordes
PAUSA_CAPITULO = 2.6  # silencio de voz (solo música) para el título del capítulo
DUR_PRUEBA = 60.0
# Sin franjas negras: cada clip se amplía y se recorta para llenar TODO el cuadro (nunca se rellena con negro).
MAX_PLANO = 4.0  # se cambia de plano cada 2-4 s (nada de tiempos muertos)


def poner_formato(vertical: bool):
    """1920x1080 (documental) o 1080x1920 (Short vertical). Cambia el tamaño, los subtítulos y su altura."""
    global ANCHO, ALTO, MAX_LETRAS, Y_SUB, TAM_SUB
    if vertical:
        ANCHO, ALTO, MAX_LETRAS, TAM_SUB = 1080, 1920, 20, 72
        Y_SUB = 1400  # fija, por encima de los botones de YouTube Shorts
    else:
        ANCHO, ALTO, MAX_LETRAS, TAM_SUB = 1920, 1080, 34, 76
        Y_SUB = ALTO - 96
COLORES_ASS = {"verde": "&H6EFF3C&", "rojo": "&H3C28FF&", "amarillo": "&H00D6FF&"}
TEXTOS = {
    "en": {"capitulo": "CHAPTER", "anio": "YEAR", "sigue": "To be continued…", "avance": "NEXT EPISODE"},
    "es": {"capitulo": "CAPÍTULO", "anio": "AÑO", "sigue": "Continuará…", "avance": "PRÓXIMO EPISODIO"},
}


# ================================================================== COLOR
def curva_cine() -> np.ndarray:
    """LUT propia de Dos Caminos (la misma en todo el vídeo), distinta de la de done-not-perfect:
    cálida y emotiva, como luz de tarde en casa. Contraste suave (no duro), negros cálidos color café en vez de
    sombras frías, medios dorados y altas luces color crema (menos azul). Devuelve 3 tablas de 256 valores."""
    x = np.linspace(0, 1, 256)
    s = x + 0.2 * (x * x * (3 - 2 * x) - x)  # curva en S suave
    medio = np.sin(np.pi * x)  # pesa en los tonos medios
    r = np.clip(0.06 + 0.94 * s + 0.035 * medio, 0, 1)
    g = np.clip(0.042 + 0.95 * s + 0.012 * medio, 0, 1)
    b = np.clip(0.032 + 0.885 * s - 0.03 * medio, 0, 1)
    return np.stack([r, g, b])


CINE = curva_cine()
# Un toque de sepia (12 %): une los colores de clips distintos y les da el tono cálido de recuerdo familiar.
_SEPIA = np.array([[0.393, 0.769, 0.189], [0.349, 0.686, 0.168], [0.272, 0.534, 0.131]], np.float32)
MEZCLA = (0.88 * np.eye(3, dtype=np.float32) + 0.12 * _SEPIA).astype(np.float32)


def tablas_clip(muestra: np.ndarray) -> list[np.ndarray]:
    """Tablas (una por canal) que normalizan el clip y aplican la LUT de cine.

    * balance de blancos: 60 % del 'mundo gris' (los canales se acercan a su media común);
    * brillo y contraste: la luminancia media va a 0,46 y la desviación a 0,22 (con límites).
    """
    m = muestra.reshape(-1, 3).astype(np.float32) / 255
    medias = m.mean(0) + 1e-4
    gris = medias.mean()
    wb = 1 + 0.6 * (gris / medias - 1)
    luma = (m * wb) @ np.array([0.2126, 0.7152, 0.0722])
    mu, sd = float(luma.mean()), float(luma.std()) + 1e-4
    k = float(np.clip(0.22 / sd, 0.8, 1.45))
    x = np.linspace(0, 1, 256)
    tablas = []
    for c in range(3):
        v = np.clip((x * wb[c] - mu) * k + 0.46, 0, 1)
        tablas.append(np.clip(np.interp(v, np.linspace(0, 1, 256), CINE[c]) * 255 + 0.5, 0, 255).astype(np.uint8))
    return tablas


def etalonar(img: np.ndarray, tablas) -> np.ndarray:
    try:
        import cv2

        return cv2.transform(cv2.LUT(img, np.stack(tablas, axis=-1).reshape(256, 1, 3)), MEZCLA)
    except ImportError:
        pass
    out = np.empty_like(img)
    for c in range(3):
        out[..., c] = np.take(tablas[c], img[..., c])
    return np.clip(out.astype(np.float32) @ MEZCLA.T + 0.5, 0, 255).astype(np.uint8)


# ================================================================== LÍNEA DE TIEMPO
@dataclass
class Trozo:
    inicio: float
    dur: float
    frase: int  # índice de la frase
    n: int  # número de trozo dentro de la frase


@dataclass
class Linea:
    idioma: str
    frases: list  # (frase, locucion, inicio)
    trozos: list[Trozo]
    titulos: list  # (inicio, texto1, texto2)
    duracion: float
    secciones: list  # (inicio, ambiente de música, tipo de sección)
    giros: list = None  # segundos donde hay un giro (la música cambia ahí)


def partir(span: float) -> list[float]:
    """Planos de 2 a 4 s (cambio de plano cada 2-4 s)."""
    n = max(1, math.ceil(span / MAX_PLANO - 1e-9))
    return [span / n] * n


def linea_de_tiempo(g: Guion, idioma: str, narradores: dict, hasta: float | None, pausa_extra: float = 0.0) -> Linea:
    """Línea de tiempo. En la prueba (duración fija), si la última frase que cabe acaba antes del final, se reparte
    lo que sobra entre las pausas (pausas algo más largas, nunca planos mudos al final)."""
    ln = _linea(g, idioma, narradores, hasta, pausa_extra)
    if hasta is not None and not pausa_extra and ln.frases:
        fin_voz = max(ini + loc.duracion for _, loc, ini in ln.frases)
        hueco = hasta - 1.5 - fin_voz
        if hueco > 0.3:
            extra = min(0.6, hueco / len(ln.frases))
            otra = _linea(g, idioma, narradores, hasta, extra)
            if len(otra.frases) == len(ln.frases):
                return otra
    return ln


def _linea(g: Guion, idioma: str, narradores: dict, hasta: float | None, pausa_extra: float) -> Linea:
    t = 0.0
    frases, trozos, titulos, secciones, giros = [], [], [], [], []
    todas = g.frases()
    for si, sec in enumerate(g.secciones):
        secciones.append((t, sec.musica, sec.tipo))
        for fi, f in enumerate(sec.frases):
            loc = narradores[f.voz].decir(f.limpio(idioma))  # narrador o voz femenina
            extra = PAUSA_GIRO if (f.giro and frases and fi > 0) else 0.0  # silencio antes del giro
            if fi == 0 and sec.tipo == "capitulo":
                tx = TEXTOS[idioma]
                titulos.append((t, f"{tx['capitulo']} {sec.numero}", sec.titulo[idioma].upper(), sec.rotulo))
                extra += PAUSA_CAPITULO
            elif fi == 0 and sec.tipo == "avance":
                siguiente = g.cabecera.get(f"siguiente_{idioma}", "")
                titulos.append((t, TEXTOS[idioma]["avance"], siguiente.upper(), ""))
                extra += PAUSA_CAPITULO
            span = extra + loc.duracion + PAUSA + pausa_extra
            if hasta is not None and t + span > hasta - 0.2:
                return _rellenar(Linea(idioma, frases, trozos, titulos, hasta, secciones, giros), t, todas)
            if f.giro:
                giros.append(t + extra * 0.6)  # la música cambia en el silencio, justo antes de la frase
            if f.musica and fi > 0:  # cambio de ambiente: la música acompaña lo que pasa
                secciones.append((t + extra * 0.6, f.musica, sec.tipo))
            elif f.musica and fi == 0:
                secciones[-1] = (secciones[-1][0], f.musica, sec.tipo)
            frases.append((f, loc, t + extra))
            for k, d in enumerate(partir(span)):
                trozos.append(Trozo(t + sum(partir(span)[:k]), d, todas.index(f), k))
            t += span
    if hasta is not None:
        return _rellenar(Linea(idioma, frases, trozos, titulos, hasta, secciones, giros), t, todas)
    return Linea(idioma, frases, trozos, titulos, t + 1.5, secciones, giros)


def _rellenar(ln: Linea, t: float, todas) -> Linea:
    """Prueba de duración fija: lo que sobra hasta el final son planos nuevos de la última frase."""
    if t < ln.duracion - 1e-3 and ln.frases:
        fi = todas.index(ln.frases[-1][0])
        resto = ln.duracion - t
        if resto < 1.5 and ln.trozos:  # poco: se alarga el último plano
            ln.trozos[-1].dur += resto
            return ln
        n0 = len([x for x in ln.trozos if x.frase == fi])
        for j, d in enumerate(partir(resto)):
            ln.trozos.append(Trozo(t + j * d, d, fi, n0 + j))
    return ln


# ================================================================== VÍDEO
def _render_trozo(args):
    ruta, desde, dur, salida, semilla, n, entrada, destello = args
    rnd = random.Random(semilla)
    w, h = int(ANCHO * MARGEN) // 2 * 2, int(ALTO * MARGEN) // 2 * 2
    muestra = _leer(ruta, desde + dur / 2, w // 4, h // 4, 1)
    tablas = tablas_clip(muestra[0])
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{desde:.3f}", "-i", str(ruta), "-t", f"{dur + 0.5:.3f}", "-an", "-vf",
           f"fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    lector = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                            f"{ANCHO}x{ALTO}", "-framerate", str(FPS), "-i", "-", "-c:v", "libx264", "-preset",
                            "ultrafast", "-crf", "10", "-pix_fmt", "yuv420p", str(salida)], stdin=subprocess.PIPE)
    acerca = rnd.random() < 0.6
    z0, z1 = (1.0, 1.065) if acerca else (1.065, 1.0)
    px, py = rnd.uniform(-1, 1), rnd.uniform(-0.6, 0.6)
    if entrada:  # el primer plano del gancho: zoom lento hacia dentro, centrado
        z0, z1, px, py = 1.0, 1.09, 0.0, 0.0
    ultimo = None
    for i in range(n):
        datos = lector.stdout.read(w * h * 3)
        if len(datos) == w * h * 3:
            ultimo = np.frombuffer(datos, np.uint8).reshape(h, w, 3)
        if ultimo is None:
            raise RuntimeError(f"No se pudo leer {ruta}")
        u = i / max(1, n - 1)
        u = u * u * (3 - 2 * u) * 0.7 + u * 0.3  # suave al empezar y al acabar
        z = z0 + (z1 - z0) * u
        vw, vh = w / MARGEN / z, h / MARGEN / z  # parte visible (en píxeles del clip)
        cx = w / 2 + px * (w - vw) / 2 * (0.3 + 0.7 * u)
        cy = h / 2 + py * (h - vh) / 2 * (0.3 + 0.7 * u)
        img = encuadre(ultimo, cx, cy, vw, vh)
        img = etalonar(img, tablas)
        if destello >= 0:  # el golpe de la tensión: un destello blanco que se apaga en ~0,2 s (nunca negro)
            i0 = int(round(destello * FPS))
            a = 0.0 if i < i0 - 1 else (0.5 if i == i0 - 1 else max(0.0, 0.9 * (1 - (i - i0) / 6)))
            if a > 0:
                img = (img.astype(np.float32) * (1 - a) + 255 * a).astype(np.uint8)
        enc.stdin.write(img.tobytes())
    lector.kill()
    enc.stdin.close()
    if enc.wait() != 0:
        raise RuntimeError(f"ffmpeg falló con el trozo {salida.name}")
    return str(salida)


def encuadre(src: np.ndarray, cx, cy, vw, vh) -> np.ndarray:
    """Recorte subpíxel (para que el movimiento sea suave) escalado a 1920x1080."""
    try:
        import cv2

        sx, sy = ANCHO / vw, ALTO / vh
        m = np.array([[sx, 0, -(cx - vw / 2) * sx], [0, sy, -(cy - vh / 2) * sy]], np.float32)
        return cv2.warpAffine(src, m, (ANCHO, ALTO), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    except ImportError:
        img = Image.fromarray(src).transform((ANCHO, ALTO), Image.Transform.EXTENT,
                                             (cx - vw / 2, cy - vh / 2, cx + vw / 2, cy + vh / 2),
                                             resample=Image.Resampling.BILINEAR)
        return np.asarray(img)


def _leer(ruta, seg, w, h, n):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, seg):.2f}", "-i", str(ruta), "-frames:v", str(n),
                        "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}", "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-"], capture_output=True)
    k = len(r.stdout) // (w * h * 3)
    if k == 0:
        raise RuntimeError(f"No se pudo leer {ruta}")
    return np.frombuffer(r.stdout[: k * w * h * 3], np.uint8).reshape(k, h, w, 3)


# ================================================================== SUBTÍTULOS (ASS)
def _t(s: float) -> str:
    s = max(0.0, s)
    return f"{int(s // 3600)}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}"


def _limpiar(w: str) -> str:
    return w.replace("{", "").replace("}", "").replace("\\", "")


MAX_LETRAS = 34  # una sola línea: si la frase es más larga, se parte en trozos (siempre en el mismo sitio)
Y_SUB = ALTO - 96  # altura fija de los subtítulos en TODO el vídeo
TAM_SUB = 76


def lineas_sub(palabras) -> list[list[int]]:
    """Trozos de UNA línea (34 letras como mucho): primero se corta en la puntuación; si un trozo sigue siendo
    largo, se parte en partes iguales; un trozo muy corto se junta con el anterior si cabe."""
    largo = lambda g: sum(len(palabras[k][0]) for k in g) + len(g) - 1
    frases, actual = [], []
    for k, (w, _) in enumerate(palabras):
        actual.append(k)
        if w[-1:] in ".,!?…;:":
            frases.append(actual)
            actual = []
    if actual:
        frases.append(actual)
    grupos = []
    for fr in frases:
        n = max(1, math.ceil(largo(fr) / MAX_LETRAS), math.ceil(len(fr) / 6))
        while True:  # n partes de tamaño parecido (en letras)
            total, partes, cur = largo(fr), [], []
            for k in fr:
                cur.append(k)
                if len(partes) < n - 1 and largo(cur) >= total / n:
                    partes.append(cur)
                    cur = []
            if cur:
                partes.append(cur)
            if all(largo(p_) <= MAX_LETRAS for p_ in partes) or n > len(fr):
                break
            n += 1
        for p_ in partes:
            if grupos and largo(p_) <= 8 and largo(grupos[-1]) + 1 + largo(p_) <= MAX_LETRAS:
                grupos[-1] = grupos[-1] + p_
            else:
                grupos.append(p_)
    return grupos


def subtitulos(linea: Linea, fuente: str, fuente_fina: str = "") -> str:
    """Subtítulos ASS: UNA línea centrada, fija abajo y a la misma altura en todo el vídeo; la palabra que suena
    se ilumina con su color (verde, rojo, amarillo o blanco)."""
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {ANCHO}
PlayResY: {ALTO}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{fuente},{TAM_SUB},&H00FFFFFF,&H00FFFFFF,&H00101010,&H96000000,-1,0,0,0,100,100,1,0,1,4.5,2,2,60,60,100,1
Style: Grande,{fuente},84,&H00FFFFFF,&H00FFFFFF,&H00101010,&H96000000,-1,0,0,0,100,100,2,0,1,5,3,5,160,160,0,1
Style: Capitulo,{fuente_fina or fuente},34,&H00C8C8C8,&H00C8C8C8,&H00000000,&H00000000,0,0,0,0,100,100,14,0,1,0,0,5,100,100,0,1
Style: Titulo,{fuente_fina or fuente},96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,10,0,1,0,1.5,5,100,100,0,1
Style: Anio,{fuente_fina or fuente},34,&H0073C8FF,&H0073C8FF,&H00000000,&H00000000,0,0,0,0,100,100,12,0,1,0,0,5,100,100,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    for ini, t0, t1, t2 in linea.titulos:
        # título de capítulo estilo Netflix: letra fina, mucho espacio entre letras, entra y sale despacio
        fin = ini + PAUSA_CAPITULO + 0.4
        ev.append(f"Dialogue: 2,{_t(ini + 0.1)},{_t(fin)},Capitulo,,0,0,0,,{{\\fad(500,450)\\pos({ANCHO // 2},{ALTO // 2 - 95})}}{t0}")
        ev.append(f"Dialogue: 2,{_t(ini + 0.3)},{_t(fin)},Titulo,,0,0,0,,{{\\fad(600,450)\\pos({ANCHO // 2},{ALTO // 2})}}{t1}")
        if t2:
            ev.append(f"Dialogue: 2,{_t(ini + 0.6)},{_t(fin)},Anio,,0,0,0,,{{\\fad(500,450)\\pos({ANCHO // 2},{ALTO // 2 + 90})}}{t2}")
    for f, loc, ini in linea.frases:
        palabras = f.palabras(linea.idioma)
        tiempos = loc.palabras
        if len(tiempos) != len(palabras):  # Edge no siempre parte igual (números, guiones): se reparte
            from .voz import repartir

            tiempos = repartir(" ".join(w for w, _ in palabras), loc.duracion)
        if f.grande:  # minigancho: en mayúsculas, pero en la MISMA línea fija de abajo
            palabras = [(w.upper(), c) for w, c in palabras]
        for gi, grupo in enumerate(lineas_sub(palabras)):
            siguiente = lineas_sub(palabras)[gi + 1][0] if gi + 1 < len(lineas_sub(palabras)) else None
            fin_grupo = ini + (tiempos[siguiente][1] if siguiente is not None else tiempos[grupo[-1]][2] + 0.25)
            for k in grupo:
                a = ini + tiempos[k][1]
                b = ini + tiempos[k + 1][1] if k != grupo[-1] else fin_grupo  # nunca se solapan dos líneas
                partes = []
                for j in grupo:
                    w, c = palabras[j]
                    w = _limpiar(w)
                    if j == k:  # la palabra que suena se ilumina (sin crecer: la línea no se mueve)
                        partes.append(f"{{\\c{COLORES_ASS.get(c, '&H00FFFFFF&')}\\alpha&H00&}}{w}")
                    else:
                        partes.append(f"{{\\c{COLORES_ASS.get(c, '&H00E6E6E6&')}\\alpha&H40&}}{w}")
                ev.append(f"Dialogue: 0,{_t(a)},{_t(max(b, a + 0.08))},Sub,,0,0,0,,{{\\an2\\pos({ANCHO // 2},{Y_SUB})\\q2}}"
                          + " ".join(partes))
    return cab + "\n".join(ev) + "\n"


def _colorear(w, c):
    w = _limpiar(w)
    return f"{{\\c{COLORES_ASS[c]}}}{w}{{\\r}}" if c else w


# ================================================================== AUDIO
TENSOS = ("tension", "suspense")


def plan_musica(linea: Linea):
    """(trozos de música, función sección-de-un-segundo, cortes a la tensión)."""
    secciones = linea.secciones
    inicios_sec = [t for t, _, _ in secciones[1:]]
    # un giro justo antes de una sección nueva (menos de 4 s): manda la sección (su música empieza con ella)
    obligatorios = inicios_sec + [g for g in (linea.giros or []) if not any(0 <= t - g < 4.0 for t in inicios_sec)]
    seccion_de = lambda t: max((s for s in secciones if s[0] <= t + 1e-3), key=lambda s: s[0], default=secciones[0])
    lista = trozos(obligatorios, [], linea.duracion)
    cortes = [a for k, (a, _) in enumerate(lista) if k > 0 and seccion_de(a)[1] in TENSOS
              and seccion_de(lista[k - 1][0])[1] not in TENSOS]
    return lista, seccion_de, cortes


def mezcla(linea: Linea, discoteca: Discoteca, musicas_previas: dict, efectos: Efectos | None = None) -> tuple[np.ndarray, list[str]]:
    """Voz + música + efectos.

    * La música acompaña lo que pasa y SOLO cambia en los giros, en los cambios de ambiente y en las secciones;
      entra y sale poco a poco. Siempre suave y por debajo de la voz (baja aún más mientras habla).
    * El primer segundo ataca: la música entra de golpe y suena un golpe grave (y el efecto de la primera frase).
    * Los giros llevan un efecto suave («whoosh» o el que diga la frase).
    """
    n = int(round(linea.duracion * SR))
    voz = np.zeros(n, np.float32)
    for f, loc, ini in linea.frases:
        i0 = int(ini * SR)
        a = loc.audio[: max(0, n - i0)]
        voz[i0:i0 + len(a)] += a
    pico = np.max(np.abs(voz)) + 1e-6
    voz = voz / pico * 0.85
    lista, seccion_de, cortes = plan_musica(linea)
    musica = np.zeros((n, 2), np.float32)
    gancho = np.zeros(n, np.float32)  # 1 donde suena la música del gancho (más fuerte)
    titulos = []
    anterior = None
    for k, (a, b) in enumerate(lista):
        _, ambiente, tipo = seccion_de(a)
        clave = (k, ambiente)
        if clave not in musicas_previas:  # la misma música en todos los idiomas
            cruda, titulo = discoteca.cancion(ambiente, evitar=anterior)
            musicas_previas[clave] = (cruda, titulo, (k * 37.0) % 60)
        cruda, titulo, desde = musicas_previas[clave]
        anterior = titulo
        es_gancho = tipo == "gancho"
        trozo = pieza(cruda, b - a, desde, golpe=(k == 0 or a in cortes), ultimo=k == len(lista) - 1)
        i0 = int(round(a * SR))
        m = min(len(trozo), n - i0)
        musica[i0:i0 + m] += trozo[:m]
        if es_gancho:
            gancho[i0:i0 + m] = 1
        titulos.append(titulo)
    # La música baja mientras habla la voz (envolvente suave): en el gancho, un poco; después, mucho.
    habla = np.convolve((np.abs(voz) > 0.02).astype(np.float32), np.ones(int(0.35 * SR)) / int(0.35 * SR), "same")
    habla = np.clip(habla * 3, 0, 1)
    ganancia = np.where(gancho > 0, 0.55 - 0.3 * habla, 0.32 - 0.2 * habla)  # siempre suave, debajo de la voz
    final_fade = np.clip((linea.duracion - np.arange(n) / SR) / 0.8, 0, 1)
    sfx = np.zeros(n, np.float32)
    if efectos is not None:
        def poner(tipo, t, vol, acabar_en=False):
            x = efectos.efecto(tipo).audio * vol
            i0 = max(0, int((t - (len(x) / SR * 0.75 if acabar_en else 0)) * SR))
            m = min(len(x), n - i0)
            if m > 0:
                sfx[i0:i0 + m] += x[:m]
        poner("golpe", 0.0, 0.55)  # el primer segundo: golpe grave
        for c in cortes:  # transición a la tensión: riser que sube en el silencio → golpe grave seco
            poner("riser", c - 1.4, 0.32)
            poner("golpe", c, 0.6)
        for k, (f, loc, ini) in enumerate(linea.frases):
            if k == 0:
                if f.efecto and f.efecto != "golpe":
                    poner(f.efecto, 0.15, 0.45)  # y el efecto que atrapa (latido, teléfono…)
            elif f.efecto:
                # en un giro, el efecto suena en el silencio de antes (la música respira y la voz calla)
                t0 = ini - 1.0 if f.giro and f.efecto not in ("whoosh",) else ini
                poner(f.efecto, t0, 0.3 if f.efecto in ("whoosh", "lluvia", "reloj") else 0.35, f.efecto == "whoosh")
            elif f.giro and not any(abs(ini - c) < 2.5 for c in cortes):
                poner("whoosh", ini, 0.24, acabar_en=True)  # giro: un whoosh suave que llega con la frase
    pista = musica * (ganancia * final_fade)[:, None] + (voz + sfx * final_fade)[:, None]
    pista = np.tanh(pista * 1.1) / np.tanh(1.1) * 0.78  # ≈ -14 LUFS, el nivel de YouTube
    return pista.astype(np.float32), list(dict.fromkeys(titulos))


# ================================================================== FUENTES
def fuente(estilo: str = "ExtraBold") -> tuple[str, str]:
    """(nombre para ASS, archivo .ttf) de Montserrat; si no está instalada, DejaVu Sans Bold. Nunca Arial."""
    for nombre in ("Montserrat", "DejaVu Sans"):
        r = subprocess.run(["fc-match", "-f", "%{family}|%{file}", f"{nombre}:style={estilo}"], capture_output=True,
                           text=True)
        fam, _, archivo = r.stdout.partition("|")
        if nombre.lower() in fam.lower() and archivo:
            return nombre, archivo
    return "DejaVu Sans", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def fuente_fina() -> str:
    """Nombre de la letra fina y minimalista de los títulos de capítulo (estilo Netflix, nunca Arial)."""
    for nombre, estilo in (("Montserrat Light", "Light"), ("Montserrat", "Light"), ("Montserrat Thin", "Thin"),
                           ("DejaVu Sans", "ExtraLight")):
        r = subprocess.run(["fc-match", "-f", "%{family}|%{style}", f"{nombre}:style={estilo}"], capture_output=True, text=True)
        fam, _, est = r.stdout.partition("|")
        if nombre.split()[0].lower() in fam.lower():
            return fam.split(",")[0] if "light" in est.lower() or "thin" in est.lower() else nombre
    return "DejaVu Sans"


# ================================================================== TODO JUNTO
def renderizar(g: Guion, carpeta: Path, cache: Path, procesos: int | None = None) -> dict:
    """Hace el vídeo en cada idioma del guion. Devuelve {idioma: {mp4, miniatura, linea, musica, avisos, voces}}."""
    carpeta.mkdir(parents=True, exist_ok=True)
    avisos: list[str] = []
    poner_formato(g.vertical)  # documental 16:9 o Short 9:16
    hasta = DUR_PRUEBA if (g.modo == "prueba" or g.vertical) else None  # la prueba y los Shorts: 60 s exactos
    lineas, informes_voz = {}, {}
    for i in g.idiomas:
        # narrador: el que el guion diga o el más natural y ágil de los candidatos (se comparan con el mismo texto)
        if g.cabecera.get("voz_narrador"):
            voz_n, informe = g.cabecera["voz_narrador"], f"Narrador fijado en el guion: {g.cabecera['voz_narrador']}"
        else:
            voz_n, informe = comparar_narradores(i, cache, carpeta / "voces")
        if not g.cabecera.get("voz_mujer"):  # sin voz fijada: muestras de Dalia, Paloma y Elvira para elegir
            informe += "\n" + muestras_mujer(i, carpeta / "voces")
        voz_m = g.cabecera.get("voz_mujer") or VOZ_MUJER[i][0]
        narradores = {"narrador": Narrador(i, cache, voz_n, CANDIDATOS_NARRADOR[i]), "mujer": Narrador(i, cache, voz_m, VOZ_MUJER[i])}
        for tipo, nar in narradores.items():
            muestras = [f.limpio(i) for f in g.frases() if f.voz == tipo] or [f.limpio(i) for f in g.frases()]
            ppm, vel = nar.calibrar(muestras)
            informe += f"\n{'Narrador' if tipo == 'narrador' else 'Voz femenina'}: {nar.voz}, {ppm:.0f} palabras/min a +0 % → velocidad {vel}"
        print(f"🎙 {i}:\n{informe}")
        informes_voz[i] = informe
        lineas[i] = linea_de_tiempo(g, i, narradores, hasta)
        if g.vertical and len(lineas[i].frases) < len(g.frases()):  # un Short es una historia COMPLETA
            from .comun import ErrorConfig

            sobran = len(g.frases()) - len(lineas[i].frases)
            raise ErrorConfig([f"El Short {g.id} no cabe en 60 s: se quedarían fuera las {sobran} últimas frases. "
                               "Acorta o quita alguna frase (el final no se puede cortar)."], g.archivo)
        # Que nadie deje de verlo: un enganche nuevo (giro, cambio de música, frase grande o capítulo) cada 15-20 s.
        ln = lineas[i]
        enganches = sorted({0.0} | {t for t, _, _ in ln.secciones} | set(ln.giros or [])
                           | {ini for f, _, ini in ln.frases if f.grande})
        enganches.append(ln.duracion)
        for a_, b_ in zip(enganches, enganches[1:]):
            if b_ - a_ > 20.5 and ln.duracion - a_ > 20.5:
                avisos.append(f"[{i}] De {a_:.0f} s a {b_:.0f} s no hay ningún enganche (giro, cambio de música o frase "
                              "de intriga): añade «giro: si» o «grande: si» a una frase de en medio.")
        for nar in narradores.values():
            avisos += [f"[{i}] {a}" for a in nar.avisos]
    # Clips: los mismos en los dos idiomas (hacen falta tantos como el idioma que más trozos tenga).
    buscador = Buscador(cache, avisos)
    todas = g.frases()
    por_frase: dict[int, list] = {}
    for fi, f in enumerate(todas):
        necesarios = max([len([t for t in ln.trozos if t.frase == fi]) for ln in lineas.values()] + [0])
        if necesarios:
            dur = [max(t.dur for ln in lineas.values() for t in ln.trozos if t.frase == fi)] * necesarios
            por_frase[fi] = buscador.elegir(f, dur)
    # Comprobación: ningún clip repetido en el vídeo y ninguno de done-not-perfect.
    elegidos = [c for lista in por_frase.values() for c, _ in lista]
    claves = [c.clave for c in elegidos]
    repetidos = {k for k in claves if claves.count(k) > 1}
    malos = [c.id for c in elegidos if c.fuente == "pixabay" and c.id in buscador.prohibidos]
    if repetidos or malos:
        raise RuntimeError(f"Clips repetidos {sorted(repetidos)} o de done-not-perfect {malos}.")
    resumen_clips = (f"Clips: {len(claves)} distintos, ninguno repetido; {len(buscador.prohibidos)} clips de "
                     f"done-not-perfect prohibidos ({buscador.descartados_dnp} veces se descartó uno al buscar).")
    print(resumen_clips)
    for idioma in informes_voz:
        informes_voz[idioma] += "\n" + resumen_clips
    registro = []
    discoteca = Discoteca(cache)
    efectos = Efectos(cache, avisos)
    musicas: dict = {}
    salida = {}
    nombre_fuente, archivo_fuente = fuente()
    for idioma, ln in lineas.items():
        trabajos = []
        cortes = plan_musica(ln)[2]  # transiciones a la tensión (destello + zoom lento en el plano tenso)
        tmp = Path(tempfile.mkdtemp(prefix=f"doc_{idioma}_"))
        for k, tr in enumerate(ln.trozos):
            fi = tr.frase if tr.frase in por_frase else max(por_frase)
            clips = por_frase[fi]
            c, ruta = clips[min(tr.n, len(clips) - 1)]
            info = sondear(ruta)
            libre = max(0.0, info["duracion"] - tr.dur - 0.6)
            desde = 0.3 + libre * 0.65  # otro momento del clip (no el mismo trozo que se suele usar)
            n = int(round((tr.inicio + tr.dur) * FPS)) - int(round(tr.inicio * FPS))  # suma exacta de fotogramas
            corte = next((c - tr.inicio for c in cortes if tr.inicio - 1e-3 <= c < tr.inicio + tr.dur), -1.0)
            trabajos.append((str(ruta), desde, tr.dur, tmp / f"t{k:04d}.mp4", hash((g.id, k)) & 0xFFFF, n,
                             k == 0 or corte >= 0, corte))
            registro.append({"idioma": idioma, "inicio": round(tr.inicio, 2), "dur": round(tr.dur, 2),
                             "frase": next(iter(todas[fi].texto.values()), "")[:70], "objeto": todas[fi].objeto,
                             "clip": c.pagina or c.clave})
        with mp.get_context("fork").Pool(procesos or os.cpu_count() or 2) as pool:
            hechos = pool.map(_render_trozo, trabajos, chunksize=1)
        lista = tmp / "lista.txt"
        lista.write_text("".join(f"file '{h}'\n" for h in hechos))
        base = tmp / "base.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy",
                        str(base)], check=True)
        pista, titulos_musica = mezcla(ln, discoteca, musicas, efectos)
        wav = tmp / "audio.wav"
        guardar_wav(wav, pista)
        ass = tmp / "subs.ass"
        ass.write_text(subtitulos(ln, nombre_fuente, fuente_fina()), encoding="utf-8")
        mp4 = carpeta / f"{g.nombre(idioma)}.mp4"
        kbps = int(min(6000, 86e6 * 8 / ln.duracion / 1000 - 200))  # siempre por debajo de ~90 MB
        # viñeta MUY suave (ángulo pequeño) y el mismo filtro en todo el vídeo
        filtros = (f"tpad=stop_mode=clone:stop_duration=1,trim=duration={ln.duracion:.3f},setpts=PTS-STARTPTS,vignette=angle=PI/9:mode=forward,"
                   f"noise=alls=5:allf=t,"
                   f"ass={ass}:fontsdir={Path(archivo_fuente).parent},format=yuv420p")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(base), "-i", str(wav), "-map", "0:v:0", "-map", "1:a:0",
                        "-vf", filtros, "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-tune", "film",
                        "-crf", "20", "-maxrate", f"{kbps}k", "-bufsize", f"{2 * kbps}k", "-pix_fmt", "yuv420p",
                        "-r", str(FPS), "-fps_mode", "cfr", "-color_primaries", "bt709", "-color_trc", "bt709",
                        "-colorspace", "bt709", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                        "-t", f"{ln.duracion:.3f}", "-movflags", "+faststart", str(mp4)], check=True)
        mini = carpeta / f"{g.nombre(idioma)}_miniatura.png"
        miniatura(base, mini, g.cabecera.get(f"miniatura_{idioma}", g.cabecera.get(f"titulo_{idioma}", "")),
                  archivo_fuente, vertical=g.vertical)  # del plano limpio, sin subtítulos
        salida[idioma] = {"mp4": mp4, "miniatura": mini, "linea": ln, "musica": titulos_musica, "voces": informes_voz.get(idioma, ""),
                          "efectos": efectos.creditos}
        print(f"✔ {mp4.name}: {ln.duracion:.1f} s, {mp4.stat().st_size / 1e6:.1f} MB")
    (carpeta / f"{g.id}_clips.json").write_text(json.dumps(registro, ensure_ascii=False, indent=1), encoding="utf-8")
    for d in salida.values():
        d["avisos"] = avisos
    return salida


def miniatura(mp4: Path, destino: Path, texto: str, archivo_fuente: str, seg: float = 4.0, vertical: bool = False):
    """1280x720 (1080x1920 en los Shorts): un fotograma real del gancho y el texto grande, en dos líneas."""
    W, H = (1080, 1920) if vertical else (1280, 720)
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{seg}", "-i", str(mp4), "-frames:v", "1", "-vf",
                        f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    img = Image.fromarray(np.frombuffer(r.stdout, np.uint8).reshape(H, W, 3)).convert("RGBA")
    capa = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    d.rectangle((0, 0, W, H), fill=(0, 0, 0, 70))
    palabras = texto.upper().split()
    mitad = max(1, len(palabras) // 2)
    lineas = [" ".join(palabras[:mitad]), " ".join(palabras[mitad:])] if len(palabras) > 2 else [texto.upper()]
    tam = 120
    f = ImageFont.truetype(archivo_fuente, tam)
    while max(d.textlength(x, font=f) for x in lineas) > W - 100 and tam > 50:
        tam -= 4
        f = ImageFont.truetype(archivo_fuente, tam)
    y = H / 2 - len(lineas) * tam * 0.58
    colores = [(255, 255, 255), (255, 214, 0)]
    for k, x in enumerate(lineas):
        w = d.textlength(x, font=f)
        d.text(((W - w) / 2, y), x, font=f, fill=colores[k % 2] + (255,), stroke_width=7, stroke_fill=(0, 0, 0, 255))
        y += tam * 1.12
    Image.alpha_composite(img, capa).convert("RGB").save(destino)
