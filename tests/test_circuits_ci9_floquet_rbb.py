# SPDX-License-Identifier: MIT
"""Resistencia de base y Cπ, Cμ en el balance y en Floquet (gate CI9-52).

`r_bb` pone la base que ve el transistor (la de la exponencial, la inyección
de base, Cπ y Cμ) detrás de una resistencia: `bi`. Solo con
`modelo="floquet"` y en `amplitud_balance_armonico`; el promediado (que da
las semillas) no la tiene, y con «descriptiva» o «balance» falla cerrado.

Oráculos de esta prueba (sin ngspice):
* la `H` de la red con rbb, Cπ y Cμ frente a un nodal escrito a mano en
  numpy (ni `MnaS` ni `_circuito_hb`);
* continuidad: rbb → 0 da lo mismo que sin rbb (cambia la topología: un nudo
  más);
* el espectro del dominio frente al QZ de scipy con rbb, Cπ y Cμ.
El contraste con ngspice (mismos parásitos, resistencia y condensadores
explícitos) está en `test_circuits_ci9_floquet_rbb_ngspice.py`.
"""

from __future__ import annotations

import importlib.util
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.circuits.osciladores import disena_colpitts, disena_cristal

sys.path.insert(0, str(Path(__file__).parent))

_PIERCE = ("100e-12", "100e-12", "160")
_PP = dict(r_bb="200", cpi="10e-12", cmu="1e-12")       # Pierce
_PC = dict(r_bb="100", cpi="20e-12", cmu="2e-12")       # Colpitts


def _colpitts():
    with con_precision():
        return disena_colpitts("10e-6", "1e-9", "4e-9")


def _cristal():
    with con_precision():
        return disena_cristal("25e-3", "1e-12", "5e-12", "160")


def _nucleo(mod, osc, r, i, ce, *, cb=None, r_base=None, cristal=None, rbb=None, cpi=None,
            cmu=None, n=6, m=128):
    with con_precision():
        tr = mod.Transistor(cpi=None if cpi is None else Decimal(cpi),
                            cmu=None if cmu is None else Decimal(cmu))
        return mod._NucleoBalance(
            osc, Decimal(r), Decimal(i), mod.tension_termica("300.15"), Decimal("1e5"),
            None if r_base is None else Decimal(r_base), tr,
            None if cb is None else Decimal(cb), Decimal(ce), None, n, m,
            cristal=mod._cristal_dominio(cristal), rbb=None if rbb is None else Decimal(rbb))


def _h_nodal_colpitts(s: complex, ce: float, rbb: float, cpi: float, cmu: float) -> complex:
    """vbe/ic del Colpitts con CB y CE, escrito a mano (nudos b, bi, c, m, e)."""
    np = pytest.importorskip("numpy")
    nudos = {"b": 0, "bi": 1, "c": 2, "m": 3, "e": 4}
    y = np.zeros((5, 5), dtype=complex)

    def adm(a, b, val):
        for p, q, sg in ((a, a, 1), (b, b, 1), (a, b, -1), (b, a, -1)):
            if p is not None and q is not None:
                y[nudos[p], nudos[q]] += sg * val
    adm("m", "c", 1 / (s * 10e-6))        # L
    adm("m", "b", s * 100e-9)             # CB
    adm("b", None, s * 4e-9)              # C2
    adm("c", None, s * 1e-9)              # C1
    adm("c", None, 1 / 1000)              # R
    adm("b", None, 1 / 1000)              # RB
    adm("e", None, s * ce)                # CE
    adm("b", "bi", 1 / rbb)               # rbb
    adm("bi", "e", s * cpi)               # Cπ
    adm("bi", "c", s * cmu)               # Cμ
    total = 0j
    for nudo, peso in (("c", 1.0), ("bi", 1e-5)):     # colector y base (1/β)
        b = np.zeros(5, dtype=complex)
        b[nudos[nudo]] -= peso
        b[nudos["e"]] += peso
        v = np.linalg.solve(y, b)
        total += v[nudos["bi"]] - v[nudos["e"]]
    return complex(total)


