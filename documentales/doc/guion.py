"""Guion de un documental (.txt en documentales/episodios/). Copiado de done-not-perfect y adaptado a Dos Caminos.

Formato (bloques separados por una línea en blanco):

    id: doc01
    modo: prueba              # prueba = 60 s (gancho + inicio del capítulo 1); completo = todo (~9 min)
    idiomas: es               # es (por defecto) o «es, en»
    titulo_es: La llamada del domingo
    miniatura_es: UNA LLAMADA. DOS VIDAS.
    pregunta_es: ¿Qué decía aquella carta?
    siguiente_es: La maleta que nunca volvió

    == GANCHO
    musica: suspense

    es: Dos hermanos. El mismo avión. El mismo país nuevo.
    clip: airplane takeoff | airport departure board
    quien: ambos
    lugar: aeropuerto

    == CAPITULO 1 | LA PROMESA | AÑO 1
    musica: emotivo
    ...

    == AVANCE                  # final con el avance del próximo episodio
    ...

Cada frase lleva:
* es (y en, si el vídeo también va en inglés): lo que dice la voz. Palabras clave en color:
  {+libre} verde (logros, hábitos buenos), {-deuda} rojo (deudas, hábitos malos), {!riesgo} amarillo (riesgos).
* clip: palabras EN INGLÉS para buscar el vídeo de lo que se VE (alternativas separadas por |).
* objeto (opcional): el objeto que nombra la voz, en inglés y tal cual («red mug», «phone»; alternativas con |:
  «envelope | letter paper»). El clip TIENE que enseñarlo. Si no se pone, se saca de la voz: «carta» → un sobre
  o una carta de papel, «teléfono» → un teléfono, «dinero» → dinero… (nunca otro objeto en su lugar).
* pin (opcional): id(s) de Pixabay fijos para esa frase.
* quien: a, b, ambos o nadie. Los personajes se reconocen por lo que hacen y por su objeto, nunca por su físico.
* voz (opcional): narrador (por defecto) o mujer (voz femenina: los personajes y los momentos clave).
* lugar (opcional): casa, cocina, ciudad, oficina, tienda o aeropuerto (para el plano neutro).
* giro (opcional, sí/no): aquí hay un giro: la música cambia justo en esta frase.
* grande (opcional, sí/no): la frase sale en MAYÚSCULAS (minigancho), en la misma línea fija de abajo.
* musica (opcional): la música cambia aquí a otro ambiente (triste en el dolor o la despedida, tension en el
  suspense, esperanza cuando algo sale bien…). Ponlo en los giros: la música solo cambia en los giros.
* efecto (opcional): efecto de sonido al empezar la frase: latido, golpe, whoosh, puerta, telefono, reloj o lluvia.
  La primera frase del gancho lleva un golpe aunque no se ponga nada; los giros, un «whoosh» suave.

EL GANCHO (primeros 3 s): la primera frase es una pregunta o una afirmación que impacta y deja intriga, con el
plano más fuerte y emotivo de la historia (sale con zoom lento hacia dentro), la música entra con un golpe y suena
un efecto que atrape.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

from .comun import ErrorConfig, clave, normalizar

IDIOMAS = ("es", "en")
QUIEN = ("a", "b", "ambos", "nadie")
VOCES = ("narrador", "mujer")
LUGARES = ("casa", "cocina", "ciudad", "oficina", "tienda", "aeropuerto")
MUSICAS = ("suspense", "intriga", "emotivo", "triste", "tension", "esperanza", "epico")
CABECERA = {"id", "modo", "idiomas", "voz_narrador", "voz_mujer", "formato"} | {f"{c}_{i}" for c in ("titulo", "miniatura", "pregunta", "siguiente") for i in IDIOMAS}
CAMPOS_FRASE = set(IDIOMAS) | {"clip", "objeto", "pin", "quien", "voz", "lugar", "giro", "grande", "musica", "efecto"}
COLOR_MARCA = {"+": "verde", "-": "rojo", "!": "amarillo"}
_MARCA = re.compile(r"\{([+\-!])([^{}]+)\}")
SI = ("si", "yes", "true", "1")


@dataclass
class Frase:
    texto: dict  # idioma -> texto con marcas {+...}
    clip: list[str]
    quien: str = "nadie"
    voz: str = "narrador"
    lugar: str = "casa"
    objeto: str = ""
    pin: list[int] = field(default_factory=list)
    giro: bool = False
    grande: bool = False
    seccion: int = 0
    musica: str = ""  # la música cambia AQUÍ a este ambiente (triste, tension, esperanza…)
    efecto: str = ""  # efecto de sonido al empezar la frase (latido, golpe, whoosh, puerta, telefono, reloj, lluvia)

    def limpio(self, idioma: str) -> str:
        """Texto para la voz (sin marcas de color)."""
        return _MARCA.sub(lambda m: m.group(2), self.texto[idioma]).strip()

    def palabras(self, idioma: str) -> list[tuple[str, str | None]]:
        """[(palabra, color o None)] en orden, para los subtítulos."""
        out = []
        pos = 0
        t = self.texto[idioma]
        for m in _MARCA.finditer(t):
            out += [(w, None) for w in t[pos:m.start()].split()]
            out += [(w, COLOR_MARCA[m.group(1)]) for w in m.group(2).split()]
            pos = m.end()
        out += [(w, None) for w in t[pos:].split()]
        juntas: list[tuple[str, str | None]] = []
        for w, c in out:  # la puntuación suelta ("…", "!") va pegada a la palabra anterior
            if juntas and not re.search(r"\w", w):
                juntas[-1] = (juntas[-1][0] + w, juntas[-1][1])
            else:
                juntas.append((w, c))
        return juntas


@dataclass
class Seccion:
    tipo: str  # gancho, capitulo, final, avance, short
    numero: int = 0
    titulo: dict = field(default_factory=dict)  # idioma -> título del capítulo
    rotulo: str = ""  # «AÑO 1», «1998»… (debajo del título)
    musica: str = "emotivo"
    frases: list[Frase] = field(default_factory=list)


@dataclass
class Guion:
    id: str
    modo: str
    idiomas: tuple
    cabecera: dict
    secciones: list[Seccion]
    archivo: str = ""
    formato: str = "documental"  # documental (16:9, ~9 min) o short (9:16, 60 s)

    def frases(self):
        return [f for s in self.secciones for f in s.frases]

    def nombre(self, idioma: str) -> str:
        return f"{self.id}_prueba_{idioma}" if self.modo == "prueba" else f"{self.id}_{idioma}"

    @property
    def vertical(self) -> bool:
        return self.formato == "short"

    def largo(self) -> "Guion":
        """El documental sin los bloques == SHORT."""
        return replace(self, secciones=[s for s in self.secciones if s.tipo != "short"])

    def shorts(self) -> list["Guion"]:
        """Un guion vertical de 60 s por cada bloque == SHORT n (cada uno es una historia completa)."""
        out = []
        for s in self.secciones:
            if s.tipo != "short":
                continue
            cab = dict(self.cabecera)
            for i in IDIOMAS:
                if s.titulo.get(i):
                    cab[f"titulo_{i}"] = s.titulo[i]
                    cab[f"miniatura_{i}"] = s.titulo[i].upper()
            gancho = replace(s, tipo="short")
            out.append(replace(self, id=f"{self.id}_short{s.numero}", cabecera=cab, secciones=[gancho], formato="short"))
        return out


def leer(texto: str, ruta: Path | str = "") -> Guion:
    ruta = Path(ruta)
    errores: list[str] = []
    cab: dict[str, str] = {}
    secciones: list[Seccion] = []
    bloques = re.split(r"\n\s*\n", normalizar(texto).strip())
    # idiomas: hay que saberlos antes de leer las frases
    m = re.search(r"^\s*idiomas\s*:\s*(.+)$", normalizar(texto), re.M | re.I)
    idiomas = tuple(i for i in IDIOMAS if i in re.findall(r"[a-z]+", (m.group(1) if m else "es").lower())) or ("es",)
    for b in bloques:
        lineas = [x.strip() for x in b.splitlines() if x.strip() and not x.strip().startswith("#")]
        if not lineas:
            continue
        campos: dict[str, str] = {}
        for linea in lineas:
            if linea.startswith("=="):
                partes = [p.strip() for p in linea.strip("= ").split("|")]
                cabeza = clave(partes[0])
                if cabeza == "gancho":
                    secciones.append(Seccion("gancho", musica="suspense"))
                elif cabeza == "final":
                    secciones.append(Seccion("final", musica="esperanza"))
                elif cabeza in ("avance", "proximo_episodio", "proximo"):
                    secciones.append(Seccion("avance", musica="intriga"))
                elif cabeza.startswith("short"):
                    n = re.findall(r"\d+", partes[0]) or ["1"]
                    tit = [t.strip() for t in (partes[1] if len(partes) > 1 else "").split("/")]
                    secciones.append(Seccion("short", int(n[0]), {"es": tit[0], "en": tit[-1]}, musica="suspense"))
                elif cabeza.startswith("capitulo"):
                    n = re.findall(r"\d+", partes[0])
                    if len(partes) < 2 or not n:
                        errores.append(f"La línea \"{linea}\" debe ser: == CAPITULO 1 | LA PROMESA | AÑO 1")
                        continue
                    tit = [t.strip() for t in partes[1].split("/")]
                    titulos = {"es": tit[0], "en": tit[1] if len(tit) > 1 else tit[0]}
                    secciones.append(Seccion("capitulo", int(n[0]), titulos, rotulo=partes[2] if len(partes) > 2 else ""))
                else:
                    errores.append(f"Sección desconocida \"{linea}\". Usa == GANCHO, == CAPITULO n | ..., == FINAL, == AVANCE o == SHORT n | título.")
                continue
            if ":" not in linea:
                errores.append(f"La línea \"{linea[:50]}\" no tiene \"campo: valor\".")
                continue
            k, v = linea.split(":", 1)
            campos[clave(k)] = v.strip()
        if not campos:
            continue
        if not secciones:  # cabecera
            for k, v in campos.items():
                if k not in CABECERA:
                    sug = difflib.get_close_matches(k, sorted(CABECERA), n=1, cutoff=0.6)
                    errores.append(f"El campo '{k}' no existe." + (f" ¿Querías decir '{sug[0]}'?" if sug else ""))
                cab[k] = v
            continue
        sec = secciones[-1]
        if set(campos) == {"musica"}:
            if campos["musica"] not in MUSICAS:
                errores.append(f"'musica' debe ser una de: {', '.join(MUSICAS)}. Ahora vale \"{campos['musica']}\".")
            sec.musica = campos["musica"]
            continue
        n_frase = len([f for s in secciones for f in s.frases]) + 1
        for k in campos:
            if k not in CAMPOS_FRASE | {"musica"}:
                sug = difflib.get_close_matches(k, sorted(CAMPOS_FRASE), n=1, cutoff=0.6)
                errores.append(f"Frase {n_frase}: el campo '{k}' no existe." + (f" ¿Querías decir '{sug[0]}'?" if sug else ""))
        for idioma in idiomas:
            if not campos.get(idioma):
                errores.append(f"Frase {n_frase}: falta '{idioma}:'.")
        if not campos.get("clip") and not campos.get("objeto") and not campos.get("pin"):
            errores.append(f"Frase {n_frase}: falta 'clip:' (palabras en inglés de lo que se ve).")
        quien = clave(campos.get("quien", "nadie"))
        if quien not in QUIEN:
            errores.append(f"Frase {n_frase}: 'quien' debe ser {', '.join(QUIEN)}.")
        voz = clave(campos.get("voz", "narrador"))
        if voz in ("ella", "femenina", "personaje"):
            voz = "mujer"
        if voz not in VOCES:
            errores.append(f"Frase {n_frase}: 'voz' debe ser narrador o mujer.")
        lugar = clave(campos.get("lugar", "casa"))
        if lugar not in LUGARES:
            errores.append(f"Frase {n_frase}: 'lugar' debe ser {', '.join(LUGARES)}.")
        musica_frase = clave(campos.get("musica", ""))
        if musica_frase and musica_frase not in MUSICAS:
            errores.append(f"Frase {n_frase}: 'musica' debe ser una de: {', '.join(MUSICAS)}.")
        from .efectos import TIPOS, tipo_de

        efecto = tipo_de(campos.get("efecto", "")) if campos.get("efecto") else ""
        if campos.get("efecto") and not efecto:
            errores.append(f"Frase {n_frase}: 'efecto' debe ser uno de: {', '.join(TIPOS)}.")
        pins = [int(x) for x in re.findall(r"\d+", campos.get("pin", ""))]
        objeto = campos.get("objeto", "").strip()
        clips = [c.strip() for c in campos.get("clip", "").split("|") if c.strip()]
        for o in reversed([o.strip() for o in objeto.split("|") if o.strip()]):
            if not any(o.lower() in c.lower() for c in clips):
                clips.insert(0, o)  # se busca también el objeto tal cual
        sec.frases.append(Frase({i: campos.get(i, "") for i in IDIOMAS if campos.get(i)}, clips, quien, voz, lugar, objeto,
                                pins, clave(campos.get("giro", "no")) in SI, clave(campos.get("grande", "no")) in SI,
                                len(secciones) - 1, musica_frase, efecto or ""))
    ident = cab.get("id") or re.sub(r"^(\d+).*", r"doc\1", ruta.stem)
    if not re.fullmatch(r"[a-z0-9_]{3,40}", ident or ""):
        errores.append("Falta 'id:' (por ejemplo id: doc01).")
    modo = cab.get("modo", "prueba")
    if modo not in ("prueba", "completo"):
        errores.append("'modo' debe ser prueba o completo.")
    formato = clave(cab.get("formato", "documental"))
    if formato not in ("documental", "short"):
        errores.append("'formato' debe ser documental o short.")
    if not any(s.tipo == "gancho" for s in secciones):
        errores.append("Falta la sección == GANCHO.")
    for s in secciones:
        if s.tipo == "short" and len(s.frases) < 4:
            errores.append(f"El == SHORT {s.numero} necesita una historia completa: gancho, desarrollo, giro y final (4 frases o más).")
    normales = [s for s in secciones if s.tipo != "short"]
    if modo == "completo" and formato == "documental" and (not normales or normales[-1].tipo != "avance"):
        errores.append("El documental completo tiene que terminar con == AVANCE (el avance del próximo episodio).")
    if errores:
        raise ErrorConfig(errores, str(ruta))
    return Guion(ident, modo, idiomas, cab, secciones, str(ruta), formato)


def cargar(ruta) -> Guion:
    ruta = Path(ruta)
    if not ruta.exists():
        raise ErrorConfig([f"No existe el archivo '{ruta}'."], str(ruta))
    return leer(ruta.read_text(encoding="utf-8"), ruta)
