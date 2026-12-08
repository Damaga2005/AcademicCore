"""DL-11 §13.4 paso 2 y 3: preparar la imagen (recorte, perspectiva, enderezado) y las cajas
que se superponen al borrador.

Oráculos, todos **ajenos al código que se prueba**:

- inclinación: la prueba gira la imagen con PIL un ángulo que ella elige; lo medido tiene
  que deshacer ese giro (tolerancia 1,0°: el error medido en estas imágenes fue ≤ 0,5°;
  el margen es para que un cambio de versión de OpenCV/PIL no la rompa sin motivo);
- perspectiva: la prueba deforma una hoja con una homografía que ella construye y sabe
  dónde quedan las esquinas; con esas esquinas, la hoja vuelve a su forma (la tinta
  enderezada coincide con la original) y la expresión se lee;
- esquinas propuestas: a ≤ 2 % de la diagonal de las verdaderas (medido: ≤ 4 px);
- recorte: igual que cortar la matriz de píxeles;
- cajas superpuestas: caen sobre el carácter que la prueba dibujó en esa posición.

La **medición de «fotos» sintéticas** (giro, perspectiva, luz desigual, desenfoque, ruido y
JPEG) imprime aciertos con y sin preparar; lo único que se exige es **ninguna lectura
errónea sin marcar**. No hay umbral de acierto: lo acuerda la persona responsable (§13).
No son fotos reales ni manuscrito: eso no está medido.
"""
from __future__ import annotations

import io
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_dl11_lectura import _al_azar, _maqueta
from test_dl11_vision import FUENTES, _expresion, _hace_falta, _tabla, _tabla_al_azar

from academic_core.domain.digital.boolean import parse_expr

TOL_GRADOS = 1.0


@pytest.fixture
def V():
    _hace_falta(*FUENTES.values())
    from academic_core.infrastructure import vision
    return vision


@pytest.fixture
def LI():
    _hace_falta(*FUENTES.values())
    from academic_core.application import digital_lectura_imagen
    return digital_lectura_imagen


def _gris(png: bytes):
    import cv2
    import numpy as np
    return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)


def _png(gris) -> bytes:
    from PIL import Image
    b = io.BytesIO()
    Image.fromarray(gris).save(b, "PNG")
    return b.getvalue()


def _girar_pil(png: bytes, grados: float):
    import numpy as np
    from PIL import Image
    im = Image.open(io.BytesIO(png)).convert("L")
    return np.array(im.rotate(grados, expand=True, fillcolor=255, resample=Image.BICUBIC))


_TABLA = ("AB", ("F",), [("00", "0"), ("01", "1"), ("10", "1"), ("11", "0")])


def _muestras():
    return {
        "expresion": _expresion(list("F=A·B+C·D"), [(2, 2, 1)], FUENTES["sans"]),
        "rejilla": _tabla(*_TABLA, "rejilla"),
        "texto": _tabla(*_TABLA, "texto"),
    }


# -- inclinación -------------------------------------------------------------------------------

@pytest.mark.parametrize("tipo", ["expresion", "rejilla", "texto"])
def test_inclinacion_deshace_el_giro(V, tipo):
    png = _muestras()[tipo]
    errores = []
    for a in (-14, -9, -5, -2, 0, 2, 5, 9, 14):
        medido = V.inclinacion(_girar_pil(png, a))
        errores.append(abs(medido + a))
        assert abs(medido + a) <= TOL_GRADOS, (a, medido)
    print(f"\nDL-11 inclinación {tipo}: error máximo {max(errores):.2f}°")


def test_sin_inclinacion_no_gira_lo_que_esta_derecho(V):
    g = _gris(_muestras()["expresion"])
    img, a = V.sin_inclinacion(g)
    assert a == 0.0 and img is g
    img, a = V.sin_inclinacion(_girar_pil(_muestras()["expresion"], 0.5))
    assert a == 0.0                         # por debajo de MIN_GIRO no se interpola
    import numpy as np
    blanco = np.full((60, 200), 255, np.uint8)
    assert V.inclinacion(blanco) == 0.0     # sin tinta: nada que medir


@pytest.mark.parametrize("grados", [-10, -6, 6, 10])
def test_enderezar_y_leer(LI, grados):
    chars, barras, texto = list("F=A·B+C"), [(4, 4, 1)], "A*B'+C"
    girada = _png(_girar_pil(_expresion(chars, barras, FUENTES["serif"]), grados))
    derecha, girado = LI.enderezar(girada)
    assert abs(girado + grados) <= TOL_GRADOS
    lec = LI.leer_expresion(derecha).lectura
    assert lec.expr == parse_expr(texto) or lec.revisar, lec.texto


