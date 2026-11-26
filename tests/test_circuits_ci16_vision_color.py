# SPDX-License-Identifier: MIT
"""CI-16 A10 (§17.7): modo de alto contraste y colores de series aptos para daltonismo.

Qué comprueba:
- **el simulador** (`ui/vision_color.py`): las matrices de Machado (2009) conservan los grises
  (filas que suman 1); CIELAB del blanco y del rojo sRGB contra valores publicados; con
  protanopía y deuteranopía el rojo y el verde puros se acercan (prueba metamórfica); y, si está
  `colorspacious` (oráculo independiente, en `requirements-test-oracles.txt`), la simulación y
  CIELAB coinciden con la suya en 500 colores al azar;
- **las paletas**: en claro y oscuro, con contraste normal y alto, `SERIES_DALTONISMO` cumple el
  criterio de `valida_paleta` (ΔE76 ≥ 15 entre series en las cuatro visiones, ≥ 20 frente al
  texto, contraste ≥ 4,5:1); la paleta **estándar no lo cumple** (es el contraejemplo: el
  validador no es ciego y por eso hace falta el modo); con `colorspacious`, la distancia mínima
  en CAM02-UCS de la paleta nueva es ≥ 10 en cada visión y mayor que la estándar;
- **alto contraste**: los 40 pares del anexo A por modo, con el texto a ≥ 7:1 (WCAG AAA) en vez
  de 4,5:1, el resto a ≥ 3:1, y los separadores (`hairline`) visibles a ≥ 3:1;
- **los ajustes**: por defecto no cambia nada (`current_tokens()` es `LIGHT` o `DARK`); se guardan y
  se aplican, rechazan valores desconocidos, y en «Apariencia» hay una casilla y un desplegable con
  nombre accesible que cambian lo que leen los pintores (`theme.live`).

Qué **no** demuestra:
- que toda persona con daltonismo distinga las series: la simulación es la dicromacia completa
  (severidad 1) en una pantalla sRGB ideal; las tricromacias anómalas intermedias no se prueban;
- que el modo de alto contraste se vea bien en cada página: se comprueban los tokens, no capturas;
- el modo de alto contraste de Windows (colores del sistema): es un modo propio de la aplicación.
"""

from __future__ import annotations

import os
import random

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from test_theme_contrast import PAIRS, ratio

from academic_core.ui import theme as T
from academic_core.ui import vision_color as V


# ------------------------------------------------------------------------- simulador
def test_las_matrices_conservan_los_grises():
    for nombre, m in V.MACHADO.items():
        for fila in m:
            assert abs(sum(fila) - 1) < 1e-5, nombre
        for g in (0.0, 0.18, 0.5, 1.0):
            assert all(abs(c - g) < 1e-5 for c in V.simula((g, g, g), nombre)), (nombre, g)


def test_cielab_contra_valores_publicados():
    l, a, b = V.lab(V.lineal("#FFFFFF"))
    assert abs(l - 100) < 1e-3 and abs(a) < 1e-3 and abs(b) < 1e-3
    l, a, b = V.lab(V.lineal("#FF0000"))                 # sRGB rojo: L 53,24, a 80,09, b 67,20
    assert (round(l, 1), round(a, 1), round(b, 1)) == (53.2, 80.1, 67.2)


def test_rojo_y_verde_se_acercan_sin_conos_l_o_m():
    normal = V.distancia("#FF0000", "#00FF00")
    for v in ("protanopia", "deuteranopia"):
        assert V.distancia("#FF0000", "#00FF00", v) < normal / 2, v
    # la tritanopía no confunde rojo y verde, sino azul y verde
    assert V.distancia("#FF0000", "#00FF00", "tritanopia") > normal / 2


def _oraculo():
    pytest.importorskip("numpy")
    return pytest.importorskip("colorspacious")


_TIPO_CS = {"protanopia": "protanomaly", "deuteranopia": "deuteranomaly",
            "tritanopia": "tritanomaly"}


def test_la_simulacion_coincide_con_colorspacious():
    cs = _oraculo()
    import numpy as np
    rng = random.Random(0)
    peor, comparados = 0.0, 0
    for _ in range(500):
        h = "#" + "".join(f"{rng.randrange(256):02X}" for _ in range(3))
        rgb = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
        for v, t in _TIPO_CS.items():
            suyo = cs.cspace_convert(cs.cspace_convert(
                rgb, {"name": "sRGB1+CVD", "cvd_type": t, "severity": 100}, "sRGB1"),
                "sRGB1", "sRGB1-linear")
            if np.all((suyo >= 0) & (suyo <= 1)):        # fuera de gama, el nuestro recorta
                peor = max(peor, float(np.max(np.abs(np.array(V.simula(V.lineal(h), v)) - suyo))))
                comparados += 1
        lab = cs.cspace_convert(rgb, "sRGB1", "CIELab")
        assert np.max(np.abs(np.array(V.lab(V.lineal(h))) - lab)) < 0.05, h
    assert comparados > 500 and peor < 1e-9


# --------------------------------------------------------------------------- paletas
@pytest.mark.parametrize("t", T.VARIANTES, ids=lambda t: f"{t.mode}-{t.contrast}-{t.vision}")
def test_la_paleta_de_cada_variante(t):
    fallos = V.valida_paleta(t.series, t.ink, (t.card, t.ground))
    if t.vision == "daltonismo":
        assert fallos == []
    else:                                   # la estándar no sirve con daltonismo: contraejemplo
        assert any(f.startswith("deuteranopia") for f in fallos)
        assert not any(f.startswith("normal") for f in fallos)  # con visión normal, sí


