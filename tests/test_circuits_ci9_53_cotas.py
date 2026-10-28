# SPDX-License-Identifier: MIT
"""Cotas rigurosas del espectro de Floquet (gate CI9-53, `cotas_espectro`).

Qué se prueba y con qué oráculo:
* la aritmética de bolas: el valor exacto (fracciones) cae dentro de la bola
  en sumas, productos, inversas y determinantes, a 8 cifras (donde el
  redondeo manda) y a 60; una mutación que quita el término de redondeo del
  producto se detecta;
* el rango exacto de `C` y el grado certificado;
* los discos encierran los ceros que da **otro método**: el Newton en
  Decimal sobre `det(I − D·T)` (`_Floquet.raiz`, desde cada cero de la
  banda central) y el QZ de scipy de la matriz de Hill (coma flotante);
* el encierro no depende de la calidad de las aproximaciones (una
  aproximación desplazada da un disco mayor que sigue conteniendo el cero);
* falla cerrado con aproximaciones repetidas o en número distinto del grado;
* integrado en `estabilidad_amplitud(..., cotas_rigurosas=True)`.

Lo que no prueba (ni afirma el módulo): la truncación a K armónicos, el
error de la órbita ni el redondeo al guardar las matrices.
"""

from __future__ import annotations

import importlib.util
import random
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import cotas_espectro as C
from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.osciladores import disena_cristal
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC

sys.path.insert(0, str(Path(__file__).parent))

_PIERCE = ("100e-12", "100e-12", "160")


def _floquet(ce: str):
    with con_precision():
        cr = disena_cristal("25e-3", "1e-12", "5e-12", "160")
        tr = R.Transistor()
        nb = R._NucleoBalance(cr, Decimal(2000), Decimal("4e-5"), R.tension_termica("300.15"),
                              Decimal("1e5"), Decimal("1e6"), tr, None, Decimal(ce), None, 6,
                              128, cristal=R._cristal_dominio(_PIERCE))
        x, f = R._descriptiva_cristal(cr, Decimal(2000), tr, Decimal("1e6"), Decimal("1e5"),
                                      Decimal("4e-5"), R._cristal_dominio(_PIERCE))
        u = nb.resuelve(x, nb.pi2 * f, Decimal("4e-5"))
        return R._Floquet(nb, u[0], u[1], u[2:], Decimal("4e-5"), 6)


@pytest.fixture(scope="module")
def pierce43():
    fl = _floquet("4.3e-8")
    esp = fl.espectro()
    return fl, esp, C.cotas_espectro(fl, esp.raices)


# -- aritmética de bolas ---------------------------------------------------------------

def _frac(b):
    return Fraction(b[0]), Fraction(b[1])


def _dentro(exacto, bola) -> bool:
    dr, di = exacto[0] - Fraction(bola[0]), exacto[1] - Fraction(bola[1])
    return dr * dr + di * di <= Fraction(bola[2]) ** 2


def _azar(rng, ar, cifras=12):
    def d():
        return Decimal(rng.randint(-10 ** cifras, 10 ** cifras)) / Decimal(10) ** rng.randint(0, 6)
    re, im = d(), d()
    return ar.exacto(re, im), (Fraction(re), Fraction(im))


def _mul(a, b):
    return a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]


@pytest.mark.parametrize("prec", [8, 60])
def test_bolas_contienen_el_valor_exacto(prec):
    rng = random.Random(prec)
    ar = C._Aritmetica(prec)
    for _ in range(300):
        (a, ea), (b, eb) = _azar(rng, ar), _azar(rng, ar)
        assert _dentro((ea[0] + eb[0], ea[1] + eb[1]), ar.mas(a, b))
        assert _dentro(_mul(ea, eb), ar.por(a, b))
        if ea != (0, 0):
            n2 = ea[0] ** 2 + ea[1] ** 2
            inv = ar.inversa(a)
            assert inv is not None and _dentro((ea[0] / n2, -ea[1] / n2), inv)
    # Cadenas largas (el radio acumula): Horner de grado 40.
    for _ in range(20):
        coefs = [_azar(rng, ar) for _ in range(41)]
        z, ez = _azar(rng, ar, 3)
        acc, eacc = ar.cero, (Fraction(0), Fraction(0))
        for c, ec in coefs:
            acc = ar.mas(ar.por(acc, z), c)
            m = _mul(eacc, ez)
            eacc = (m[0] + ec[0], m[1] + ec[1])
        assert _dentro(eacc, acc)