# -- perspectiva -------------------------------------------------------------------------------

def _foto(png: bytes, rng: random.Random, *, ruido=True):
    """Una «foto» de la imagen impresa: hoja con margen, girada y en perspectiva sobre un
    fondo oscuro; con ``ruido``, además luz desigual, desenfoque, grano y JPEG.
    Devuelve (bytes, esquinas verdaderas de la hoja, tamaño de la hoja)."""
    import cv2
    import numpy as np
    g = _gris(png)
    h, w = g.shape
    m = max(h, w) // 6
    hoja = cv2.copyMakeBorder(g, m, m, m, m, cv2.BORDER_CONSTANT, value=255)
    ph, pw = hoja.shape
    ancho, alto = pw + 2 * m + 80, ph + 2 * m + 80
    src = np.float32([[0, 0], [pw, 0], [pw, ph], [0, ph]])
    giro = np.radians(rng.uniform(-8, 8))
    dst = []
    for x, y in src:
        x2 = x - pw / 2 + rng.uniform(-0.08, 0.08) * pw
        y2 = y - ph / 2 + rng.uniform(-0.08, 0.08) * ph
        dst.append([ancho / 2 + x2 * np.cos(giro) - y2 * np.sin(giro),
                    alto / 2 + x2 * np.sin(giro) + y2 * np.cos(giro)])
    dst = np.float32(dst)
    hm = cv2.getPerspectiveTransform(src, dst)
    fondo = np.full((alto, ancho), rng.randint(40, 110), np.uint8)
    out = cv2.warpPerspective(hoja, hm, (ancho, alto), flags=cv2.INTER_LINEAR)
    mascara = cv2.warpPerspective(np.full_like(hoja, 255), hm, (ancho, alto),
                                  flags=cv2.INTER_NEAREST)
    img = np.where(mascara > 0, out, fondo).astype(np.float32)
    if ruido:
        img = img * (0.85 + 0.15 * np.linspace(0, 1, ancho))[None, :]
        img = cv2.GaussianBlur(img, (0, 0), rng.uniform(0.5, 1.1))
        img += np.random.default_rng(rng.randint(0, 10 ** 6)).normal(0, 5, img.shape)
    img = np.clip(img, 0, 255).astype(np.uint8)
    if ruido:
        _ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
        return buf.tobytes(), [tuple(map(float, p)) for p in dst], (pw, ph)
    return _png(img), [tuple(map(float, p)) for p in dst], (pw, ph)


def test_perspectiva_con_las_esquinas_verdaderas_devuelve_la_hoja(LI):
    import cv2
    import numpy as np
    png = _expresion(list("A+B·C"), [(0, 0, 1)], FUENTES["sans"])
    for s in range(4):
        datos, esquinas, (pw, ph) = _foto(png, random.Random(300 + s), ruido=False)
        plana = _gris(LI.corregir_perspectiva(datos, [(round(x), round(y)) for x, y in esquinas]))
        # tinta de la hoja original (con el margen) frente a la enderezada, al mismo tamaño
        g = _gris(png)
        m = max(g.shape) // 6
        hoja = cv2.copyMakeBorder(g, m, m, m, m, cv2.BORDER_CONSTANT, value=255) < 128
        plana = cv2.resize(plana, (pw, ph), interpolation=cv2.INTER_AREA) < 128
        k = np.ones((5, 5), np.uint8)
        cubre = (hoja & (cv2.dilate(plana.astype(np.uint8), k) > 0)).sum() / hoja.sum()
        sobra = (plana & (cv2.dilate(hoja.astype(np.uint8), k) == 0)).sum() / max(plana.sum(), 1)
        assert cubre >= 0.95 and sobra <= 0.05, (s, cubre, sobra)
        lec = LI.leer_expresion(LI.corregir_perspectiva(
            datos, [(round(x), round(y)) for x, y in esquinas])).lectura
        assert lec.expr == parse_expr("A'+B*C") or lec.revisar, lec.texto


