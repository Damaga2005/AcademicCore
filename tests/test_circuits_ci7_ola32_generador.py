# SPDX-License-Identifier: MIT
"""CI-7 ola 32 (§8.10, generador de funciones): triangular, diente de sierra,
ruido, AM, FM, arbitraria (CSV) y chirp, con offset y convención de amplitud.

Oráculos (no son el código probado):

* Cada onda la **evalúa el motor** (``mna.transient._wave_value``) y se compara
  con su **forma cerrada** escrita aquí (triangular y diente de sierra a trozos,
  AM y FM con ``mpmath``, chirp con la fase cuadrática en ``mpmath``).
* La convención ``rms`` se contrasta con el **eficaz numérico** de la onda del
  motor en un periodo (trapecio con 20 000 pasos), no con el factor √2/√3.
* El ruido: media y σ muestrales de la onda del motor contra offset y σ.
* La serialización: ida y vuelta exacta de los tipos nuevos, y los cuatro tipos
  de antes dan **el mismo documento** que el literal escrito aquí.
* Extremo a extremo: la página simula la triangular y el canal ``vin`` del
  osciloscopio (la fuente) vale la forma cerrada en cada muestra.
"""

from __future__ import annotations

import os
import random
from decimal import Decimal, localcontext

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mpmath
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.lab.generador_ondas import (
    MAX_PUNTOS_CHIRP, amplitud_pico, con_onda, onda_generador,
)
from academic_core.domain.circuits.units import parse_quantity as q

D = Decimal


def _fuente(onda, ref="V1"):
    c = Circuit("g")
    c.add(Component(ref, "V", q("0 V"), {"+": "a", "-": "0"}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}, {}))
    return con_onda(c, ref, onda)


def _evaluador(onda):
    from decimal import Context
    from academic_core.domain.circuits.mna.transient import _validate_wave, _wave_value
    comp = _fuente(onda).components[0]
    spec = _validate_wave(comp)
    ctx = Context(prec=50)
    return lambda t: _wave_value(spec, comp.value.to_base(), D(str(t)), ctx)


def _triangular(t, f, a, off):
    u = (t * f) % 1
    if u < 0.25:
        return off + a * 4 * u
    if u < 0.75:
        return off + a * (2 - 4 * u)
    return off + a * (4 * u - 4)


@pytest.mark.parametrize("off", [0, "-0.5", "2"])
def test_triangular_contra_forma_cerrada(off):
    f, a = D(1000), D("1.5")
    v = _evaluador(onda_generador("triangular", amplitud=a, offset=off, frecuencia=f))
    for k in range(0, 3001, 7):                         # tres periodos
        t = D(k) / D(10**6)
        assert abs(v(t) - _triangular(t, f, a, D(off))) < D("1e-40")


def test_diente_de_sierra_contra_forma_cerrada():
    f, a, off = D(500), D(2), D("0.25")
    v = _evaluador(onda_generador("diente_sierra", amplitud=a, offset=off, frecuencia=f))
    with localcontext() as ctx:
        ctx.prec = 50                                   # el oráculo, a 50 cifras
        periodo, subida = 1 / f, (1 - D("0.001")) / f
        for k in range(0, 6000, 13):
            t = D(k) / D(10**6)
            u = t % periodo
            if u <= subida:
                esperado = off - a + 2 * a * u / subida
            else:
                esperado = off + a - 2 * a * (u - subida) / (periodo - subida)
            assert abs(v(t) - esperado) < D("1e-40")


def _rms(v, periodo, n=20000):
    with localcontext() as ctx:
        ctx.prec = 50
        h = periodo / n
        s = sum((v(h * k) ** 2 + v(h * (k + 1)) ** 2) / 2 for k in range(n)) * h
        return (s / periodo).sqrt()


@pytest.mark.parametrize("forma,tol", [("triangular", D("1e-8")), ("diente_sierra", D("1e-3"))])
def test_convencion_rms_contra_eficaz_numerico(forma, tol):
    f = D(1000)
    v = _evaluador(onda_generador(forma, amplitud="3", convencion="rms", frecuencia=f))
    assert abs(_rms(v, 1 / f) / 3 - 1) < tol
    vpp = _evaluador(onda_generador(forma, amplitud="4", convencion="pp", frecuencia=f))
    muestras = [vpp(D(k) / D(10**7)) for k in range(10001)]
    assert abs(max(muestras) - min(muestras) - 4) < D("1e-6")


