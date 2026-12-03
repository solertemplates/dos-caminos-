"""Textos para publicar cada documental en YouTube: <nombre>_textos.txt (título, descripción, capítulos con su
minuto, pregunta final, hashtags y los créditos de la música). Adaptado de done-not-perfect."""
from __future__ import annotations

from .musica import credito

DESCRIPCION = {
    "es": ["Dos personas. La misma situación. Decisiones distintas. Finales distintos.",
           "Una historia de Dos Caminos, capítulo a capítulo."],
    "en": ["Two people. The same situation. Different choices. Different endings.",
           "A Two Paths Story, one chapter at a time."],
}
HASHTAGS = {"es": "#DosCaminos #historiasreales #familia #decisiones #documental",
            "en": "#TwoPathsStories #truestories #family #choices #documentary"}
ETIQ = {"es": {"cap": "CAPÍTULOS", "gancho": "Gancho", "avance": "Próximo episodio", "musica": "MÚSICA", "sigue": "Continuará…"},
        "en": {"cap": "CHAPTERS", "gancho": "Hook", "avance": "Next episode", "musica": "MUSIC", "sigue": "To be continued…"}}


def minutos(s: float) -> str:
    s = int(round(s))
    return f"{s // 60}:{s % 60:02d}"


def generar(g, idioma: str, linea, musicas: list[str], efectos: list[str] | None = None) -> str:
    titulo = g.cabecera.get(f"titulo_{idioma}", g.id)
    marcas = [(0.0, ETIQ[idioma]["gancho"])]
    for ini, t0, t1, _ in linea.titulos:
        marcas.append((ini, f"{t0.capitalize()}: {t1.capitalize()}" if t1 and "PRÓXIMO" not in t0 and "NEXT" not in t0 else ETIQ[idioma]["avance"]))
    lineas = ["TÍTULO", titulo, "", "DESCRIPCIÓN", *DESCRIPCION[idioma], ""]
    if len(marcas) >= 2:
        lineas += [ETIQ[idioma]["cap"], *[f"{minutos(t)} {n}" for t, n in marcas], ""]
    pregunta = g.cabecera.get(f"pregunta_{idioma}")
    if pregunta:
        lineas += [f"{ETIQ[idioma]['sigue']} {pregunta}", ""]
    lineas += [HASHTAGS[idioma] + (" #Shorts" if getattr(g, "vertical", False) else ""), ""]
    if musicas:
        lineas += [ETIQ[idioma]["musica"], *[credito(m) for m in musicas], ""]
    if efectos:
        lineas += ["EFECTOS DE SONIDO (Wikimedia Commons)" if idioma == "es" else "SOUND EFFECTS (Wikimedia Commons)",
                   *efectos, ""]
    return "\n".join(lineas).rstrip() + "\n"