def test_h_con_rbb_cpi_cmu_es_la_del_nodal_a_mano():
    nb = _nucleo(R, _colpitts(), "1000", "1e-3", "4.7e-7", cb="100e-9", r_base="1000",
                 rbb="100", cpi="20e-12", cmu="2e-12")
    from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC
    w = 2 * 3.141592653589793 * 1.78e6
    for s in (0.37j * w, 1j * w, 3j * w, 1234.5 + 0.02j * w):
        with con_precision():
            z = nb.h(DC(Decimal(repr(s.real)), Decimal(repr(s.imag))), None)
        dom = complex(float(z.re), float(z.im))
        ref = _h_nodal_colpitts(s, 4.7e-7, 100.0, 20e-12, 2e-12)
        assert abs(dom / ref - 1) < 1e-12, (s, dom, ref)


def test_rbb_pequena_es_lineal_y_continua():
    # rbb → 0: el desplazamiento de f es lineal en rbb (1 Ω da la décima parte
    # que 10 Ω), luego tiende a lo de sin rbb. En el CI9-52, con 0,1 Ω la
    # comprobación de polos de un armónico no convergía (polo en −1/(rbb·Cπ)) y
    # fallaba cerrado; desde el CI9-53 (Aberth desde el polígono de Newton)
    # converge y se comprueba (hasta 1e-12 Ω en test_circuits_ci9_53_rbb).
    osc = _colpitts()
    kw = dict(beta="1e5", r_base="1000", cb="100e-9", ce="4.7e-7", cpi="20e-12",
              cmu="2e-12", temperatura="300.15", armonicos=6, puntos=128,
              verifica_truncacion=False)
    sin = R.amplitud_balance_armonico(osc, "1000", "1e-3", **kw)
    d = {}
    for rb in ("1", "10", "100"):
        a = R.amplitud_balance_armonico(osc, "1000", "1e-3", r_bb=rb, **kw)
        assert all(ok for _t, ok, _d in a.verificacion), a.verificacion
        d[rb] = (float(a.x / sin.x - 1), float(a.f / sin.f - 1))
    assert abs(d["1"][1] / d["10"][1] - 0.1) < 1e-3
    assert abs(d["1"][0] / d["10"][0] - 0.1) < 1e-2
    assert abs(d["100"][1]) > 1e-3                       # rbb = 100 Ω sí se nota
    a = R.amplitud_balance_armonico(osc, "1000", "1e-3", r_bb="0.1", **kw)
    assert all(ok for _t, ok, _d in a.verificacion), a.verificacion


def test_pierce_floquet_con_rbb_se_comprueba():
    e = R.estabilidad_amplitud(_cristal(), "2000", "4e-5", "3.6e-8", beta="1e5",
                               r_base="1e6", temperatura="300.15", modelo="floquet",
                               cristal=_PIERCE, **_PP)
    malas = [t for t, ok, _d in e.verificacion if not ok]
    assert not malas, malas
    assert any("con rbb" in t for t, _ok, _d in e.verificacion)
    assert e.estable is True
    # Umbral con rbb 200 Ω, Cπ 10 pF y Cμ 1 pF: 41,23 nF (sin parásitos, 37,52 nF).
    assert abs(float(e.ce_critica) / 4.12334289533525e-8 - 1) < 1e-9
    assert any("rbb = 200" in s_ for s_ in e.supuestos)


def test_colpitts_con_rbb_pide_mas_armonicos():
    # Con 6 armónicos la truncación no basta (falla cerrado); con 12 se comprueba.
    kw = dict(cb="100e-9", r_base="1000", beta="1e5", temperatura="300.15",
              modelo="floquet", **_PC)
    seis = R.estabilidad_amplitud(_colpitts(), "1000", "1e-3", "4.7e-7", **kw)
    assert seis.estable is None
    doce = R.estabilidad_amplitud(_colpitts(), "1000", "1e-3", "4.7e-7", armonicos=12,
                                  puntos=256, **kw)
    malas = [t for t, ok, _d in doce.verificacion if not ok]
    assert not malas, malas
    assert doce.estable is True
    assert abs(float(doce.ce_critica) / 4.77632135190028e-7 - 1) < 1e-9