def test_amplitud_pico_y_rechazos():
    with localcontext() as ctx:
        ctx.prec = 50
        raiz_2 = D(2).sqrt()
    assert amplitud_pico("sine", "1", "rms") == raiz_2
    assert amplitud_pico("fm", "6", "pp") == 3
    assert amplitud_pico("ruido", "0.2", "rms") == D("0.2")
    with pytest.raises(EntradaInvalida, match="eficaz"):
        amplitud_pico("ruido", "1", "pico")
    with pytest.raises(EntradaInvalida, match="portadora"):
        amplitud_pico("am", "1", "rms")
    with pytest.raises(EntradaInvalida):
        amplitud_pico("sine", "1", "dBm")
    with pytest.raises(EntradaInvalida):
        amplitud_pico("sine", "-1", "pico")
    with pytest.raises(EntradaInvalida):
        amplitud_pico("sine", 1.0, "pico")


def test_ruido_media_y_sigma():
    sigma, off, b = D("0.3"), D("1"), D(10000)
    v = _evaluador(onda_generador("ruido", amplitud=sigma, convencion="rms", offset=off,
                                  frecuencia=b, semilla=7))
    nt = 1 / (2 * b)
    muestras = [v(nt * k) for k in range(4000)]          # en los nodos: N(off, σ²)
    media = sum(muestras) / len(muestras)
    var = sum((x - media) ** 2 for x in muestras) / (len(muestras) - 1)
    assert abs(media - off) < 5 * sigma / D(4000).sqrt()
    assert abs(var.sqrt() / sigma - 1) < D("0.06")
    # reproducible con la semilla y distinto con otra
    otra = _evaluador(onda_generador("ruido", amplitud=sigma, convencion="rms", offset=off,
                                     frecuencia=b, semilla=8))
    assert [v(nt * k) for k in range(5)] == muestras[:5]
    assert [otra(nt * k) for k in range(5)] != muestras[:5]


def test_am_y_fm_contra_forma_cerrada():
    a, fc, fm = D(2), D(10000), D(500)
    v = _evaluador(onda_generador("am", amplitud=a, frecuencia=fc, moduladora=fm, indice="0.4"))
    w = _evaluador(onda_generador("fm", amplitud=a, offset="0.5", frecuencia=fc,
                                  moduladora=fm, indice="3"))
    with mpmath.workdps(50):
        for k in range(0, 4000, 37):
            t = mpmath.mpf(k) / 10**7
            am = 2 * (1 + mpmath.mpf("0.4") * mpmath.sin(2 * mpmath.pi * 500 * t)) \
                * mpmath.sin(2 * mpmath.pi * 10000 * t)
            fmv = mpmath.mpf("0.5") + 2 * mpmath.sin(2 * mpmath.pi * 10000 * t
                                                     + 3 * mpmath.sin(2 * mpmath.pi * 500 * t))
            tt = D(k) / D(10**7)
            assert abs(mpmath.mpf(str(v(tt))) - am) < mpmath.mpf("1e-30")
            assert abs(mpmath.mpf(str(w(tt))) - fmv) < mpmath.mpf("1e-30")
    with pytest.raises(EntradaInvalida, match="offset"):
        onda_generador("am", amplitud=1, offset=1, moduladora=1, indice=1)
    with pytest.raises(EntradaInvalida):
        onda_generador("fm", amplitud=1, moduladora=None, indice=1)


@pytest.mark.parametrize("f0,f1", [(1000, 5000), (4000, 500), (2000, 2000)])
def test_chirp_dentro_de_la_cota(f0, f1):
    a, tc = D("1.5"), D("0.004")
    v = _evaluador(onda_generador("chirp", amplitud=a, frecuencia=f0, f_final=f1, duracion=tc))
    cota = mpmath.mpf("1.5") * (2 * mpmath.pi / 64) ** 2 / 8 * mpmath.mpf("1.05")
    with mpmath.workdps(40):
        peor = mpmath.mpf(0)
        for k in range(0, 4001, 3):
            t = mpmath.mpf(k) / 10**6
            fase = f0 * t + (f1 - f0) * t ** 2 / (2 * mpmath.mpf("0.004"))
            exacto = mpmath.mpf("1.5") * mpmath.sin(2 * mpmath.pi * fase)
            peor = max(peor, abs(mpmath.mpf(str(v(D(k) / D(10**6)))) - exacto))
    assert peor <= cota
    assert peor > cota / 1000                            # es una aproximación de verdad


def test_chirp_demasiado_largo_se_rehusa():
    with pytest.raises(EntradaInvalida, match=str(MAX_PUNTOS_CHIRP)):
        onda_generador("chirp", frecuencia=10**6, f_final=10**6, duracion=1)


