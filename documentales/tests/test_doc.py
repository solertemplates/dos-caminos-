"""Pruebas sin red de los documentales: guion, música por trozos, objeto tal cual y textos."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from doc import clips as cl  # noqa: E402
from doc import guion as gu  # noqa: E402
from doc import musica as mu  # noqa: E402
from doc import voz as vz  # noqa: E402
from doc.comun import ErrorConfig  # noqa: E402

EJEMPLO = Path(__file__).resolve().parents[1] / "episodios" / "01_la_llamada_del_domingo.txt"


def test_lee_el_guion():
    g = gu.cargar(EJEMPLO)
    assert g.id == "doc01" and g.modo == "prueba" and g.idiomas == ("es",)
    assert [s.tipo for s in g.secciones] == ["gancho", "capitulo", "short"]
    f = g.frases()[2]
    assert f.objeto == "phone" and f.quien == "a" and ("domingo.", "verde") in f.palabras("es")
    assert any(f.voz == "mujer" for f in g.frases())
    assert g.frases()[0].efecto == "latido" and g.frases()[0].limpio("es").startswith("¿")
    assert g.secciones[1].titulo["es"] == "LA DESPEDIDA" and g.secciones[1].rotulo == "AÑO 1"


def test_errores_del_guion():
    with pytest.raises(ErrorConfig) as e:
        gu.leer("id: doc09\n\n== GANCHO\n\nes: Hola.\nclip: city\nquien: sarah\nlugr: casa")
    s = str(e.value)
    assert "'quien' debe ser" in s and "¿Querías decir 'lugar'?" in s


def test_el_gancho_dura_unos_15_segundos():
    g = gu.cargar(EJEMPLO)
    palabras = sum(len(f.limpio("es").split()) for f in g.secciones[0].frases)
    assert 22 <= palabras <= 48


def test_la_musica_solo_cambia_en_los_giros_con_respiro():
    t = mu.trozos([14, 38], [3, 7, 11, 14, 19, 24, 29, 33, 38, 43, 48, 53], 60)
    assert [a for a, _ in t] == [0, 14, 38]  # solo en los giros / secciones, no en cada escena
    assert t[-1][1] == 60
    assert all(abs(t[k + 1][0] - t[k][1] - mu.RESPIRO) < 1e-6 for k in range(len(t) - 1))
    assert mu.trozos([], [], 545) == [(0.0, 545)]


def test_subtitulos_una_linea_fija():
    from doc import montaje as mo

    g = gu.cargar(Path(__file__).resolve().parent.parent / "episodios" / "01_la_llamada_del_domingo.txt")
    for f in g.frases():
        p = f.palabras("es")
        grupos = mo.lineas_sub(p)
        assert sum(len(x) for x in grupos) == len(p)
        assert all(sum(len(p[k][0]) for k in x) + len(x) - 1 <= mo.MAX_LETRAS for x in grupos)


def test_efectos_tipos_y_sinteticos():
    from doc import efectos as ef

    assert ef.tipo_de("Latido") == "latido" and ef.tipo_de("portazo") == "puerta" and ef.tipo_de("xx") is None
    for tipo in ef.TIPOS:
        x = ef.sintetico(tipo, 1.5)
        assert len(x) > 0 and abs(float(abs(x).max()) - 1.0) < 1e-3


def _cand(tags):
    return cl.Candidato("pixabay", 1, "u", 1920, 1080, 15.0, set(tags), 1000)


def test_el_objeto_sale_tal_cual():
    b = cl.Buscador.__new__(cl.Buscador)
    assert b.puntuar(_cand({"red", "mug", "coffee"}), "red mug", "a", 5, "red mug") is not None
    assert b.puntuar(_cand({"mug", "coffee"}), "red mug", "a", 5, "red mug") is None  # no es roja
    assert b.puntuar(_cand({"piggy bank", "coins", "red"}), "red mug", "a", 5, "red mug") is None  # otra cosa
    assert b.puntuar(_cand({"phone", "call", "laptop"}), "phone call", "a", 5, "phone") is None  # sobra el portátil


def test_repartir_tiempos():
    t = vz.repartir("Dos hermanos. El mismo avión.", 2.0)
    assert len(t) == 5 and t[-1][2] == pytest.approx(2.0)


def test_clips_prohibidos_y_palabras_de_la_voz(tmp_path, monkeypatch):
    from doc import prohibidos
    from doc.clips import Buscador, Candidato, palabras_voz

    f = tmp_path / "p.txt"
    f.write_text("# comentario\n123  # usado\n456\n", encoding="utf-8")
    assert prohibidos.cargar(f) == {123, 456}
    assert len(prohibidos.cargar()) >= 50  # la lista real del repositorio
    monkeypatch.setenv("PIXABAY_API_KEY", "12345678-0123456789abcdef0123456789")
    b = Buscador(tmp_path, prohibidos={123})
    assert b.prohibido(Candidato("pixabay", 123, "u", 1920, 1080, 10))
    assert not b.prohibido(Candidato("pixabay", 999, "u", 1920, 1080, 10))
    assert palabras_voz("Uno llamó a su madre cada domingo desde el aeropuerto") == ["call", "mother", "sunday", "airport"]


def test_si_la_voz_dice_carta_sale_una_carta(tmp_path, monkeypatch):
    monkeypatch.setenv("PIXABAY_API_KEY", "12345678-0123456789abcdef0123456789")
    b = cl.Buscador(tmp_path, prohibidos=set())
    o = cl.objeto_de_la_voz("Diez años después, una carta lo cambió todo.")
    placa = cl.Candidato("pixabay", 1, "u", 1920, 1080, 15, {"plaque", "letters", "history"}, 100)
    sobre = cl.Candidato("pixabay", 2, "u", 1920, 1080, 15, {"envelope", "mail", "table"}, 100)
    velas = cl.Candidato("pixabay", 3, "u", 1920, 1080, 15, {"candle", "table", "home"}, 100)
    assert b.puntuar(placa, "envelope", "nadie", 5, o) is None
    assert b.puntuar(velas, "envelope", "nadie", 5, o) is None
    assert b.puntuar(sobre, "envelope", "nadie", 5, o) is not None


def test_shorts_y_planos_de_2_a_4_s():
    from doc import montaje as mo

    g = gu.cargar(Path(__file__).resolve().parent.parent / "episodios" / "01_la_llamada_del_domingo.txt")
    assert all(s.tipo != "short" for s in g.largo().secciones)
    sh = g.shorts()
    assert len(sh) == 1 and sh[0].vertical and sh[0].id == "doc01_short1" and len(sh[0].frases()) >= 4
    for span in (2.1, 3.9, 5.0, 7.3, 11.0):
        assert all(1.9 <= d <= 4.0 + 1e-9 for d in mo.partir(span)) or span < 2
    mo.poner_formato(True)
    assert (mo.ANCHO, mo.ALTO) == (1080, 1920)
    mo.poner_formato(False)
    assert (mo.ANCHO, mo.ALTO) == (1920, 1080)


def test_el_completo_termina_con_avance():
    texto = "id: doc09\nmodo: completo\n\n== GANCHO\n\nes: Hola.\nclip: rain"
    with pytest.raises(ErrorConfig):
        gu.leer(texto)
