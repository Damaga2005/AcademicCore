# SPDX-License-Identifier: MIT
"""Ola 53 (§6.12, opcional): la animación de los pasos como vídeo MP4.

El codificador es ``ffmpeg`` (programa externo). Oráculos:

- **Contenedor y tiempos**: un lector propio de cajas ISO BMFF (``ftyp``,
  ``mvhd``, ``tkhd``, ``mdhd``, ``stsd``, ``stts``), escrito aquí sin
  ``ffmpeg``: códec, tamaño, número de fotogramas y duración de cada uno.
- **Píxeles**: con ``sin_perdida=True`` (``libx264rgb -qp 0``) cada fotograma
  decodificado debe ser **idéntico** al paso dibujado aparte. El decodificador
  es también ``ffmpeg``: no es un oráculo independiente del códec, pero sí del
  código de esta ola (orden de canales, repeticiones, relleno de filas).
- **``fotograma_bytes``** contra ``fotograma_rgb`` (ya comprobado contra
  ``QImage.pixelColor`` en la ola 51).

Lo que no se comprueba: que lo abran los reproductores reales (navegador,
móvil); solo que es H.264 ``yuv420p``, que es lo que suelen admitir.
"""

from __future__ import annotations

import os
import shutil
import struct
import subprocess

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.circuits.circuits import dibujo as B  # noqa: E402
from tests.test_circuits_ci7_ola51_exporta_pasos import bjt_ac, rc  # noqa: E402

requiere_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None,
                                     reason="ffmpeg no está instalado")


# ---------------------------------------------------------------------------
# Lector mínimo de MP4 (ISO/IEC 14496-12), independiente de ffmpeg
# ---------------------------------------------------------------------------

_CONTENEDORES = {b"moov", b"trak", b"mdia", b"minf", b"stbl"}


def _cajas(datos, ini=0, fin=None):
    fin = len(datos) if fin is None else fin
    i = ini
    while i + 8 <= fin:
        tam, tipo = struct.unpack(">I4s", datos[i:i + 8])
        cab = 8
        if tam == 1:
            tam = struct.unpack(">Q", datos[i + 8:i + 16])[0]
            cab = 16
        elif tam == 0:
            tam = fin - i
        assert tam >= cab and i + tam <= fin, "caja mal formada"
        yield tipo, i + cab, i + tam
        i += tam


def _busca(datos, ruta, ini=0, fin=None):
    for tipo, a, b in _cajas(datos, ini, fin):
        if tipo == ruta[0]:
            if len(ruta) == 1:
                return a, b
            assert tipo in _CONTENEDORES
            return _busca(datos, ruta[1:], a, b)
    raise AssertionError(f"falta la caja {ruta[0]!r}")


def lee_mp4(ruta):
    d = ruta.read_bytes()
    a, _b = _busca(d, [b"ftyp"])
    marca = d[a:a + 4]
    a, _b = _busca(d, [b"moov", b"trak", b"tkhd"])
    off = a + (88 if d[a] == 1 else 76)         # ancho y alto, 16.16, tras la matriz
    ancho, alto = (v >> 16 for v in struct.unpack(">II", d[off:off + 8]))
    a, _b = _busca(d, [b"moov", b"trak", b"mdia", b"mdhd"])
    ver = d[a]
    escala = struct.unpack(">I", d[a + (20 if ver == 1 else 12):][:4])[0]
    a, _b = _busca(d, [b"moov", b"trak", b"mdia", b"minf", b"stbl", b"stsd"])
    codec = d[a + 12:a + 16]
    a, _b = _busca(d, [b"moov", b"trak", b"mdia", b"minf", b"stbl", b"stts"])
    n = struct.unpack(">I", d[a + 4:a + 8])[0]
    deltas = []
    for k in range(n):
        cuenta, delta = struct.unpack(">II", d[a + 8 + 8 * k:a + 16 + 8 * k])
        deltas += [delta] * cuenta
    return {"marca": marca, "ancho": ancho, "alto": alto, "codec": codec,
            "fotogramas_ms": [1000 * x / escala for x in deltas]}


def decodifica(ruta, ancho, alto):
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "pipe:1"], capture_output=True, check=True).stdout
    n = ancho * alto * 3
    assert len(crudo) % n == 0
    return [crudo[i:i + n] for i in range(0, len(crudo), n)]


