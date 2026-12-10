#!/usr/bin/env python3
"""Fábrica diaria de Shorts de muñequitos de Dos Caminos.

Coge los siguientes guiones sin usar de fabrica/guiones/ (por orden de nombre, hasta --cuantos), y para cada uno:
  1. Voz Edge TTS del VOZ_TEXTO (narrador es-MX-JorgeNeural; lo que dice una mujer entre comillas, es-MX-DaliaNeural),
     a velocidad natural (+0 %, nunca acelerada). Con los tiempos de cada palabra se escribe la línea VOZ del guion,
     así la app sincroniza escenas, gestos y subtítulos con la voz.
  2. La app dibuja el vídeo vertical (fabrica/dibujar.js, Chromium sin pantalla): 1080x1920, 30 fps constantes.
  3. Mezcla: voz delante; la música suave de la app (y sus efectos) debajo, bajando cuando habla la voz.
  4. Comprueba: 30 s, 900 fotogramas a 30 fps, sin fotogramas negros, con voz y sin cortar la voz.
  5. Deja en --salida: <nombre>.mp4, <nombre>_portada.jpg, <nombre>_textos.txt y resumen.json (para Releases).

python3 fabrica/fabrica.py --salida salida [--cuantos 3] [--guion fabrica/guiones/x.txt] [--voz-falsa]
"""
import argparse
import asyncio
import json
import re
import subprocess
import sys
import unicodedata
import wave
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
GUIONES = AQUI / "guiones"
D = 30.0          # segundos del vídeo
SR = 48000
NARRADOR = "es-MX-JorgeNeural"
MUJER = "es-MX-DaliaNeural"
VELOCIDAD = "+0%"  # natural: nunca acelerada
INICIO = 0.5       # la voz empieza a los 0,5 s
PAUSA = 0.3        # entre frases
PAUSA_MAX = 0.8    # si sobra tiempo, las pausas crecen hasta esto
PAUSA_CITA = 0.15  # entre el narrador y lo que dice alguien
FIN_MAX = D - 0.6  # la voz tiene que acabar antes de esto
OBJETIVO_FIN = D - 1.6
MAX_PALABRAS = 6   # palabras por subtítulo
MUJERES = r"\b(ella|mam[aá]|madre|abuela|hija|esposa|mujer|novia|ni[ñn]a|amiga|hermana|t[ií]a|se[ñn]ora|chica)\b"


def aviso(msg):
    print(f"::warning::{msg}" if _en_actions() else f"AVISO: {msg}", flush=True)


def _en_actions():
    import os
    return os.environ.get("GITHUB_ACTIONS") == "true"


def slug(s):
    s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:50] or "video"


def campo(texto, clave):
    m = re.search(rf"^\s*{clave}\s*:\s*(.+)$", texto, re.M | re.I)
    return m.group(1).strip() if m else ""


# ---------------------------------------------------------------- voz
def trozos_de_voz(texto):
    """VOZ_TEXTO → [(texto, voz, pausa_antes)]: frases, y lo que va entre comillas aparte (Dalia si lo dice una mujer)."""
    frases = re.split(r"(?<=[.!?])\s+|(?<=[.!?][\"»”])\s+", texto.strip())
    out = []
    for f in frases:
        f = f.strip()
        if not f:
            continue
        partes = re.split(r"([\"“«][^\"”»]+[\"”»])", f)
        antes = ""
        primera = True
        for p in partes:
            p = p.strip()
            if not p or re.fullmatch(r"[.,;:!?…]+", p):
                continue
            cita = bool(re.match(r"[\"“«]", p))
            limpio = re.sub(r"^[\"“«]|[\"”»]$", "", p).strip() if cita else p
            voz = MUJER if cita and re.search(MUJERES, antes, re.I) else NARRADOR
            out.append([limpio, voz, PAUSA if primera else PAUSA_CITA])
            antes += " " + p
            primera = False
    return out