def _det_exacto(m):
    a = [[x for x in fila] for fila in m]
    n = len(a)
    det = (Fraction(1), Fraction(0))
    for k in range(n):
        piv = next((i for i in range(k, n) if a[i][k] != (0, 0)), None)
        if piv is None:
            return (Fraction(0), Fraction(0))
        if piv != k:
            a[k], a[piv] = a[piv], a[k]
            det = (-det[0], -det[1])
        det = _mul(det, a[k][k])
        n2 = a[k][k][0] ** 2 + a[k][k][1] ** 2
        inv = (a[k][k][0] / n2, -a[k][k][1] / n2)
        for i in range(k + 1, n):
            f = _mul(a[i][k], inv)
            for j in range(k, n):
                p = _mul(f, a[k][j])
                a[i][j] = (a[i][j][0] - p[0], a[i][j][1] - p[1])
    return det


@pytest.mark.parametrize("prec", [8, 60])
def test_determinante_en_bolas_contiene_el_exacto(prec):
    rng = random.Random(100 + prec)
    ar = C._Aritmetica(prec)
    for n in (2, 4, 7):
        for _ in range(5):
            pares = [[_azar(rng, ar, 6) for _ in range(n)] for _ in range(n)]
            d = ar.det([[b for b, _e in fila] for fila in pares])
            assert d is not None
            assert _dentro(_det_exacto([[e for _b, e in fila] for fila in pares]), d)


def test_inversa_de_una_bola_con_el_cero_falla_cerrado():
    ar = C._Aritmetica(30)
    assert ar.inversa((Decimal("1e-5"), Decimal("1e-5"), Decimal("2e-5"))) is None
    assert ar.det([[ar.cero, ar.uno], [ar.cero, ar.uno]]) is None