def _pagina(qtbot, pasos, w, h):
    from academic_core.ui import exporta_pasos as E
    page = E._pagina(pasos, None, w, h)
    qtbot.addWidget(page)
    return page


# ---------------------------------------------------------------------------
# Piezas puras
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(("ms", "reps"), [
    ([60], [2]), ([20], [1]), ([0], [1]), ([1000], [25]), ([1019], [25]), ([1021], [26]),
    ([60, 1500, 333], [2, 38, 8]),
])
def test_repeticiones_cubren_la_duracion(ms, reps):
    from academic_core.ui.exporta_pasos import repeticiones_mp4
    assert repeticiones_mp4(ms) == reps


def test_la_duracion_redondeada_queda_a_medio_fotograma():
    from academic_core.ui.exporta_pasos import FPS_MP4, repeticiones_mp4
    medio = 1000 / FPS_MP4 / 2
    for d in range(40, 5000, 7):
        (n,) = repeticiones_mp4([d])
        assert abs(n * 1000 / FPS_MP4 - d) <= medio + 1e-9, d


def test_fotograma_bytes_coincide_con_fotograma_rgb(qtbot):
    from academic_core.ui import exporta_pasos as E
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    page = _pagina(qtbot, pasos, 322, 200)       # ancho no múltiplo de 8
    for i in range(len(pasos)):
        page.go(i)
        crudo = E.fotograma_bytes(page.canvas, 322, 200)
        rgb = E.fotograma_rgb(page.canvas, 322, 200)
        assert crudo == bytes(c for px in rgb for c in px), i


# ---------------------------------------------------------------------------
# Con ffmpeg
# ---------------------------------------------------------------------------

@requiere_ffmpeg
def test_mp4_h264_yuv420p_con_las_duraciones_de_la_reproduccion(qapp, tmp_path):
    from academic_core.ui import exporta_pasos as E
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    (ruta,) = E.exporta_pasos(pasos, tmp_path / "s.mp4", ancho=480, alto=300)
    info = lee_mp4(ruta)
    assert info["codec"] == b"avc1" and (info["ancho"], info["alto"]) == (480, 300)
    reps = E.repeticiones_mp4(E.duraciones_ms(pasos, 1.0))
    assert info["fotogramas_ms"] == pytest.approx([40.0] * sum(reps))
    pix = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=pix_fmt", "-of", "csv=p=0", str(ruta)],
                         capture_output=True, text=True, check=True).stdout.strip()
    assert pix == "yuv420p"
    assert not list(tmp_path.glob("*.parcial*"))


@requiere_ffmpeg
def test_la_velocidad_acorta_el_video(qapp, tmp_path):
    from academic_core.ui import exporta_pasos as E
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    (r1,) = E.exporta_pasos(pasos, tmp_path / "a.mp4", ancho=320, alto=200)
    (r2,) = E.exporta_pasos(pasos, tmp_path / "b.mp4", ancho=320, alto=200, velocidad=2.0)
    n1, n2 = len(lee_mp4(r1)["fotogramas_ms"]), len(lee_mp4(r2)["fotogramas_ms"])
    assert n2 == sum(E.repeticiones_mp4(E.duraciones_ms(pasos, 2.0))) and n2 < n1


@requiere_ffmpeg
def test_sin_perdida_cada_fotograma_es_su_paso(qtbot, tmp_path):
    from academic_core.ui import exporta_pasos as E
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    w, h = 320, 200
    (ruta,) = E.exporta_pasos(pasos, tmp_path / "s.mp4", ancho=w, alto=h, sin_perdida=True)
    frames = decodifica(ruta, w, h)
    page = _pagina(qtbot, pasos, w, h)
    esperado = []
    for i, n in enumerate(E.repeticiones_mp4(E.duraciones_ms(pasos, 1.0))):
        page.go(i)
        esperado += [E.fotograma_bytes(page.canvas, w, h)] * n
    assert len(frames) == len(esperado)
    for k, (a, b) in enumerate(zip(frames, esperado)):
        assert a == b, k
    assert len(set(esperado)) > 1                 # los pasos se distinguen