def test_el_validador_falla_cerrado():
    assert V.valida_paleta(("#000000",), "#FFFFFF", ("#FFFFFF",))
    assert V.valida_paleta(("#3F72A7", "#3F72A8"), "#111111", ("#FFFFFF",))   # casi iguales
    assert any("sobre" in f for f in V.valida_paleta(("#FFFF00", "#0000FF"), "#111111", ("#FFFFFF",)))
    with pytest.raises(ValueError):
        V.lineal("#12345")


@pytest.mark.parametrize("modo", ["light", "dark"])
def test_cam02_ucs_confirma_la_mejora(modo):
    cs = _oraculo()
    import itertools

    import numpy as np

    def minimo(pal, v):
        cols = [np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]) for h in pal]
        if v != "normal":
            cols = [np.clip(cs.cspace_convert(c, {"name": "sRGB1+CVD", "cvd_type": _TIPO_CS[v],
                                                  "severity": 100}, "sRGB1"), 0, 1) for c in cols]
        return min(cs.deltaE(a, b, input_space="sRGB1") for a, b in itertools.combinations(cols, 2))
    for v in V.VISIONES:
        nueva = minimo(T.SERIES_DALTONISMO[modo], v)
        assert nueva >= 10, (modo, v, nueva)
        if v != "normal":
            assert nueva > minimo(T.tokens_de(modo).series, v), (modo, v)


# ---------------------------------------------------------------------- alto contraste
_HC = [(t, fg, bg, 7.0 if umbral == 4.5 else 3.0) for t in (T.HC_LIGHT, T.HC_DARK)
       for fg, bg, umbral in PAIRS]
_HC += [(t, "hairline", bg, 3.0) for t in (T.HC_LIGHT, T.HC_DARK) for bg in ("card", "ground")]


@pytest.mark.parametrize("t, fg, bg, umbral", _HC, ids=[f"{t.mode}-{f}-{b}" for t, f, b, _ in _HC])
def test_alto_contraste_cumple_aaa(t, fg, bg, umbral):
    r = ratio(getattr(t, fg), getattr(t, bg))
    assert r >= umbral, f"{t.mode} alto contraste: {fg} sobre {bg} = {r:.2f} < {umbral}"


def test_alto_contraste_supera_al_normal_en_el_texto():
    for hc, base in ((T.HC_LIGHT, T.LIGHT), (T.HC_DARK, T.DARK)):
        for fg in ("ink", "secondary", "accent_text"):
            assert ratio(getattr(hc, fg), hc.card) > ratio(getattr(base, fg), base.card), fg


# ---------------------------------------------------------------------------- ajustes
@pytest.fixture()
def ajustes(monkeypatch):
    """Ajustes aislados: un nombre de organización propio de la prueba, así nunca se tocan los
    ajustes reales ni los de otra prueba que corra a la vez (xdist, otros procesos)."""
    import uuid

    from PySide6.QtCore import QSettings
    monkeypatch.setattr(T, "ORG", f"AcademicCore-prueba-{uuid.uuid4().hex}")
    st = QSettings(T.ORG, T.APP)
    st.setValue(T.APPEARANCE_KEY, "light")
    yield st
    st.clear()
    st.sync()


def test_por_defecto_no_cambia_nada(ajustes):
    assert T.current_tokens() is T.LIGHT
    ajustes.setValue(T.APPEARANCE_KEY, "dark")
    assert T.current_tokens() is T.DARK
    ajustes.setValue(T.CONTRAST_KEY, "basura")            # un valor desconocido guardado
    assert T.current_tokens() is T.DARK


def test_la_prueba_no_toca_los_ajustes_reales(ajustes):
    from PySide6.QtCore import QSettings
    assert T.ORG.startswith("AcademicCore-prueba-")
    assert QSettings(T.ORG, T.APP).fileName() != QSettings("Academic Core", "Academic Core").fileName()


def test_guardar_y_aplicar(ajustes, qapp):
    T.save_contrast("high")
    assert T.current_tokens() is T.HC_LIGHT
    T.save_vision("daltonismo")
    t = T.current_tokens()
    assert t.contrast == "high" and t.series == T.SERIES_DALTONISMO["light"]
    assert T.live.series1 == T.SERIES_DALTONISMO["light"][1]
    aplicado = T.apply_theme(qapp, "light")
    assert aplicado == t and qapp.palette().color(qapp.palette().ColorRole.Text).name() == "#000000"
    with pytest.raises(ValueError):
        T.save_contrast("enorme")
    with pytest.raises(ValueError):
        T.save_vision("rojo")
    T.save_contrast("normal")
    T.save_vision("normal")
    assert T.apply_theme(qapp, "light") is T.LIGHT


def test_apariencia_tiene_los_controles(ajustes, qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    w = AcademicMainWindow(core)
    try:
        assert w.contrast_box.accessibleName() == "Alto contraste" and not w.contrast_box.isChecked()
        assert w.vision_box.accessibleName() == "Colores de las series"
        assert w.vision_box.currentData() == "normal"
        w.contrast_box.setChecked(True)
        assert T.current_tokens().contrast == "high"
        assert qapp.palette().color(qapp.palette().ColorRole.Window).name() == "#ffffff"
        w.vision_box.setCurrentIndex(1)
        assert T.live.series2 == T.SERIES_DALTONISMO["light"][2]
        w.contrast_box.setChecked(False)
        w.vision_box.setCurrentIndex(0)
        assert T.current_tokens() is T.LIGHT
    finally:
        w.close()
        T.apply_theme(qapp, "light", "normal", "normal")