async def _edge(texto, voz, mp3):
    import edge_tts
    com = edge_tts.Communicate(texto, voz, rate=VELOCIDAD, boundary="WordBoundary")
    palabras = []
    with open(mp3, "wb") as f:
        async for t in com.stream():
            if t["type"] == "audio":
                f.write(t["data"])
            elif t["type"] == "WordBoundary":
                ini = t["offset"] / 1e7
                palabras.append((t["text"], ini, ini + t["duration"] / 1e7))
    return palabras


def leer_audio(ruta):
    """cualquier audio → float32 mono a 48 kHz"""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def sintetizar(texto, voz, carpeta, n, falsa=False):
    """→ (audio mono 48 kHz, [(palabra, ini, fin)]) con el principio y el final sin silencio"""
    if falsa:  # solo para probar sin internet: un tono por palabra a ~150 palabras por minuto
        ws, t, sig = texto.split(), 0.05, []
        pal = []
        for w in ws:
            d = 0.12 + 0.045 * len(w)
            pal.append((w, t, t + d))
            t += d + 0.06
        a = np.zeros(int((t + 0.05) * SR), np.float32)
        for _, i, f in pal:
            k = np.arange(int(i * SR), int(f * SR))
            a[k] = 0.25 * np.sin(2 * np.pi * (180 if voz == NARRADOR else 260) * k / SR)
        return a, pal
    mp3 = carpeta / f"voz_{n:02d}.mp3"
    for intento in range(4):
        try:
            pal = asyncio.run(_edge(texto, voz, mp3))
            break
        except Exception as e:  # la red de Edge a veces falla: se reintenta
            if intento == 3:
                raise RuntimeError(f"Edge TTS no respondió ({e})")
            import time
            time.sleep(3 * (intento + 1))
    a = leer_audio(mp3)
    # quitar silencio del principio y del final (las palabras se mueven igual)
    umbral = 0.01
    sonido = np.where(np.abs(a) > umbral)[0]
    if len(sonido):
        i0 = max(0, sonido[0] - int(0.02 * SR))
        i1 = min(len(a), sonido[-1] + int(0.06 * SR))
        a = a[i0:i1]
        pal = [(w, max(0, i - i0 / SR), max(0, f - i0 / SR)) for w, i, f in pal]
    return a, pal


