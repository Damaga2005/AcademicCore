# SPDX-License-Identifier: MIT
"""Balance y Floquet con el BJT de Gummel–Poon (gate CI9-53, `osciladores_rf_gp`).

Oráculos:
* **reducción**: con solo Cπ, Cμ y rbb constantes, el motor por puertas da la
  misma órbita que `amplitud_balance_armonico` (los parásitos dentro de la
  red: otra formulación) y los mismos exponentes de Floquet que `_Floquet`;
* **las piezas**: la carga de unión frente a la integral de su capacidad
  (`mpmath.quad`) y la continuidad en `FC·VJ`; `R(ib)` en sus límites y con
  las constantes redondeadas de ngspice;
* **ngspice 42** con el `.model` nativo (`RB`, `RBM`, `IRB`, `CJE`, `CJC`,
  `TF`): amplitud y frecuencia de `v(b) − v(e)` a 1600 puntos por ciclo
  (medidas en `test_circuits_ci9_53_ngspice.py`, aquí como valores fijos);
  el equivalente lineal del punto Q queda 50 veces más lejos;
* **mutaciones** (sin TF·ic, R(ic), el exponente de la unión, +VCB en la
  continua) frente a esos valores de ngspice; una no detectada (casi
  equivalente en este circuito), razonada junto a `_MUT`.
"""

from __future__ import annotations

import importlib.util
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits import osciladores_rf_gp as G
from academic_core.domain.circuits.circuits import osciladores_rf_real as R
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.circuits.circuits.osciladores import disena_colpitts, disena_cristal
from academic_core.domain.circuits.math.decimal_complex import DecimalComplex as DC

sys.path.insert(0, str(Path(__file__).parent))

_PIERCE = ("100e-12", "100e-12", "160")
_P = dict(is_="1e-15", tf="0.4e-9", cje="20e-12", cjc="8e-12", rb="100", rbm="10", irb="1e-4")
_VCB = "14.01"                    # 15 − 1 kΩ·1 mA + 1 kΩ·10 µA (β = 100)
# ngspice 42, 1600 puntos por ciclo, CE = 0,2 µF (test_circuits_ci9_53_ngspice).
_NG_V1, _NG_F = 0.4519596871620599, 1777806.1163253854


def _colpitts():
    with con_precision():
        return disena_colpitts("10e-6", "1e-9", "4e-9")


def _cristal():
    with con_precision():
        return disena_cristal("25e-3", "1e-12", "5e-12", "160")


# -- reducción a los parásitos constantes ------------------------------------------------

def test_reduccion_colpitts_a_constantes():
    kw = dict(beta="1e5", r_base="1000", cb="100e-9", ce="4.7e-7", temperatura="300.15",
              armonicos=6, puntos=128, verifica_truncacion=False)
    a = R.amplitud_balance_armonico(_colpitts(), "1000", "1e-3", r_bb="100", cpi="20e-12",
                                    cmu="2e-12", **kw)
    b = G.balance_gummel_poon(_colpitts(), "1000", "1e-3",
                              modelo=G.ModeloGP(rb="100", cpi="20e-12", cmu="2e-12"), **kw)
    assert abs(b.x / a.x - 1) < Decimal("1e-40") and abs(b.f / a.f - 1) < Decimal("1e-40")
    assert all(ok for _t, ok, _d in b.verificacion)


def test_reduccion_pierce_y_floquet_a_constantes():
    with con_precision():
        tr = R.Transistor(cpi=Decimal("10e-12"), cmu=Decimal("1e-12"))
        nb = R._NucleoBalance(_cristal(), Decimal(2000), Decimal("4e-5"),
                              R.tension_termica("300.15"), Decimal("1e5"), Decimal("1e6"), tr,
                              None, Decimal("4.3e-8"), None, 6, 128,
                              cristal=R._cristal_dominio(_PIERCE), rbb=Decimal(200))
        x, f = R._descriptiva_cristal(_cristal(), Decimal(2000), tr, Decimal("1e6"),
                                      Decimal("1e5"), Decimal("4e-5"),
                                      R._cristal_dominio(_PIERCE), rbb=Decimal(200))
        u = nb.resuelve(x, nb.pi2 * f, Decimal("4e-5"))
        fl = R._Floquet(nb, u[0], u[1], u[2:], Decimal("4e-5"), 6)
        ent = G._entradas(_cristal(), "2000", "4e-5",
                          G.ModeloGP(rb="200", cpi="10e-12", cmu="1e-12"), "1e5", "1e6", None,
                          None, "4.3e-8", None, "300.15", _PIERCE)
        ng = G._nucleo(_cristal(), ent, 6, 128)
        ug = ng.resuelve(G._semilla(_cristal(), ent, 6, 128, ng))
        fg = G._FloquetGP(ng, ug, 6)
    assert abs(ug[0] / u[0] - 1) < Decimal("1e-40") and abs(ug[1] / u[1] - 1) < Decimal("1e-40")
    for semilla in (DC(Decimal("544.15"), Decimal("18326.9")), DC(Decimal("-8833.18"), Decimal(0))):
        with con_precision():
            za, zb = fl.raiz(semilla), fg.raiz(semilla)
        assert za is not None and zb is not None
        assert (za - zb).modulus() < Decimal("1e-35") * za.modulus()
    e1 = fl.espectro()
    e2 = fg.espectro(G._polos_equivalente(_cristal(), ent, fg.w))
    assert e2.convergio and e2.cociente < 1e-10 and e2.grado == e1.grado
    w = float(fg.w)
    for z in e1.central():
        assert min(abs(z - v) for v in e2.central()) <= 1e-6 * abs(z) + 1e-9 * w