def test_arbitraria_y_errores():
    onda = onda_generador("arbitraria", csv="t, v\n0, 0\n0.001, 2\n0.002, -1")
    v = _evaluador(onda)
    assert v(D("0.0005")) == 1 and v(D("0.0015")) == D("0.5")
    with pytest.raises(EntradaInvalida, match="CSV"):
        onda_generador("arbitraria", csv="  ")
    with pytest.raises(EntradaInvalida):
        onda_generador("cuadrada_rara")
    with pytest.raises(EntradaInvalida, match="semilla"):
        onda_generador("ruido", convencion="rms", semilla="1.5")


def test_con_onda_copia_y_rechazos():
    c = Circuit("g")
    c.add(Component("V1", "V", q("0 V"), {"+": "a", "-": "0"}, {}))
    c.add(Component("I1", "I", q("0 A"), {"+": "a", "-": "0"}, {}))
    onda = onda_generador("triangular")
    nuevo = con_onda(c, "V1", onda)
    assert "wave" not in (c.components[0].parameters or {})
    assert nuevo.components[0].parameters["wave"]["type"] == "pwl"
    with pytest.raises(EntradaInvalida, match="tensión"):
        con_onda(c, "I1", onda)
    with pytest.raises(EntradaInvalida, match="no hay fuente"):
        con_onda(c, "V9", onda)
    with pytest.raises(EntradaInvalida, match="motor"):
        con_onda(c, "V1", {"type": "pwl", "points": ()})


# -- serialización (f8n-lab/1, ampliación aditiva) ------------------------------

@pytest.mark.parametrize("forma,kw", [
    ("triangular", {}), ("diente_sierra", {}), ("ruido", {"convencion": "rms"}),
    ("am", {"moduladora": 100, "indice": "0.5"}), ("fm", {"moduladora": 100, "indice": 2}),
    ("chirp", {"f_final": 3000, "duracion": "0.001"}),
    ("arbitraria", {"csv": "0,0\n1,1"}),
])
def test_ida_y_vuelta_de_las_ondas_nuevas(forma, kw):
    from academic_core.domain.circuits.lab.serialize import (
        _wave_from_doc, canonical_parameters,
    )
    comp = _fuente(onda_generador(forma, **kw)).components[0]
    doc = canonical_parameters(comp)
    vuelta = _wave_from_doc("V1", doc["wave"])
    original = comp.parameters["wave"]
    assert set(vuelta) == {k for k, v in original.items() if v is not None}
    for clave, valor in vuelta.items():
        if clave == "points":
            assert [(t, x.to_base()) for t, x in valor] == \
                [(t, x.to_base()) for t, x in original["points"]]
        elif hasattr(valor, "to_base"):
            assert valor.to_base() == original[clave].to_base()
        else:
            assert valor == original[clave]
    # y una segunda canonización da el mismo documento (estable)
    otra = Component("V1", "V", q("0 V"), {"+": "a", "-": "0"}, {"wave": vuelta})
    assert canonical_parameters(otra) == doc


def test_los_tipos_de_antes_dan_el_mismo_documento():
    """Los literales se sacaron con el código de ``main`` (antes de esta ola):
    la ampliación no cambia el documento (ni el digest) de los tipos de antes."""
    from academic_core.domain.circuits.lab.serialize import canonical_parameters
    voltio = [1, 2, -3, -1, 0, 0, 0]
    seno = {"type": "sine", "vo": q("0 V"), "va": q("2 V"), "freq": D(1000), "td": D(0)}
    pulso = {"type": "pulse", "v1": q("0 V"), "v2": q("5 V"), "td": D(0), "tr": D("1e-6"),
             "tf": D("1e-6"), "width": D("0.0005"), "period": D("0.001")}
    def doc(w):
        return canonical_parameters(Component("V1", "V", q("0 V"), {"+": "a", "-": "0"},
                                              {"wave": w}))
    assert doc(seno) == {"wave": {"type": "sine", "vo": {"d": voltio, "v": "0"},
                                  "va": {"d": voltio, "v": "2"}, "freq": "1000", "td": "0"}}
    assert doc(pulso) == {"wave": {"type": "pulse", "v1": {"d": voltio, "v": "0"},
                                   "v2": {"d": voltio, "v": "5"}, "td": "0",
                                   "tr": "0.000001", "tf": "0.000001", "width": "0.0005",
                                   "period": "0.001"}}


def test_documento_malformado_falla():
    from academic_core.domain.circuits.lab.model import LabConfigError
    from academic_core.domain.circuits.lab.serialize import _wave_from_doc
    with pytest.raises(LabConfigError):
        _wave_from_doc("V1", {"type": "noise", "vo": {"d": [0] * 7, "v": "0"}})
    with pytest.raises(LabConfigError):
        _wave_from_doc("V1", {"type": "pwl", "points": []})