def tramos_de_subtitulos(texto, pal, t0):
    """palabras del texto original con sus segundos → tramos de VOZ (hasta MAX_PALABRAS, cortando en la puntuación)"""
    tokens = texto.split()
    if not tokens:
        return []
    if pal and len(pal) == len(tokens):
        tiempos = [(t0 + i, t0 + f) for _, i, f in pal]
    else:  # no coinciden: se reparten por letras entre la primera y la última palabra
        a = t0 + (pal[0][1] if pal else 0)
        b = t0 + (pal[-1][2] if pal else 0.35 * len(tokens))
        tot = sum(len(w) + 1 for w in tokens)
        tiempos, acc = [], a
        for w in tokens:
            d = (b - a) * (len(w) + 1) / tot
            tiempos.append((acc, acc + d))
            acc += d
    # primero por la puntuación (cada trozo de frase); si un trozo es largo, se parte en partes iguales
    frases, cur = [], []
    for k, w in enumerate(tokens):
        cur.append(k)
        if re.search(r"[.,;:!?…]$", w.rstrip("\"”»")):
            frases.append(cur)
            cur = []
    if cur:
        frases.append(cur)
    grupos = []
    for f in frases:
        n = -(-len(f) // MAX_PALABRAS)
        tam = -(-len(f) // n)
        grupos += [f[i:i + tam] for i in range(0, len(f), tam)]
    # una palabra suelta se junta con el trozo de al lado
    k = 0
    while k < len(grupos):
        if len(grupos[k]) == 1 and len(grupos) > 1:
            if k > 0 and len(grupos[k - 1]) < MAX_PALABRAS + 2:
                grupos[k - 1] += grupos.pop(k)
                continue
            if k + 1 < len(grupos):
                grupos[k + 1] = grupos[k] + grupos[k + 1]
                grupos.pop(k)
                continue
        k += 1
    return [[tiempos[g[0]][0], tiempos[g[-1]][1], " ".join(tokens[i] for i in g)] for g in grupos]


def hacer_voz(voz_texto, carpeta, falsa=False):
    trozos = trozos_de_voz(voz_texto)
    if not trozos:
        raise ValueError("VOZ_TEXTO está vacío")
    audios = [sintetizar(t, v, carpeta, n, falsa) for n, (t, v, _) in enumerate(trozos)]
    habla = sum(len(a) for a, _ in audios) / SR
    pausas = [p for _, _, p in trozos]
    pausas[0] = 0
    fin = INICIO + habla + sum(pausas)
    if fin > FIN_MAX:
        raise ValueError(f"la voz dura {fin - INICIO:.1f} s a velocidad natural y no cabe en {D:.0f} s "
                         f"(tiene que acabar antes de {FIN_MAX:.1f} s). Acorta el VOZ_TEXTO; no se acelera la voz.")
    # si sobra tiempo, las pausas entre frases crecen un poco (hasta PAUSA_MAX) para acabar cerca de OBJETIVO_FIN
    largas = [k for k, (_, _, p) in enumerate(trozos) if k and p == PAUSA]
    if fin < OBJETIVO_FIN and largas:
        extra = min((OBJETIVO_FIN - fin) / len(largas), PAUSA_MAX - PAUSA)
        for k in largas:
            pausas[k] += extra
    mezcla = np.zeros(int(D * SR), np.float32)
    t = INICIO
    tramos, quien = [], []
    for (txt, voz, _), (a, pal), p in zip(trozos, audios, pausas):
        t += p
        i = int(t * SR)
        mezcla[i:i + len(a)] += a[: max(0, len(mezcla) - i)]
        tramos += tramos_de_subtitulos(txt, pal, t)
        quien.append({"desde": round(t, 2), "hasta": round(t + len(a) / SR, 2), "voz": voz, "texto": txt})
        t += len(a) / SR
    # cada subtítulo se queda hasta que empieza el siguiente (sin huecos pequeños que parpadeen)
    for k in range(len(tramos) - 1):
        if tramos[k + 1][0] - tramos[k][1] < 0.6:
            tramos[k][1] = tramos[k + 1][0]
    tramos[-1][1] = min(D - 0.3, tramos[-1][1] + 0.5)
    pico = float(np.max(np.abs(mezcla))) or 1.0
    mezcla *= 0.89 / pico
    ruta = carpeta / "voz.wav"
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(mezcla, -1, 1) * 32767).astype("<i2").tobytes())
    return ruta, tramos, quien, t


def linea_voz(tramos):
    limpio = lambda s: s.replace(">", "›").replace("\n", " ")
    return "VOZ: " + " > ".join(f"{a:.2f}-{b:.2f} {limpio(x)}" for a, b, x in tramos)


# ---------------------------------------------------------------- vídeo
def mezclar(carpeta, salida_mp4):
    # música de la app a un nivel fijo suave (−26 LUFS); voz delante (−15 LUFS); la música baja ~6 dB cuando habla la voz
    fil = ("[1:a]loudnorm=I=-26:TP=-8:LRA=15,aresample=48000[m];"
           "[2:a]loudnorm=I=-15:TP=-2:LRA=11,aresample=48000,pan=stereo|c0=c0|c1=c0,asplit=2[v][sc];"
           "[m][sc]sidechaincompress=threshold=0.03:ratio=3:attack=30:release=500[md];"
           f"[md][v]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.89:level=false,"
           f"apad,atrim=0:{D}[a]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(carpeta / "video_app.mp4"),
                    "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", str(carpeta / "audio_app.s16"),
                    "-i", str(carpeta / "voz.wav"), "-filter_complex", fil, "-map", "0:v", "-map", "[a]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-t", str(D),
                    "-movflags", "+faststart", str(salida_mp4)], check=True)