# -- piezas --------------------------------------------------------------------------------

@pytest.mark.parametrize("mj", ["0.33", "0.5"])
def test_carga_union_es_la_integral_de_su_capacidad(mj):
    mp = pytest.importorskip("mpmath")
    mp.mp.dps = 40
    cj, vj, fc = Decimal("20e-12"), Decimal("0.75"), Decimal("0.5")
    with con_precision():
        m = Decimal(mj)
        for v in (Decimal("-14"), Decimal("-1"), Decimal("0.2"), Decimal("0.37"), Decimal("0.6"),
                  Decimal("0.9")):
            q, c = G._carga_union(v, cj, vj, m, fc)
            h = Decimal("1e-12")
            dq = (G._carga_union(v + h, cj, vj, m, fc)[0] -
                  G._carga_union(v - h, cj, vj, m, fc)[0]) / (2 * h)
            assert abs(dq / c - 1) < Decimal("1e-15"), v

            def cap(x):
                return float(G._carga_union(Decimal(repr(float(x))), cj, vj, m, fc)[1])
            ref = mp.quad(cap, [0, min(float(v), 0.375), float(v)] if float(v) > 0.375 else [0, float(v)])
            assert abs(float(q) - float(ref)) <= 1e-12 * abs(float(ref)), v
        # Continuidad de q y de C en FC·VJ (la extensión lineal de SPICE).
        e = Decimal("1e-30")
        q1, c1 = G._carga_union(fc * vj - e, cj, vj, m, fc)
        q2, c2 = G._carga_union(fc * vj, cj, vj, m, fc)
        assert abs(q1 - q2) < Decimal("1e-38") and abs(c1 / c2 - 1) < Decimal("1e-25")


def test_resistencia_base_limites_y_ngspice():
    import math
    with con_precision():
        assert G.resistencia_base("1e-3", "100") == 100
        r0 = G.resistencia_base("1e-20", "100", "10", "1e-4")      # recorte de ngspice
        assert abs(r0 - 100) < Decimal("1e-6")
        rinf = G.resistencia_base("1e3", "100", "10", "1e-4")
        assert 10 < rinf < Decimal("10.5")
        r = [G.resistencia_base(ib, "100", "10", "1e-4") for ib in ("1e-7", "1e-6", "1e-5", "1e-4")]
        assert all(a > b for a, b in zip(r, r[1:]))
    # Constantes redondeadas de ngspice (bjtload.c: 14.59025 y 2.4317).
    for ib in (1e-7, 1e-5, 1e-3):
        a = ib / 1e-4
        z = (-1 + math.sqrt(1 + 14.59025 * a)) / 2.4317 / math.sqrt(a)
        t = math.tan(z)
        ng = 10 + 3 * 90 * (t - z) / z / t / t
        dom = float(G.resistencia_base(repr(ib), "100", "10", "1e-4"))
        # π exacto frente a las constantes redondeadas (tan z amplifica su error).
        assert abs(dom / ng - 1) < 1e-4


def test_entradas_invalidas():
    for mal in (dict(cje="1e-12"), dict(cjc="1e-12"), dict(rbm="10"), dict(rb="10", rbm="20"),
                dict(is_="1e-15", cje="1e-12", mje="1"), dict(fc="1")):
        with pytest.raises(EntradaInvalida):
            G.balance_gummel_poon(_colpitts(), "1000", "1e-3", modelo=G.ModeloGP(**mal),
                                  beta="100", armonicos=2, puntos=16)


# -- modelo completo frente a ngspice (valores medidos) -----------------------------------

def _balance(mod=G, **kw):
    return mod.balance_gummel_poon(
        _colpitts(), "1000", "1e-3", modelo=mod.ModeloGP(vcb=_VCB, **_P), beta="100",
        r_base="1000", cb="100e-9", ce="2e-7", armonicos=12, puntos=256, **kw)