def test_esquinas_propuestas_cerca_de_las_verdaderas(V, LI):
    import numpy as np
    errores = []
    for s in range(8):
        rng = random.Random(400 + s)
        png = (_expresion(list("A+B"), [], FUENTES["mono"]) if s % 2
               else _tabla(*_tabla_al_azar(rng, 2), "rejilla"))
        datos, esquinas, _t = _foto(png, rng)
        p = LI.proponer_esquinas(datos)
        assert p is not None, s
        diag = float(np.hypot(*_gris(datos).shape))
        e = np.linalg.norm(V._ordenar(p) - V._ordenar(esquinas), axis=1)
        errores.append(float(e.max()))
        assert e.max() <= 0.02 * diag, (s, e)
    print(f"\nDL-11 esquinas propuestas: error máximo {max(errores):.1f} px")


def test_sin_hoja_no_se_proponen_esquinas(V):
    import numpy as np
    assert V.esquinas_papel(np.full((200, 300), 255, np.uint8)) is None
    assert V.esquinas_papel(np.full((200, 300), 90, np.uint8)) is None
    assert V.esquinas_papel(_gris(_muestras()["expresion"])) is None   # todo es hoja
    hoja = np.full((200, 300), 60, np.uint8)
    hoja[90:110, 140:160] = 250                     # un brillo pequeño no es una hoja
    assert V.esquinas_papel(hoja) is None


def test_esquinas_que_no_valen(LI):
    datos = _muestras()["expresion"]
    for malas in ([(0, 0), (50, 0), (50, 30)],                       # tres
                  [(0, 0), (10, 0), (20, 0), (30, 0)],               # en línea
                  [(0, 0), (100, 0), (20, 20), (0, 100)]):           # cóncavo
        with pytest.raises(ValueError):
            LI.corregir_perspectiva(datos, malas)


# -- recorte y borde ---------------------------------------------------------------------------

def test_recortar_es_cortar_la_matriz(LI):
    import numpy as np
    datos = _muestras()["rejilla"]
    g = _gris(datos)
    assert np.array_equal(_gris(LI.recortar(datos, (10, 15, 120, 90))), g[15:90, 10:120])
    assert np.array_equal(_gris(LI.recortar(datos, (120, 90, 10, 15))), g[15:90, 10:120])
    _h, w = g.shape
    assert _gris(LI.recortar(datos, (-50, -50, w + 50, 40))).shape == (40, w)
    for vacio in ((10, 10, 12, 80), (w + 5, 0, w + 50, 40), (5, 5, 5, 5)):
        with pytest.raises(ValueError):
            LI.recortar(datos, vacio)
    with pytest.raises(ValueError):
        LI.recortar(b"", (0, 0, 10, 10))


def test_limpiar_borde_quita_el_canto_y_no_lo_que_entra(V):
    import numpy as np
    g = np.full((200, 300), 230, np.uint8)
    g[194:198, 10:290] = 40                         # canto de la hoja, todo en la franja
    g[0:120, 0:3] = 40                              # y otro en el lado izquierdo
    g[150:154, 2:150] = 0                           # una raya que entra hacia dentro
    g[80:120, 100:130] = 0                          # algo en el centro
    out = V.limpiar_borde(g)
    assert (out[194:198, 10:290] > 200).all()
    assert (out[0:30, 0:3] > 200).all()
    assert (out[150:154, 2:150] == 0).all() and (out[80:120, 100:130] == 0).all()


# -- cajas superpuestas (§13.4 paso 3) ---------------------------------------------------------

def test_cajas_de_la_expresion_sobre_cada_caracter(LI):
    from PIL import ImageFont
    chars, barras = list("F=A+B·C"), [(2, 2, 1), (4, 6, 1)]
    png = _expresion(chars, barras, FUENTES["sans"])
    b = LI.leer_expresion(png)
    lec = b.lectura
    # el «·» de esta fuente lo lee el OCR «-»: entonces no hay expresión, pero las cajas
    # están igual (también en una lectura fallida se superpone lo leído)
    assert (lec.expr == parse_expr("A'+(B*C)'") and lec.nombre == "F") or lec.revisar
    # dónde dibujó la prueba cada carácter (la misma cuenta que ``_expresion``)
    f = ImageFont.truetype(FUENTES["sans"], 40)
    texto, xs = "", []
    for c in chars:
        if c == "+":
            texto += " "
        x0 = f.getlength(texto)
        texto += c
        xs.append((20 + x0, 20 + f.getlength(texto)))
        if c == "+":
            texto += " "
    letras = [e for e in b.elementos if e.texto != "barra"]
    assert len(letras) == len(chars)
    h, w = _gris(png).shape
    for e, (x0, x1) in zip(letras, xs):
        assert 0 <= e.x0 < e.x1 <= w and 0 <= e.y0 < e.y1 <= h
        assert x0 - 3 <= (e.x0 + e.x1) / 2 <= x1 + 3, (e, x0, x1)
    barras_ = [e for e in b.elementos if e.texto == "barra"]
    assert len(barras_) == 2 and all(e.y1 <= min(x.y0 for x in letras) + 2 for e in barras_)
    assert not any(e.dudoso for e in b.elementos)