def comprobar(mp4, fin_voz):
    """→ lista de fallos (vacía si todo bien)"""
    fallos = []
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_streams", "-show_format", "-of", "json", str(mp4)],
                                   check=True, capture_output=True, text=True).stdout)
    v = next((s for s in pr["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in pr["streams"] if s["codec_type"] == "audio"), None)
    dur = float(pr["format"]["duration"])
    if abs(dur - D) > 0.1:
        fallos.append(f"dura {dur:.2f} s (tiene que durar {D:.0f} s)")
    if not v or (v["width"], v["height"]) != (1080, 1920):
        fallos.append("no es vertical 1080x1920")
    if v and (v["r_frame_rate"] != "30/1" or v["avg_frame_rate"] != "30/1" or int(v.get("nb_read_packets", 0)) != int(D * 30)):
        fallos.append(f"fotogramas: {v.get('nb_read_packets')} a {v['avg_frame_rate']} (tienen que ser {int(D * 30)} a 30/1)")
    if not a:
        fallos.append("no tiene sonido")
    neg = subprocess.run(["ffmpeg", "-v", "info", "-i", str(mp4), "-vf", "blackdetect=d=0.03:pix_th=0.04:pic_th=0.98",
                          "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    if "black_start" in neg:
        fallos.append("tiene fotogramas negros: " + "; ".join(re.findall(r"black_start:\S+ black_end:\S+", neg))[:200])
    if fin_voz > FIN_MAX:
        fallos.append(f"la voz acaba en {fin_voz:.1f} s (se corta)")
    # ¿se oye la voz? volumen medio del vídeo
    vol = subprocess.run(["ffmpeg", "-v", "info", "-i", str(mp4), "-af", "volumedetect", "-vn", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    m = re.search(r"mean_volume:\s*(-?[\d.]+)", vol)
    if not m or float(m.group(1)) < -35:
        fallos.append(f"el sonido está casi en silencio ({m.group(1) if m else '?'} dB)")
    return fallos, {"duracion": round(dur, 3), "fotogramas": int(v.get("nb_read_packets", 0)) if v else 0,
                    "fps": v["avg_frame_rate"] if v else "", "volumen_medio_db": float(m.group(1)) if m else None}


def textos(info, voz_texto, nombre):
    pregunta = info["pregunta"]
    titulo = info["titulo"]
    tags_fb = " ".join(w for w in info["facebook"].split() if w.startswith("#"))
    tags_yt = " ".join(w for w in info["youtube"].split() if w.startswith("#"))
    yt_titulo = f"{titulo} | Dos Caminos #Shorts"
    if len(yt_titulo) > 100:
        yt_titulo = titulo[:85] + " #Shorts"
    return f"""=== FACEBOOK (Reel) ===
TÍTULO: {titulo}

DESCRIPCIÓN (copiar y pegar):
{info['facebook']}

HASHTAGS: {tags_fb}
PREGUNTA PARA LOS COMENTARIOS: {pregunta}
PRIMER COMENTARIO (elige uno):
{chr(10).join('- ' + c for c in info['comentarios']['facebook'])}

=== YOUTUBE (Short) ===
TÍTULO: {yt_titulo}

DESCRIPCIÓN (copiar y pegar):
{info['youtube']}

HASHTAGS: {tags_yt}
PREGUNTA PARA LOS COMENTARIOS: {pregunta}
PRIMER COMENTARIO (elige uno):
{chr(10).join('- ' + c for c in info['comentarios']['youtube'])}

=== VOZ (lo que dice el vídeo) ===
{voz_texto}

Archivos: {nombre}.mp4 · {nombre}_portada.jpg
"""


def hacer_uno(guion, salida, fuente, falsa=False):
    texto = guion.read_text(encoding="utf-8")
    voz_texto = campo(texto, "VOZ_TEXTO")
    titulo = campo(texto, "TITULO") or guion.stem
    if not voz_texto:
        raise ValueError("el guion no tiene línea VOZ_TEXTO:")
    nombre = slug(titulo)
    trabajo = salida / f"trabajo_{nombre}"
    trabajo.mkdir(parents=True, exist_ok=True)
    print(f"\n▶ {guion.name} → {nombre}", flush=True)
    ruta_voz, tramos, quien, fin_voz = hacer_voz(voz_texto, trabajo, falsa)
    print(f"  voz: {len(quien)} trozos, de {quien[0]['desde']} s a {fin_voz:.1f} s "
          f"({', '.join(sorted({q['voz'] for q in quien}))})", flush=True)
    # el guion para la app: sin VOZ_TEXTO ni VOZ antigua, con la VOZ nueva (segundos de cada subtítulo)
    lineas = [l for l in texto.splitlines() if not re.match(r"\s*(VOZ_TEXTO|VOZ)\s*:", l, re.I)]
    corte = next((k for k, l in enumerate(lineas) if l.strip() == "---"), len(lineas))
    lineas.insert(corte, linea_voz(tramos))
    con_voz = trabajo / "guion_con_voz.txt"
    con_voz.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    r = subprocess.run(["node", str(AQUI / "dibujar.js"), str(con_voz), str(int(D)), str(fuente), str(trabajo)])
    if r.returncode != 0:
        raise RuntimeError("la app no pudo dibujar el vídeo (mira el registro de arriba)")
    info = json.loads((trabajo / "info.json").read_text(encoding="utf-8"))
    mp4 = salida / f"{nombre}.mp4"
    mezclar(trabajo, mp4)
    fallos, medidas = comprobar(mp4, fin_voz)
    (salida / f"{nombre}_portada.jpg").write_bytes((trabajo / "portada.jpg").read_bytes())
    (salida / f"{nombre}_textos.txt").write_text(textos(info, voz_texto, nombre), encoding="utf-8")
    return {"guion": str(guion.relative_to(AQUI.parent)), "nombre": nombre, "titulo": info["titulo"], "app": info["version"],
            "voz_fin": round(fin_voz, 2), "voz": quien, "comprobacion": medidas, "fallos": fallos}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default="salida")
    ap.add_argument("--cuantos", type=int, default=3)
    ap.add_argument("--guion", default="")
    ap.add_argument("--voz-falsa", action="store_true", help="sin internet: tonos en vez de la voz (solo pruebas)")
    args = ap.parse_args()
    salida = Path(args.salida).resolve()
    salida.mkdir(parents=True, exist_ok=True)
    if args.guion:
        pendientes = [Path(args.guion).resolve()]
    else:
        pendientes = sorted(p for p in GUIONES.glob("*.txt") if not p.name.startswith("_"))[: max(1, args.cuantos)]
    hechos, malos = [], []
    if not pendientes:
        aviso("No quedan guiones sin usar en fabrica/guiones/. Hoy no se hace ningún vídeo: sube guiones nuevos.")
    usados = sum(1 for _ in (GUIONES / "usados").glob("*.txt")) if (GUIONES / "usados").exists() else 0
    for k, g in enumerate(pendientes):
        try:
            res = hacer_uno(g, salida, (usados + k) % 5, args.voz_falsa)
        except Exception as e:  # un guion malo no para a los demás
            aviso(f"{g.name}: no se pudo hacer el vídeo: {e}")
            malos.append({"guion": g.name, "error": str(e)})
            continue
        if res["fallos"]:
            aviso(f"{g.name}: el vídeo no pasa la comprobación: " + "; ".join(res["fallos"]))
            malos.append({"guion": g.name, "error": "; ".join(res["fallos"])})
        else:
            print(f"  ✔ {res['nombre']}.mp4: {res['comprobacion']}", flush=True)
            hechos.append(res)
    (salida / "resumen.json").write_text(json.dumps({"hechos": hechos, "fallidos": malos}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nHechos: {len(hechos)} · con problemas: {len(malos)}")
    if malos and not hechos:
        sys.exit(1)


if __name__ == "__main__":
    main()