def test_balance_gp_completo_y_ngspice():
    b = _balance()
    assert all(ok for _t, ok, _d in b.verificacion), b.verificacion
    v1, f = float(b.vbe_exterior[0].modulus()), float(b.f)
    assert abs(v1 / 0.4519612240461256 - 1) < 1e-9 and abs(f / 1777808.7725963176 - 1) < 1e-9
    assert abs(v1 / _NG_V1 - 1) < 1e-5 and abs(f / _NG_F - 1) < 1e-5
    # El equivalente lineal del punto Q (Cπ, Cμ, rbb constantes) da f a +8,5e-5.
    with con_precision():
        gp = G._valida(G.ModeloGP(vcb=_VCB, **_P))
        cpi, cmu, rbb = G._equivalentes(gp, Decimal("1e-3"), R.tension_termica("300.15"),
                                        Decimal(100))
    eq = R.amplitud_balance_armonico(_colpitts(), "1000", "1e-3", beta="100", r_base="1000",
                                     cb="100e-9", ce="2e-7", cpi=cpi, cmu=cmu, r_bb=rbb,
                                     armonicos=12, puntos=256, verifica_truncacion=False)
    assert abs(float(eq.f) / _NG_F - 1) > 5e-5


# Detectadas: frente a ngspice (> 1e-5) o porque la función falla cerrado.
# Medidas (|ΔV1|, |Δf|): sin TF·ic 8e-4, 1,3e-3; R(ic) 1,1e-3, 1,7e-3;
# exponente de la unión −4,7e-2, −2,8e-2; +VCB en la continua: jacobiano
# singular (EntradaInvalida).
# No detectada (casi equivalente aquí): la continua de vbc sin ⟨v_bb⟩. ⟨v_bb⟩ ≈
# 0,6 mV frente a VCB = 14 V mueve Cjc ~1e-5 relativo: 3,4e-6 y 1,5e-6, lo
# mismo que sin mutar. Otra mutación aparente, `-gp.vcb → gp.vcb` en
# `formas`, es código muerto con RB y CJC (la continua es incógnita).
_MUT = {
    "sin TF·ic en la carga": ("                    q += gp.tf * ic_t[k] * (_UNO + a1)\n",
                              "                    q += 0\n"),
    "R(ic) en vez de R(ib)": ("            r_t = [self.r(i_) for i_ in ib_t]\n",
                              "            r_t = [self.r(i_) for i_ in ic_t]\n"),
    "exponente de la unión con el signo cambiado": ("        sarg = (-mj * arg.ln()).exp()\n",
                                                    "        sarg = (mj * arg.ln()).exp()\n"),
    "continua de vbc con +VCB": (
        '            out.append((f["vbc_dc"] + self.gp.vcb + f["vbb"][0].re) / vt)\n',
        '            out.append((f["vbc_dc"] - self.gp.vcb + f["vbb"][0].re) / vt)\n'),
}


def _mutante(viejo, nuevo):
    fuente = Path(G.__file__)
    texto = fuente.read_text(encoding="utf-8")
    assert texto.count(viejo) == 1, viejo
    nombre = "academic_core.domain.circuits.circuits._mutante_ci9_53_gp"
    spec = importlib.util.spec_from_loader(nombre, loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "academic_core.domain.circuits.circuits"
    sys.modules[nombre] = mod
    try:
        exec(compile(texto.replace(viejo, nuevo), str(fuente), "exec"), mod.__dict__)
    except Exception:
        sys.modules.pop(nombre, None)
        raise
    return mod


# La mutacion de la continua de vbc tarda ~200 s (medido en serie); el resto, <40 s.
_MUT_LENTAS = {"continua de vbc con +VCB"}


@pytest.mark.parametrize("nombre", [
    pytest.param(n, marks=pytest.mark.slow) if n in _MUT_LENTAS else n for n in _MUT
])
def test_mutaciones_gp_las_ve_ngspice(nombre):
    mod = _mutante(*_MUT[nombre])
    try:
        b = _balance(mod, verifica_truncacion=False)
    except EntradaInvalida:
        return                                       # falla cerrado: detectada
    finally:
        sys.modules.pop(mod.__name__, None)
    v1, f = float(b.vbe_exterior[0].modulus()), float(b.f)
    assert max(abs(v1 / _NG_V1 - 1), abs(f / _NG_F - 1)) > 1e-5, (nombre, v1, f)


@pytest.mark.slow
def test_floquet_gp_colpitts_umbral():
    # ~17 min. ngspice (100 ppc, test_circuits_ci9_53_ngspice): 0,506401 µF; la
    # semilla (promediado del balance con Cπ, Cμ y rbb equivalentes del punto Q)
    # 0,512875 µF, +1,3 %.
    e = G.floquet_gummel_poon(_colpitts(), "1000", "1e-3", "4.7e-7",
                              modelo=G.ModeloGP(vcb=_VCB, **_P), beta="100", r_base="1000",
                              cb="100e-9", armonicos=12, puntos=256)
    malas = [t for t, ok, _d in e.verificacion if not ok]
    assert not malas, malas
    assert e.estable is True
    assert abs(float(e.ce_critica) / 5.06416851756112e-7 - 1) < 1e-9
    assert abs(float(e.ce_critica) / 5.064007023350741e-7 - 1) < 1e-3          # ngspice
    assert abs(float(e.ce_critica_promediado) / 5.064007023350741e-7 - 1) > 1e-2