@requiere_ffmpeg
def test_con_perdida_cada_fotograma_se_parece_a_su_paso(qtbot, tmp_path):
    from academic_core.ui import exporta_pasos as E
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    w, h = 320, 200
    (ruta,) = E.exporta_pasos(pasos, tmp_path / "s.mp4", ancho=w, alto=h)
    frames = decodifica(ruta, w, h)
    page = _pagina(qtbot, pasos, w, h)
    fotos = []
    for i in range(len(pasos)):
        page.go(i)
        fotos.append(E.fotograma_bytes(page.canvas, w, h))
    k = 0
    for i, n in enumerate(E.repeticiones_mp4(E.duraciones_ms(pasos, 1.0))):
        for _ in range(n):
            err = [sum(abs(a - b) for a, b in zip(frames[k], f)) / len(f) for f in fotos]
            assert err[i] < 6, (i, err[i])
            assert err[i] == min(err), (i, err)   # el más parecido es su propio paso
            k += 1


@pytest.mark.parametrize(("kw", "exc", "msg"), [
    ({"ancho": 321}, ValueError, "pares"),
    ({"alto": 201}, ValueError, "pares"),
])
def test_tamanos_impares_se_rechazan(qapp, tmp_path, kw, exc, msg):
    from academic_core.ui.exporta_pasos import exporta_pasos
    with pytest.raises(exc, match=msg):
        exporta_pasos(B.pasos(rc(), "continua"), tmp_path / "a.mp4", **kw)
    assert not list(tmp_path.iterdir())


def test_sin_ffmpeg_falla_con_mensaje_y_no_escribe(qapp, tmp_path, monkeypatch):
    from academic_core.ui import exporta_pasos as E
    monkeypatch.setattr(E, "ffmpeg", lambda: None)
    with pytest.raises(RuntimeError, match="ffmpeg"):
        E.exporta_pasos(B.pasos(rc(), "continua"), tmp_path / "a.mp4")
    assert not list(tmp_path.iterdir())


def test_si_ffmpeg_falla_no_queda_fichero(qapp, tmp_path, monkeypatch):
    from academic_core.ui import exporta_pasos as E
    falso = shutil.which("false")
    if falso is None:
        pytest.skip("no hay /bin/false")
    monkeypatch.setattr(E, "ffmpeg", lambda: falso)
    with pytest.raises(OSError, match="ffmpeg no pudo"):
        E.exporta_pasos(B.pasos(rc(), "continua"), tmp_path / "a.mp4", ancho=160, alto=100)
    assert not list(tmp_path.iterdir())


@requiere_ffmpeg
def test_si_ya_habia_un_mp4_un_fallo_no_lo_rompe(qapp, tmp_path, monkeypatch):
    from academic_core.ui import exporta_pasos as E
    destino = tmp_path / "a.mp4"
    destino.write_bytes(b"anterior")
    monkeypatch.setattr(E, "ffmpeg", lambda: shutil.which("false"))
    with pytest.raises(OSError):
        E.exporta_pasos(B.pasos(rc(), "continua"), destino, ancho=160, alto=100,
                        sobrescribir=True)      # que falle ffmpeg, no la comprobación de destino
    assert destino.read_bytes() == b"anterior"


# --- en la página ----------------------------------------------------------

@pytest.fixture
def page(qtbot):
    from academic_core.ui.schematic import TransformPage
    w = TransformPage()
    qtbot.addWidget(w)
    return w


@requiere_ffmpeg
def test_exportar_mp4_desde_la_pagina(page, tmp_path):
    pasos = B.pasos(rc(), "continua")
    page.set_pasos(pasos)
    page.go(1)
    out = page.exportar_pasos(str(tmp_path / "p.mp4"))
    assert out and lee_mp4(out[0])["codec"] == b"avc1"
    assert page.index == 1


def test_sin_ffmpeg_la_pagina_lo_dice(page, tmp_path, monkeypatch):
    from academic_core.ui import exporta_pasos as E
    vistos = []
    monkeypatch.setattr("academic_core.ui.errors.show_ui_error",
                        lambda _w, exc, _t="": vistos.append(str(exc)))
    monkeypatch.setattr(E, "ffmpeg", lambda: None)
    page.set_pasos(B.pasos(rc(), "continua"))
    assert page.exportar_pasos(str(tmp_path / "p.mp4")) == []
    assert vistos and "ffmpeg" in vistos[0]