@pytest.mark.parametrize("ce, inestables", [("4.0e-8", 0), ("4.3e-8", 2)])
def test_espectro_con_rbb_es_el_de_hill(ce, inestables):
    pytest.importorskip("scipy")
    import circuits_floquet_hill as HL
    nb = _nucleo(R, _cristal(), "2000", "4e-5", ce, r_base="1e6", cristal=_PIERCE,
                 rbb="200", cpi="10e-12", cmu="1e-12")
    with con_precision():
        x, f = R._descriptiva_cristal(_cristal(), Decimal(2000), R.Transistor(), Decimal("1e6"),
                                      Decimal("1e5"), Decimal("4e-5"), R._cristal_dominio(_PIERCE))
        u = nb.resuelve(x, nb.pi2 * f, Decimal("4e-5"))
        fl = R._Floquet(nb, u[0], u[1], u[2:], Decimal("4e-5"), 6)
    w = float(fl.w)
    s = 0.013 * w + 0.71j * w
    assert abs(HL.h_hill(fl, s) / HL.h_dominio(fl, s) - 1) < 1e-12
    esp = fl.espectro()
    assert esp.convergio and esp.cociente < 1e-6
    dom = esp.central()
    hill = HL.exponentes(fl)
    assert len(dom) == len(hill)
    for z in hill:
        assert min(abs(v - z) for v in dom) <= 1e-5 * abs(z) + 1e-9 * w
    assert sum(1 for z in dom if z.real > 1e-9 * w) == inestables


def test_rbb_invalida_falla_cerrado():
    # CI9-52: con «descriptiva» o «balance» y rbb, EntradaInvalida. Desde el
    # CI9-53 el promediado tiene rbb (test_circuits_ci9_53_rbb); queda la entrada
    # inválida.
    with pytest.raises(EntradaInvalida):
        R.amplitud_balance_armonico(_colpitts(), "1000", "1e-3", beta="1e5", r_bb="-5")


# -- Mutaciones ---------------------------------------------------------------------

_FUENTE = Path(R.__file__)
_N = 0


def _mutante(viejo, nuevo):
    global _N
    texto = _FUENTE.read_text(encoding="utf-8")
    assert texto.count(viejo) == 1, (texto.count(viejo), viejo)
    _N += 1
    nombre = f"academic_core.domain.engineering.circuits._mutante_ci9_52_{_N}"
    spec = importlib.util.spec_from_loader(nombre, loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "academic_core.domain.engineering.circuits"
    sys.modules[nombre] = mod
    try:
        exec(compile(texto.replace(viejo, nuevo), str(_FUENTE), "exec"), mod.__dict__)
    finally:
        sys.modules.pop(nombre, None)
    return mod


_MUTACIONES = {
    "Cπ en la base exterior": (
        '        _comp(c, "C7", "C", tr.cpi, "F", {"1": bi, "2": e})',
        '        _comp(c, "C7", "C", tr.cpi, "F", {"1": "b", "2": e})'),
    "Cμ en la base exterior": (
        '        _comp(c, "C8", "C", tr.cmu, "F", {"1": bi, "2": "c"})',
        '        _comp(c, "C8", "C", tr.cmu, "F", {"1": "b", "2": "c"})'),
    "la inyección de base en la base exterior": (
        "            rb = self.red.resuelve(s_, corrientes=((b_, self.emisor, _UNO),))",
        '            rb = self.red.resuelve(s_, corrientes=(("b", self.emisor, _UNO),))'),
    "vbe leído en la base exterior": (
        "            hc, hb = rc[b_] - rc[self.emisor], rb[b_] - rb[self.emisor]",
        '            hc, hb = rc["b"] - rc[self.emisor], rb["b"] - rb[self.emisor]'),
}


@pytest.mark.parametrize("nombre", list(_MUTACIONES))
def test_mutaciones_de_rbb_las_ve_el_nodal(nombre):
    mod = _mutante(*_MUTACIONES[nombre])
    nb = _nucleo(mod, _colpitts(), "1000", "1e-3", "4.7e-7", cb="100e-9", r_base="1000",
                 rbb="100", cpi="20e-12", cmu="2e-12")
    from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC
    w = 2 * 3.141592653589793 * 1.78e6
    peor = 0.0
    for s in (0.37j * w, 1j * w, 3j * w, 1234.5 + 0.02j * w):
        with con_precision():
            z = nb.h(DC(Decimal(repr(s.real)), Decimal(repr(s.imag))), None)
        ref = _h_nodal_colpitts(s, 4.7e-7, 100.0, 20e-12, 2e-12)
        peor = max(peor, abs(complex(float(z.re), float(z.im)) / ref - 1))
    assert peor > 1e-9, (nombre, peor)