def _mutante(viejo, nuevo):
    fuente = Path(C.__file__)
    texto = fuente.read_text(encoding="utf-8")
    assert texto.count(viejo) == 1, viejo
    nombre = "academic_core.domain.engineering.circuits._mutante_ci9_53_cotas"
    spec = importlib.util.spec_from_loader(nombre, loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "academic_core.domain.engineering.circuits"
    sys.modules[nombre] = mod
    try:
        exec(compile(texto.replace(viejo, nuevo), str(fuente), "exec"), mod.__dict__)
    finally:
        sys.modules.pop(nombre, None)
    return mod


@pytest.mark.parametrize("viejo, nuevo, op", [
    ("        r = up.add(r, up.multiply(up.multiply(2, self.u), up.multiply(ma, mb)))\n", "\n",
     "por"),
    ("        r = up.add(up.add(a[2], b[2]), up.multiply(self.u, up.add(re.copy_abs(), "
     "im.copy_abs())))\n", "        r = up.add(a[2], b[2])\n", "mas"),
])
def test_mutaciones_del_redondeo_se_detectan(viejo, nuevo, op):
    # Entradas exactas (7 cifras a precisión 8): el único error es el redondeo
    # de la operación, que es justo el término que quita el mutante.
    rng = random.Random(7)
    for mod, debe in ((C, 0), (_mutante(viejo, nuevo), 1)):
        ar = mod._Aritmetica(8)
        fuera = 0
        for _ in range(200):
            (a, ea), (b, eb) = _azar(rng, ar, 6), _azar(rng, ar, 6)
            assert a[2] == 0 and b[2] == 0
            if op == "por":
                fuera += not _dentro(_mul(ea, eb), ar.por(a, b))
            else:
                fuera += not _dentro((ea[0] + eb[0], ea[1] + eb[1]), ar.mas(a, b))
        assert (fuera > 0) == bool(debe), (mod.__name__, fuera)


# -- grado y discos ----------------------------------------------------------------------

def test_rango_exacto():
    d = Decimal
    assert C._rango_exacto([[d(1), d(2)], [d(2), d(4)]]) == 1
    assert C._rango_exacto([[d(0), d(0)], [d(0), d(0)]]) == 0
    assert C._rango_exacto([[d("1e-40"), d(0)], [d(0), d(1)]]) == 2


def test_pierce_grado_certificado_y_ceros_de_otro_metodo_dentro(pierce43):
    fl, esp, cot = pierce43
    assert cot.valido, cot.motivo
    assert cot.grado == 13 * 5 == esp.grado
    w = float(fl.w)
    assert max(r for _c, r in C.discos_complejos(cot)) < 1e-10 * w
    # Newton en Decimal desde cada cero de la banda central: dentro de su disco.
    discos = cot.discos
    for zc in esp.central():
        with con_precision():
            z = fl.raiz(DC(Decimal(repr(zc.real)), Decimal(repr(zc.imag))))
        if z is None:
            continue                                 # el modo de fase (λ ≈ 0) no se sigue así
        dentro = [i for i, ((cx, cy), r) in enumerate(discos)
                  if (z.re - cx) ** 2 + (z.im - cy) ** 2 <= r * r]
        assert dentro, z
    # Las componentes de la banda central: 1 cero cada una; 2 inestables y el modo de fase.
    central = cot.central()
    assert all(c[1] == 1 for c in central)
    assert sum(1 for c in central if c[2] == "inestable") == 2
    assert sum(1 for c in central if c[2] == "indeciso") == 1


def test_pierce_qz_de_scipy_cae_en_los_discos(pierce43):
    pytest.importorskip("scipy")
    import circuits_floquet_hill as HL
    fl, _esp, cot = pierce43
    discos = C.discos_complejos(cot)
    w = float(fl.w)
    for z in HL.exponentes(fl):
        # QZ es coma flotante: su error (~1e-9·ω) puede sacarlo de discos tan finos.
        assert min(abs(z - c) - r for c, r in discos) <= 1e-8 * w, z


def test_aproximacion_desplazada_sigue_encerrada(pierce43):
    fl, esp, cot = pierce43
    w = float(fl.w)
    raices = list(esp.raices)
    i = min(range(len(raices)), key=lambda j: abs(raices[j] - complex(2060.558, 19030.13)))
    raices[i] += 3e-4 * w                            # aproximación mala
    malo = C.cotas_espectro(fl, tuple(raices))
    assert malo.valido
    r_malo = malo.discos[i][1]
    assert r_malo > 100 * cot.discos[i][1]           # el disco crece…
    (cx, cy), r = malo.discos[i]
    with con_precision():
        z = fl.raiz(DC(Decimal("2060.558"), Decimal("19030.13")))
    # …y el cero sigue en la unión (en la componente del disco desplazado).
    comp = next(c for c in malo.componentes if i in c[0])
    assert any((z.re - malo.discos[j][0][0]) ** 2 + (z.im - malo.discos[j][0][1]) ** 2
               <= malo.discos[j][1] ** 2 for j in comp[0])


def test_falla_cerrado_con_aproximaciones_malas(pierce43):
    fl, esp, _cot = pierce43
    raices = list(esp.raices)
    assert not C.cotas_espectro(fl, tuple(raices[:-1])).valido        # una de menos
    repetidas = raices[:-1] + [raices[0]]
    r = C.cotas_espectro(fl, tuple(repetidas))
    assert not r.valido and "repetidas" in r.motivo


@pytest.mark.parametrize("ce, inestables", [("3.6e-8", 0), ("4.3e-8", 2)])
def test_integrado_en_estabilidad_amplitud(ce, inestables):
    with con_precision():
        cr = disena_cristal("25e-3", "1e-12", "5e-12", "160")
    e = R.estabilidad_amplitud(cr, "2000", "4e-5", ce, beta="1e5", r_base="1e6",
                               temperatura="300.15", modelo="floquet", cristal=_PIERCE,
                               cotas_rigurosas=True)
    filas = [f for f in e.verificacion if f[0].startswith("cotas rigurosas")]
    assert len(filas) == 3 and all(ok for _t, ok, _d in filas), filas
    assert e.estable is (inestables == 0)
    assert e.cotas is not None and e.cotas.valido
    assert sum(c[1] for c in e.cotas.central() if c[2] == "inestable") == inestables
    assert abs(float(e.ce_critica) / 3.75207798678433e-8 - 1) < 1e-9


@pytest.mark.parametrize("rbb", ["200", "1e-6"])
def test_cotas_con_rbb(rbb):
    # Con rbb = 1e-6 Ω hay ceros cerca de −1e17 1/s: los nodos del coeficiente
    # principal van fuera de todos ellos (si no, la bola de c_N contenía el cero).
    with con_precision():
        cr = disena_cristal("25e-3", "1e-12", "5e-12", "160")
        tr = R.Transistor(cpi=Decimal("10e-12"), cmu=Decimal("1e-12"))
        nb = R._NucleoBalance(cr, Decimal(2000), Decimal("4e-5"), R.tension_termica("300.15"),
                              Decimal("1e5"), Decimal("1e6"), tr, None, Decimal("4.3e-8"), None,
                              6, 128, cristal=R._cristal_dominio(_PIERCE), rbb=Decimal(rbb))
        x, f = R._descriptiva_cristal(cr, Decimal(2000), tr, Decimal("1e6"), Decimal("1e5"),
                                      Decimal("4e-5"), R._cristal_dominio(_PIERCE),
                                      rbb=Decimal(rbb))
        u = nb.resuelve(x, nb.pi2 * f, Decimal("4e-5"))
        fl = R._Floquet(nb, u[0], u[1], u[2:], Decimal("4e-5"), 6)
        esp = fl.espectro()
    cot = C.cotas_espectro(fl, esp.raices)
    assert cot.valido, cot.motivo
    assert cot.grado == 13 * 6
    central = cot.central()
    assert sum(1 for c in central if c[2] == "inestable") == 2
    assert sum(1 for c in central if c[2] == "indeciso") == 1
