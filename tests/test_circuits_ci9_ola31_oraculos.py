# SPDX-License-Identifier: MIT
"""CI-9 ola 31: el pico real del op-amp contra un oráculo **independiente**.

El dominio construye el netlist con `componentes_netlist`, lo resuelve con
su MNA en `s` (`MnaS`), reconstruye la función de red por DFT y busca el
máximo de `|H(jω)|` y de `ω·|H(jω)|` con la derivada y una guarda densa.

Aquí nada de eso se reutiliza:

- las ecuaciones nodales se escriben a mano desde el **esquema de libro** de
  cada topología (Sallen-Key, MFB, sus versiones de paso alto y de paso
  banda, RC/CR con seguidor) y del macromodelo **tal como lo define**
  `OpAmpReal` (`A(s) = A0/((1 + s/ωa)(1 + s/ω2))`, `ωa = 2π·GBW/A0`, modo
  común `A0/CMRR·(V+ + V−)/2`, `ro` en serie con la salida y la
  realimentación tomada después de `ro`);
- se resuelven con **sympy** en aritmética racional exacta (`s` simbólico);
- el máximo sale de las raíces reales de la derivada de `|H|²` (racional
  en `x = ω²`, coeficientes exactos) con `mpmath.polyroots` a 80 cifras, de
  evaluar en ellas y en los extremos, y de una guarda de 4001 puntos que
  falla si encuentra un valor mayor. (`Poly.intervals`, el aislamiento
  exacto, se probó y tarda decenas de minutos con estos coeficientes.)

Lo que comparten el oráculo y el dominio: los valores de los componentes
(los da el diseño) y la definición del macromodelo. Lo que no comparten: el
netlist, el solucionador, la reconstrucción de la función de red y la
búsqueda del máximo.

Cubre: las siete topologías de un op-amp × cuatro variantes del macromodelo
(solo GBW; GBW + `ro`; GBW + `ro` + CMRR; GBW + segundo polo + `ro` +
CMRR), y **cascadas de dos etapas** en las que la `ro` de la primera queda
cargada por la segunda (el caso que el producto de etapas aisladas
calculaba mal). Las topologías de varios op-amps (KHN, Tow-Thomas, GIC) y el
OTA se contrastan con ngspice en `test_circuits_ci9_ola31_ngspice.py`.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

sympy = pytest.importorskip("sympy")
mpmath = pytest.importorskip("mpmath")

from academic_core.domain.engineering.circuits.contrato import con_precision  # noqa: E402
from academic_core.domain.engineering.circuits.filtros import (  # noqa: E402
    circuito_cascada,
    circuito_etapa,
    disena_filtro,
)
from academic_core.domain.engineering.circuits.filtros_opamp import (  # noqa: E402
    analiza_opamps,
)
from academic_core.domain.engineering.circuits.filtros_topologias import (  # noqa: E402
    OpAmpReal,
    disena_etapa,
)

S = sympy.Symbol("s")
# π racional de 60 cifras: el polo del macromodelo queda en Q y las raíces
# se pueden aislar exactamente (el dominio usa π con 50 cifras; la
# diferencia es ~1e-50 relativa).
mpmath.mp.dps = 80
PI = sympy.Rational(mpmath.nstr(mpmath.pi, 60))
_REJILLA = tuple(Decimal(10) * Decimal(2) ** i for i in range(13))   # 10 Hz … 40,96 kHz

MODELOS = {
    "gbw": OpAmpReal(Decimal("1e5"), Decimal("1e5")),
    "gbw_ro": OpAmpReal(Decimal("1e5"), Decimal("1e5"), None, Decimal("10000")),
    "gbw_ro_cmrr": OpAmpReal(Decimal("1e5"), Decimal("1e5"), None,
                             Decimal("10000"), Decimal("100")),
    "dos_polos": OpAmpReal(Decimal("1e5"), Decimal("1e5"), Decimal("3e5"),
                           Decimal("5000"), Decimal("300")),
}


def _r(x) -> sympy.Rational:
    return sympy.Rational(str(x))


# ---------------------------------------------------------------------------
# Esquemas de libro: (tipo, nudo a, nudo b, nombre del valor) y op-amps
# (no inversora, inversora, salida). El nudo `in` es la fuente de 1 V.
# ---------------------------------------------------------------------------

def _esquema(topologia: str, entrada: str, salida: str, p: str) -> tuple:
    a, b, n = f"{p}a", f"{p}b", f"{p}n"
    if topologia == "rc":            # R serie, C a masa, seguidor
        return ([("R", entrada, a, "R"), ("C", a, "0", "C")], [(a, salida, salida)])
    if topologia == "cr":            # C serie, R a masa, seguidor
        return ([("C", entrada, a, "C"), ("R", a, "0", "R")], [(a, salida, salida)])
    if topologia == "sallen-key":    # ganancia unidad, C1 a la salida
        return ([("R", entrada, a, "R1"), ("R", a, b, "R2"),
                 ("C", a, salida, "C1"), ("C", b, "0", "C2")],
                [(b, salida, salida)])
    if topologia == "sallen-key-pa":
        return ([("C", entrada, a, "C1"), ("C", a, b, "C2"),
                 ("R", a, salida, "R1"), ("R", b, "0", "R2")],
                [(b, salida, salida)])
    if topologia == "mfb":           # Rauch paso bajo
        return ([("R", entrada, a, "R1"), ("C", a, "0", "C1"),
                 ("R", a, salida, "R2"), ("R", a, n, "R3"),
                 ("C", n, salida, "C2")], [("0", n, salida)])
    if topologia == "mfb-pa":
        return ([("C", entrada, a, "C1"), ("R", a, "0", "R1"),
                 ("C", a, salida, "C3"), ("C", a, n, "C2"),
                 ("R", n, salida, "R2")], [("0", n, salida)])
    if topologia == "mfb-pbanda":
        return ([("R", entrada, a, "R1"), ("R", a, "0", "R2"),
                 ("C", a, n, "C1"), ("C", a, salida, "C2"),
                 ("R", n, salida, "R3")], [("0", n, salida)])
    raise AssertionError(topologia)


def _h_simbolica(etapas: tuple, modelo: OpAmpReal) -> list:
    """`[H_i(s)]`: tensión en la salida de cada etapa con `V(in) = 1`."""
    pasivos, opamps, salidas = [], [], []
    entrada = "in"
    for i, etapa in enumerate(etapas, start=1):
        salida = f"s{i}"
        p, o = _esquema(etapa.topologia, entrada, salida, f"e{i}")
        valores = etapa.magnitudes
        pasivos += [(t, x, y, _r(valores[nombre])) for t, x, y, nombre in p]
        opamps += o
        salidas.append(salida)
        entrada = salida
    a0, wa = _r(modelo.a0), 2 * PI * _r(modelo.gbw) / _r(modelo.a0)
    # A(s) = A0/P(s): se multiplica la ecuación de cada op-amp por P(s) para
    # que todas las entradas de la matriz sean polinomios en s.
    polo = 1 + S / wa
    if modelo.f2 is not None:
        polo = polo * (1 + S / (2 * PI * _r(modelo.f2)))
    todos = {n for _t, x, y, _v in pasivos for n in (x, y)}
    todos |= {n for o in opamps for n in o}
    nudos = sorted(todos - {"0", "in"})
    indice = {n: k for k, n in enumerate(nudos)}
    dim = len(nudos)
    fila_kcl = {n: [sympy.Integer(0)] * dim for n in nudos}
    libre = {n: sympy.Integer(0) for n in nudos}       # término de V(in) = 1

    def suma(fila, termino_libre, nudo, coef):
        if nudo == "0":
            return termino_libre
        if nudo == "in":
            return termino_libre - coef          # se pasa al otro miembro
        fila[indice[nudo]] += coef
        return termino_libre

    for t, x, y, val in pasivos:
        y_ad = 1 / val if t == "R" else S * val
        # KCL (corrientes que salen) en x: +y(Vx − Vy); en y: +y(Vy − Vx).
        for desde, hacia in ((x, y), (y, x)):
            if desde in fila_kcl:
                libre[desde] = suma(fila_kcl[desde], libre[desde], desde, y_ad)
                libre[desde] = suma(fila_kcl[desde], libre[desde], hacia, -y_ad)
    salidas_op = {}
    for mas, menos, out in opamps:
        # P(s)·V_int = A0·[(V+ − V−) + (V+ + V−)/(2·CMRR)]
        k_mas, k_menos = a0, -a0
        if modelo.cmrr is not None:
            k_mas += a0 / (2 * _r(modelo.cmrr))
            k_menos += a0 / (2 * _r(modelo.cmrr))
        salidas_op[out] = ((mas, k_mas), (menos, k_menos))
    filas, b = [], []
    for n in nudos:
        if n in salidas_op:
            fila = [sympy.Integer(0)] * dim
            termino = sympy.Integer(0)
            if modelo.ro is None:
                # V_out = V_int  ⇒  P(s)·V_out − A0·(…) = 0
                fila[indice[n]] += polo
                for nudo, k in salidas_op[n]:
                    termino = suma(fila, termino, nudo, -k)
            else:
                # KCL en out: Σ y(Vout − Vx) + (Vout − V_int)/ro = 0, por P(s)
                ro = _r(modelo.ro)
                fila = [sympy.expand(c * polo) for c in fila_kcl[n]]
                termino = sympy.expand(libre[n] * polo)
                fila[indice[n]] += polo / ro
                for nudo, k in salidas_op[n]:
                    termino = suma(fila, termino, nudo, -k / ro)
            filas.append(fila)
            b.append(termino)
        else:
            filas.append(fila_kcl[n])
            b.append(libre[n])
    from sympy.polys.matrices import DomainMatrix
    anillo = sympy.QQ[S]
    filas = [[sympy.expand(c) for c in fila] for fila in filas]
    b = [sympy.expand(c) for c in b]
    m = DomainMatrix.from_list_sympy(dim, dim, filas).convert_to(anillo)
    det = m.det()
    resultado = []
    for salida in salidas:
        j = indice[salida]
        columnas = [[b[i] if jj == j else filas[i][jj] for jj in range(dim)]
                    for i in range(dim)]
        num = DomainMatrix.from_list_sympy(dim, dim, columnas).convert_to(anillo).det()
        resultado.append(sympy.cancel(anillo.to_sympy(num) / anillo.to_sympy(det)))
    return resultado


def _maximo_exacto(h, f_lo: Decimal, f_hi: Decimal, peso_x: bool) -> tuple:
    """`(max, f)` de `|H(jω)|` (o `ω·|H(jω)|`) en `[f_lo, f_hi]` Hz.

    `|H(jω)|² = A(x)/B(x)` con `x = ω²` y coeficientes racionales exactos;
    los candidatos son los extremos y las raíces reales de la derivada.
    """
    w = sympy.Symbol("w", real=True)
    x = sympy.Symbol("x", positive=True)
    num, den = sympy.fraction(sympy.cancel(h))

    def abs2(p):
        pj = sympy.expand(p.subs(S, sympy.I * w))
        re, im = sympy.re(pj), sympy.im(pj)
        q = sympy.expand(re ** 2 + im ** 2)
        return sympy.Poly(q.subs(w, sympy.sqrt(x)), x)

    a, b = abs2(num), abs2(den)
    if peso_x:
        a = a * sympy.Poly(x, x)
    deriv = a.diff(x) * b - a * b.diff(x)
    mpmath.mp.dps = 60
    dos_pi = 2 * mpmath.pi
    x_lo = sympy.Rational(mpmath.nstr((dos_pi * mpmath.mpf(str(f_lo))) ** 2, 70))
    x_hi = sympy.Rational(mpmath.nstr((dos_pi * mpmath.mpf(str(f_hi))) ** 2, 70))
    # Raíces reales de la derivada con mpmath.polyroots (80 cifras) sobre el
    # polinomio en y = x/x_ref (bien condicionado) y una guarda de muestreo
    # denso: si algún punto supera al mejor candidato, la prueba falla.
    mpmath.mp.dps = 80
    lo_f, hi_f = mpmath.mpf(x_lo.p) / x_lo.q, mpmath.mpf(x_hi.p) / x_hi.q
    x_ref = mpmath.sqrt(lo_f * hi_f)

    def coefs(p):
        c = [mpmath.mpf(k.p) / mpmath.mpf(k.q) for k in p.all_coeffs()]
        grado = len(c) - 1
        return [ci * x_ref ** (grado - i) for i, ci in enumerate(c)]
    cd, ca, cb = coefs(deriv), coefs(a), coefs(b)
    escala = max(abs(c) for c in cd) if not deriv.is_zero else 1
    candidatos = [lo_f / x_ref, hi_f / x_ref]
    if not deriv.is_zero and len(cd) > 1:
        raices = mpmath.polyroots([c / escala for c in cd], maxsteps=2000, extraprec=400)
        for z in raices:
            z = mpmath.mpc(z)
            if abs(z.imag) <= mpmath.mpf("1e-30") * (1 + abs(z.real)):
                y = z.real
                if lo_f / x_ref <= y <= hi_f / x_ref:
                    candidatos.append(y)

    def valor(y):
        return mpmath.polyval(ca, y) / mpmath.polyval(cb, y)

    mejor = max(candidatos, key=valor)
    v_mejor = valor(mejor)
    razon = hi_f / lo_f
    for k in range(4001):
        y = lo_f / x_ref * razon ** (mpmath.mpf(k) / 4000)
        assert valor(y) <= v_mejor * (1 + mpmath.mpf("1e-30")), "la guarda encontró un máximo mayor"
    return mpmath.sqrt(v_mejor), mpmath.sqrt(mejor * x_ref) / dos_pi


def _comprueba(etapas: tuple, modelo: OpAmpReal) -> None:
    with con_precision():
        res = analiza_opamps(etapas, circuito_etapa, _REJILLA,
                             ajuste=Decimal(1), vin_pico=Decimal(1),
                             vos=None, ib=None, en=None, opamp=modelo,
                             circuito_cascada=circuito_cascada)
    assert res.real_motivo == "", res.real_motivo
    assert len(res.excursion_real) == len(etapas)
    hs = _h_simbolica(etapas, modelo)
    f_lo, f_hi = min(_REJILLA), max(_REJILLA)
    slews = []
    for (etapa_i, amp, f), h in zip(res.excursion_real, hs):
        esperado, f_esperada = _maximo_exacto(h, f_lo, f_hi, peso_x=False)
        assert abs(mpmath.mpf(str(amp)) / esperado - 1) < mpmath.mpf("1e-25"), (
            etapa_i, amp, esperado)
        assert abs(mpmath.mpf(str(f)) / f_esperada - 1) < mpmath.mpf("1e-10"), (
            etapa_i, f, f_esperada)
        slews.append(_maximo_exacto(h, f_lo, f_hi, peso_x=True)[0])
    assert res.sr_real is not None
    assert abs(mpmath.mpf(str(res.sr_real)) / max(slews) - 1) < mpmath.mpf("1e-25")
    # El necesario nunca es menor que el real certificado.
    assert res.sr_necesario >= res.sr_real


ETAPAS_SIMPLES = [("pb", "0.7"), ("pb", "15"), ("pa", "0.7"), ("pa", "15"),
                  ("pbanda", "3"), ("pb", None), ("pa", None)]


@pytest.mark.parametrize("modelo", sorted(MODELOS))
@pytest.mark.parametrize("forma,q", ETAPAS_SIMPLES)
def test_una_etapa_contra_sympy_exacto(forma, q, modelo):
    with con_precision():
        etapa = disena_etapa(forma, Decimal(1000),
                             None if q is None else Decimal(q), Decimal("1e-8"))
    _comprueba((etapa,), MODELOS[modelo])


@pytest.mark.parametrize("modelo", ["gbw", "gbw_ro_cmrr", "dos_polos"])
@pytest.mark.parametrize("tipo,n", [("butterworth", 4), ("chebyshev1", 4)])
def test_cascada_cargada_contra_sympy_exacto(tipo, n, modelo):
    """Dos etapas; con `ro`, la segunda carga la salida de la primera."""
    filtro = disena_filtro(tipo, "1000", "1", "4000", "40", n=n)
    assert len(filtro.etapas) == 2
    _comprueba(filtro.etapas, MODELOS[modelo])


def test_la_carga_entre_etapas_cambia_el_pico():
    """Regresión: el producto de etapas aisladas no es la cascada con `ro`.

    Antes del arreglo, la etapa 2 de este Butterworth daba 1,04747 V (el
    producto) frente a 1,05683 V de la cascada (sympy y ngspice).
    """
    filtro = disena_filtro("butterworth", "1000", "3.0103", "4000", "40", n=4)
    modelo = MODELOS["gbw_ro_cmrr"]
    hs = _h_simbolica(filtro.etapas, modelo)
    aislada = [_h_simbolica((e,), modelo)[0] for e in filtro.etapas]
    f_lo, f_hi = min(_REJILLA), max(_REJILLA)
    cascada, _f = _maximo_exacto(hs[1], f_lo, f_hi, False)
    producto, _f = _maximo_exacto(sympy.cancel(aislada[0] * aislada[1]),
                                  f_lo, f_hi, False)
    assert abs(cascada / producto - 1) > mpmath.mpf("0.005")
    with con_precision():
        res = analiza_opamps(filtro.etapas, circuito_etapa, _REJILLA,
                             ajuste=Decimal(1), vin_pico=Decimal(1), vos=None,
                             ib=None, en=None, opamp=modelo,
                             circuito_cascada=circuito_cascada)
    amp = res.excursion_real[1][1]
    assert abs(mpmath.mpf(str(amp)) / cascada - 1) < mpmath.mpf("1e-25")


def test_sin_netlist_de_cascada_la_lectura_real_no_se_certifica():
    """Falla cerrado: con `ro` y sin `circuito_cascada` no hay lectura real."""
    filtro = disena_filtro("butterworth", "1000", "3.0103", "4000", "40", n=4)
    with con_precision():
        res = analiza_opamps(filtro.etapas, circuito_etapa, _REJILLA,
                             ajuste=Decimal(1), vin_pico=Decimal(1), vos=None,
                             ib=None, en=None, opamp=MODELOS["gbw_ro"])
    assert res.excursion_real == ()
    assert res.sr_real is None
    assert "carga" in res.real_motivo


def test_la_especificacion_con_ro_se_juzga_en_la_cascada():
    """Regresión: la fila de la especificación usaba el producto de etapas.

    Con `ro` la comprobación cruzada (motor de alterna frente al MNA en `s`)
    daba un 7,5 % de error y salía falsa mientras la especificación salía
    verdadera con datos del producto. Ahora las dos se hacen en la cascada.
    """
    filtro = disena_filtro("butterworth", "1000", "3.0103", "4000", "40", n=4,
                           gbw="1e5", ro="10000", cmrr="100")
    filas = {nombre: (ok, detalle) for nombre, ok, detalle in filtro.verificacion}
    clave = [k for k in filas if k.startswith("con op-amps reales, la cascada")]
    assert len(clave) == 1 and "cascada entera" in clave[0]
    ok, detalle = filas[clave[0]]
    assert ok, detalle
    modelo = OpAmpReal(Decimal("1e5"), Decimal("1e5"), None, Decimal("10000"),
                       Decimal("100"))
    h = _h_simbolica(filtro.etapas, modelo)[1]
    for f, aten, _m in filtro.gbw_real:
        w = 2 * PI * _r(f)
        modulo = sympy.Abs(h.subs(S, sympy.I * w)).evalf(60)
        esperado = -20 * mpmath.log10(mpmath.mpf(str(modulo))
                                      * mpmath.mpf(str(abs(filtro.ajuste))))
        assert abs(mpmath.mpf(str(aten)) - esperado) < mpmath.mpf("1e-20"), f