# -- la vista y la página ----------------------------------------------------------

@pytest.fixture
def gen(qtbot):
    from academic_core.ui.generador import GeneradorPanel
    g = GeneradorPanel()
    qtbot.addWidget(g)
    return g


def _elige(combo, clave):
    combo.setCurrentIndex([combo.itemData(i) for i in range(combo.count())].index(clave))


def test_vista_campos_por_forma(gen):
    _elige(gen.forma, "am")
    assert gen.moduladora.isEnabled() and gen.indice.isEnabled()
    assert not gen.offset.isEnabled() and not gen.csv.isEnabled()
    _elige(gen.forma, "chirp")
    assert gen.f_final.isEnabled() and gen.duracion.isEnabled() and not gen.semilla.isEnabled()
    _elige(gen.forma, "square")
    assert not gen.ciclo.isEnabled() and not gen.convencion.isEnabled()
    _elige(gen.forma, "sine")
    assert gen.convencion.isEnabled() and gen.offset.isEnabled()


def test_vista_onda_y_estimulo(gen):
    _elige(gen.forma, "triangular")
    assert gen.es_onda_del_motor() and gen.estimulo("V1") is None
    assert gen.onda()["type"] == "pwl"
    _elige(gen.forma, "ruido")                          # pico: rehusado con motivo
    assert gen.onda() is None and "eficaz" in gen.etiqueta.text()
    _elige(gen.convencion, "rms")
    assert gen.onda()["type"] == "noise"
    _elige(gen.forma, "sine")
    gen.amplitud.setValue(1.0)
    assert not gen.es_onda_del_motor() and gen.onda() is None
    est = gen.estimulo("V1")
    with localcontext() as ctx:
        ctx.prec = 50
        assert est.va.to_base() == D(2).sqrt()           # 1 Vrms → √2 de pico
    gen.offset.setValue(0.5)
    assert gen.estimulo("V1").vo.to_base() == D("0.5")


def test_cuadrada_con_ciclo_cambiado_ya_no_falla(gen):
    """Regresión: la cuadrada pasaba el ciclo del campo y ``function_generator``
    la rehusaba si no era 0,5; ahora la cuadrada no lo lee (lo fija a 0,5)."""
    _elige(gen.forma, "pulse")
    gen.ciclo.setValue(0.3)
    _elige(gen.forma, "square")
    est = gen.estimulo("V1")
    assert est is not None and est.width == est.period / 2


def test_la_pagina_simula_la_triangular(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path)
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    _elige(panel.generador.forma, "triangular")
    panel.generador.amplitud.setValue(1.0)
    panel.generador.frecuencia.setValue(1000.0)
    resultado = panel._execute("TRANSIENT", "", None, (None, False, None, None))
    resultado = resultado[0] if isinstance(resultado, tuple) else resultado
    scope = [r for r in resultado.run.readings if r.key == "scope"][0].data
    vin = [c for c in scope.channels if c.probe_key == "vin"][0]
    assert len(vin.times) > 50
    # Límite declarado: el transitorio del laboratorio no fuerza un paso en los
    # quiebros de la PWL y el osciloscopio interpola entre pasos; en los
    # vértices (T/4, 3T/4) el error depende de dónde cae el paso y queda
    # acotado por pendiente × separación de muestras (4000 V/s × 5 µs = 0,02 V);
    # fuera de ellos es exacto.
    paso = vin.times[1] - vin.times[0]
    for t, x in zip(vin.times, vin.raw):
        error = abs(x - _triangular(t, D(1000), D(1), D(0)))
        vertice = (t * 4000) % 2 == 1
        assert error < (4000 * paso if vertice else D("1e-9"))


def test_pwl_sin_repeticion_explicita_y_ruido_en_milivoltios():
    from academic_core.domain.circuits.lab.serialize import (
        canonical_parameters, normalize_circuit,
    )
    pwl = {"type": "pwl", "points": ((D(0), q("0 V")), (D(1), q("1 V"))), "r": None}
    comp = Component("V1", "V", q("0 V"), {"+": "a", "-": "0"}, {"wave": pwl})
    assert "r" not in canonical_parameters(comp)["wave"]          # r=None no se escribe
    ruido = {"type": "noise", "vo": q("0 V"), "na": q("300 mV"), "nt": D("1e-5"),
             "seed": D(1)}
    c = Circuit("n")
    c.add(Component("V1", "V", q("0 V"), {"+": "a", "-": "0"}, {"wave": ruido}))
    na = normalize_circuit(c).components[0].parameters["wave"]["na"]
    assert na.unit.prefix == "" and na.to_base() == D("0.3")
