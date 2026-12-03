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
    assert [s.tipo for s in g.secciones] == ["gancho", "capitulo"]
    f = g.frases()[1]
    assert f.objeto == "phone" and f.quien == "a" and ("domingo.", "verde") in f.palabras("es")
    assert any(f.voz == "mujer" for f in g.frases())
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


def test_musica_por_trozos_de_20_s_con_respiro():
    t = mu.trozos([14, 38], [3, 7, 11, 14, 19, 24, 29, 33, 38, 43, 48, 53], 60)
    assert t[0][0] == 0 and t[-1][1] == 60
    assert max(b - a for a, b in t) <= mu.MAX_TROZO + 1e-6
    assert all(abs(t[k + 1][0] - t[k][1] - mu.RESPIRO) < 1e-6 for k in range(len(t) - 1))
    assert 14 in [a for a, _ in t] and 38 in [a for a, _ in t]  # cambia en la escena nueva y en el giro
    largo = mu.trozos([], [], 545)
    assert max(b - a for a, b in largo) <= mu.MAX_TROZO + 1e-6 and largo[-1][1] == 545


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