def test_cajas_de_las_tablas(LI):
    b = LI.leer_tabla(_muestras()["rejilla"])
    assert b.lectura.tabla is not None
    assert len(b.elementos) == sum(len(f) for f in b.celdas) == 15
    assert [e.texto for e in b.elementos[:3]] == ["A", "B", "F"]
    b = LI.leer_tabla(_muestras()["texto"])
    assert b.lectura.tabla is not None
    assert len(b.elementos) == sum(len(f) for f in b.celdas)
    assert all(e.x1 > e.x0 and e.y1 > e.y0 for e in b.elementos)


# -- medición: «fotos» sintéticas --------------------------------------------------------------

def _preparar(LI, datos, esquinas=None):
    e = esquinas if esquinas is not None else LI.proponer_esquinas(datos)
    if e is None:
        return None
    d = LI.corregir_perspectiva(datos, [(round(x), round(y)) for x, y in e])
    return LI.enderezar(d)[0]


def test_medicion_fotos_sinteticas_sin_errores_silenciosos(LI):
    cuenta: dict[tuple[str, str], dict[str, int]] = {}
    silenciosas = []

    def anota(tipo, via, clase, que):
        d = cuenta.setdefault((tipo, via), {})
        d[clase] = d.get(clase, 0) + 1
        if clase == "SILENCIOSA":
            silenciosas.append((tipo, via, que))

    for s in range(10):
        rng = random.Random(5000 + s)
        chars, barras, texto = _maqueta(_al_azar(rng, rng.choice((1, 2))))
        datos, esquinas, _t = _foto(_expresion(chars, barras, FUENTES[rng.choice(
            sorted(FUENTES))]), rng)
        for via, d in (("sin preparar", datos), ("esquinas propuestas", _preparar(LI, datos)),
                       ("esquinas verdaderas", _preparar(LI, datos, esquinas))):
            if d is None:
                anota("expresión", via, "sin esquinas", texto)
                continue
            lec = LI.leer_expresion(d).lectura
            clase = ("exacta" if lec.expr == parse_expr(texto) and not lec.revisar
                     else "marcada" if lec.revisar or lec.expr is None else "SILENCIOSA")
            anota("expresión", via, clase, (texto, lec.texto))
    for s in range(6):
        rng = random.Random(7000 + s)
        estilo = ("rejilla", "html", "texto")[s % 3]
        ent, sal, filas = _tabla_al_azar(rng, 2 + s % 2)
        datos, esquinas, _t = _foto(_tabla(ent, sal, filas, estilo), rng)
        for via, d in (("sin preparar", datos), ("esquinas propuestas", _preparar(LI, datos)),
                       ("esquinas verdaderas", _preparar(LI, datos, esquinas))):
            if d is None:
                anota(f"tabla {estilo}", via, "sin esquinas", "")
                continue
            lec = LI.leer_tabla(d).lectura
            t = lec.tabla
            bien = t is not None and tuple(t.variables) == tuple(ent) and \
                tuple(t.outputs) == tuple(sal) and all(
                    (i in t.dont_cares(o)) if v == "X" else
                    (i not in t.dont_cares(o) and t.value(i, o) == int(v))
                    for bits, vs in filas for o, v in zip(sal, vs) for i in [int(bits, 2)])
            clase = ("exacta" if bien and not lec.revisar
                     else "marcada" if lec.revisar or t is None else "SILENCIOSA")
            anota(f"tabla {estilo}", via, clase, filas)
    print("\nDL-11 «fotos» sintéticas (giro ±8°, perspectiva ±8 %, luz, desenfoque, ruido, JPEG):")
    for (tipo, via), d in sorted(cuenta.items()):
        print(f"  {tipo:14} {via:20} " + ", ".join(f"{k}: {v}" for k, v in sorted(d.items())))
    assert not silenciosas, silenciosas
