# SPDX-License-Identifier: MIT
"""Altet, *Exercicis d'anàlisi de circuits* (ETSETB, UPC, 2011): Treball 1–5.

Fuentes (UPCommons, descargadas el 2026-11-01; no están en el repositorio):

* Enunciados: ``treballs_estudiants_fonaments_electronica-4316.pdf`` (4 páginas),
  SHA-256 ``94d5bfadb439abc822a8a6c11f6f69d9517c430056d8db893971c69ba46b4813``.
* Soluciones, cuatro RAR (presentaciones Prezi con un PDF de imágenes cada una; no se
  ejecutó nada de su interior, solo se leyó ``content.xml`` y se miraron las imágenes):

  =============================  ==============================================================
  ``treball_1-4293.rar``         ``162f1bd18378fdb14ee71f54795337d75141af82d2825fa7f5c3d9365495761a``
  ``treball_estudiants_2-4293``  ``c69bd5403564f917bdedd09ec021249177d18ab88d2ee740a5dc16e3f3674312``
  ``treball_estudiants_3-4293``  ``9376f01ba40c337cba618423c110921d9d1715f81880f2b1b11ff488e545d1fe``
  ``treball_estudiants_4-4293``  ``decef86292f026ffcc18facbf4c355ca6ccc6dcf0c2230777ae8b0a26b351ecf``
  =============================  ==============================================================

Autoría y revisión (según los propios ficheros): el PDF de enunciados dice «Autors de les
solucions: estudiants del curs Fonaments Electrònica 2011-12 (Adrià Romero López, Pau Ballart
Godoy)» y «Revisió de les solucions: Josep Altet»; las diapositivas llevan «Supervisió: Josep
Altet». Es lo que los ficheros *afirman*; no se ha podido comprobar por otra vía. El usuario
aceptó estas soluciones como evidencia del criterio (b) (2026-11-01).

Alcance: 5 trabajos. Treball 1–4 se transcriben (esquema leído de la figura del PDF de
enunciados; las lecturas, en ``LECTURAS``). Treball 5 (diodo Zener) está ``FUERA``: su solución
no está en los RAR (solo un enlace externo a un documento iWork) y no hay valor oficial que
contrastar.

Cómo se comprueba (ninguna comprobación usa el procedimiento de los estudiantes):

* Treball 3 y 4 (continua, con dependientes): ``resolver_dc`` automático y forzando cada
  método aplicable; Tellegen; el valor impreso se compara exacto (todos son enteros o racionales
  simples en el libro).
* Treball 1 y 2 (transitorios): ``solve_transitorio`` para ``x(0⁺)``, ``x(∞)`` y ``τ``; segundo
  camino: ``x(∞)`` por DC con el almacén sustituido (L→cortocircuito, C→abierto), ``Rth`` por el
  solver de Thévenin, y la curva por integración Runge-Kutta 4 de ``x' = (x∞ − x)/τ`` (no usa
  ``exp``). Los dos caminos comparten el parser y el solver DC: no son independientes de ellos.
* Las tablas impresas por los estudiantes se comparan con su propia fórmula y con el motor; lo que
  no cuadra está en ``DISCREPANCIAS`` con el valor exacto.

Límites: la transcripción de las figuras es manual; que el motor reproduzca estas soluciones
prueba estos 4 circuitos, no el análisis de circuitos en general. La polaridad de VA y VB en el
Treball 1 y el sentido de la fuente dependiente en el Treball 3 se leen de símbolos pequeños
(``LECTURAS``); en los dos casos la lectura elegida es la que reproduce las cifras impresas, así
que la figura *no* las verifica de forma independiente.
"""

from __future__ import annotations

import math
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits import solver as S
from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_transitorio
from academic_core.domain.circuits.circuits import spice as SP
from tests.test_circuits_examenes_tc_resueltos import red as _red_laxo
from tests.test_circuits_mujal_marin_cc import _absorbidas, _resuelve, _v

EPS = F(1, 10 ** 18)


def red(cuerpo: str):
    """Como ``red`` de los exámenes, pero **falla si el parser ignora alguna línea**.

    ``parse_spice`` no lanza ante un valor ilegible (p. ej. ``21/2``): lo anota en
    ``InformeSpice.ignoradas`` y sigue sin esa fuente. El ``red`` laxo descarta ese informe, y
    el circuito resuelto sería otro sin que la prueba lo note.
    """
    _, info = SP.parse_spice("tc\n" + cuerpo + ".model DF D\n.end\n")
    assert not info.ignoradas, info.ignoradas
    return _red_laxo(cuerpo)

FUERA = {
    "5": "diodo Zener (VZ=5 V, Vγ=0,7 V): la solución solo está en un enlace externo (iWork) y no en "
         "los RAR; sin valor oficial no hay nada que contrastar. La orientación del diodo en la figura "
         "tampoco se ha verificado",
}

LECTURAS = {
    "1": "VA y VB con el + arriba (la longitud de las placas es pequeña en la figura); R3 entre la "
         "rama de R1 y VB. Es la lectura que da iL(0)=1 mA, iL(∞)=2 mA y τ=1 µs, y reproduce la "
         "fórmula general de los estudiantes iL(∞)=(R2·VB+R3·VA)/(R1R2+R1R3+R2R3) (se comprueba)",
    "2": "el condensador une el nudo inferior izquierdo (R3, interruptor t1) con el inferior derecho "
         "(R2, IA, R4); Vc = V(izq) − V(der); Vc(0)=0 se toma del enunciado de los estudiantes "
         "(interruptor de t=0 abierto antes)",
    "3": "fuente dependiente 5m·vx con la flecha hacia arriba (inyecta en el nudo de 2 kΩ|1 kΩ); "
         "la de 2 V con el + a la derecha",
    "4": "βI1 inyecta en A (flecha hacia abajo desde Vcc); Ia hacia arriba; I1 baja por R2",
}

DISCREPANCIAS: dict[str, str] = {}

# ---------------------------------------------------------------------------
# Treball 3 y 4 (continua)
# ---------------------------------------------------------------------------

NET3 = "I1 0 P 4m\nR1 P A 2k\nG1 0 A P A 5m\nR2 A C 1k\nV1 B C 2\nI2 0 B 3m\nR3 B 0 2k\n"
NET4 = "V1 T 0 5\nR1 T M 2k\nF1 T M Vs 7\nVs M M1 0\nR2 M1 0 3k\nI1 0 M 2m\n"


def _entrega(net, s, ref):
    return -_absorbidas(net, s)[ref]


def _tellegen(net, s):
    p = _absorbidas(net, s)
    assert abs(sum(p.values(), F(0))) <= EPS * (1 + sum(abs(x) for x in p.values()))


def test_treball_3():
    s, metodos = _resuelve(NET3)
    assert "MNA" in metodos                                   # con dependiente solo aplica MNA
    _tellegen(NET3, s)
    assert _v(s, "P", "A") == 8                               # vx
    assert F(s.corrientes["R2"]) == F(44, 1000)               # ix
    assert _v(s, "B") == 94                                   # vo
    # potencias entregadas por las fuentes independientes (signo del libro: entregada)
    assert _entrega(NET3, s, "I1") == F(576, 1000)
    assert _entrega(NET3, s, "V1") == F(88, 1000)
    assert _entrega(NET3, s, "I2") == F(282, 1000)
    # la dependiente entrega 5m·vx·V(A) = 40 mA · 136 V (no la pide el enunciado; cierra Tellegen)
    assert _v(s, "A") == 136
    assert _entrega(NET3, s, "G1") == F(5440, 1000)


def test_treball_4():
    s, metodos = _resuelve(NET4)
    assert "MNA" in metodos
    _tellegen(NET4, s)
    assert _v(s, "M") == -3                                   # VA − VB
    assert F(s.corrientes["R2"]) == F(-1, 1000)               # I1
    assert _entrega(NET4, s, "V1") == F(-15, 1000)            # absorbe 15 mW: disipada
    assert _entrega(NET4, s, "F1") == F(56, 1000)             # entregada
    assert _entrega(NET4, s, "I1") == F(-6, 1000)             # absorbe 6 mW: disipada


@pytest.mark.parametrize("net,ref", [(NET3, "R1"), (NET3, "R3"), (NET4, "R1"), (NET4, "R2")])
def test_las_comprobaciones_de_continua_discriminan(net, ref):
    """Duplicar una resistencia cambia lo que se comprueba (no aprueban cualquier circuito)."""
    lineas = net.strip().splitlines()
    mut = []
    for ln in lineas:
        t = ln.split()
        mut.append(f"{t[0]} {t[1]} {t[2]} {2 * int(t[3][:-1])}k" if t[0] == ref else ln)
    s = S.resolver_dc(red("\n".join(mut) + "\n")).solucion
    if net is NET3:
        assert (_v(s, "P", "A"), F(s.corrientes["R2"]), _v(s, "B")) != (8, F(44, 1000), 94)
    else:
        assert (_v(s, "M"), F(s.corrientes["R2"])) != (-3, F(-1, 1000))


# ---------------------------------------------------------------------------
# Treball 1 y 2 (transitorios)
# ---------------------------------------------------------------------------


def _rth_y_xinf_por_otro_camino(net, ref, puerto, rama):
    """x(∞) por DC con la bobina en cortocircuito (corriente de ``rama``, en serie con ella) y
    Rth por Thévenin con la bobina fuera (no pasa por transitorio.py)."""
    sin, corto = [], []
    for ln in net.strip().splitlines():
        t = ln.split()
        if t[0] == ref:
            corto.append(f"Vk {t[1]} {t[2]} 0")
        else:
            sin.append(ln)
            corto.append(ln)
    dc = S.resolver_dc(red("\n".join(corto) + "\n")).solucion
    th = S.resolver_dc(red("\n".join(sin) + "\n"), objetivo="THEVENIN", puerto=puerto)
    assert th.sello.ok
    return F(dc.corrientes[rama]), F(th.equivalente["Rth"])


def _rk4(x0, xinf, tau, t, pasos=4000):
    """x' = (xinf − x)/tau por Runge-Kutta 4 (sin ``exp``)."""
    h = t / pasos
    x = x0
    f = lambda y: (xinf - y) / tau  # noqa: E731
    for _ in range(pasos):
        k1 = f(x)
        k2 = f(x + h * k1 / 2)
        k3 = f(x + h * k2 / 2)
        k4 = f(x + h * k3)
        x += h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    return x


T1_ANTES = "VA T 0 4\nR1 T m 2k\nL1 m J 3m\nR2 J 0 2k\n"
T1_DESPUES = T1_ANTES + "R3 T B 2k\nVB B J 8\n"


def test_treball_1():
    ini = EstadoInicial("permanente", circuito_previo=red(T1_ANTES))
    sol = solve_transitorio([Tramo(red(T1_DESPUES), F(0), None)], "L1", ini)
    tr = sol.tramos[0]
    x0, xinf, tau = F(tr.x0), F(tr.xinf), F(tr.tau)
    assert (x0, xinf, tau) == (F(1, 1000), F(2, 1000), F(1, 10 ** 6))      # 1 mA, 2 mA, 1 µs
    # segundo camino: x(∞) por DC con L en cortocircuito y Rth por Thévenin
    xi2, rth = _rth_y_xinf_por_otro_camino(T1_DESPUES, "L1", ("m", "J"), "R1")
    assert xi2 == xinf and rth == 3000 and F(3, 1000) / rth == tau
    # iL(0) por DC del circuito previo (L en cortocircuito)
    antes = S.resolver_dc(red("VA T 0 4\nR1 T m 2k\nVk m J 0\nR2 J 0 2k\n")).solucion
    assert F(antes.corrientes["R1"]) == x0
    # fórmula general de los estudiantes, con valores distintos (la lectura de la figura la reproduce)
    for va, vb, r1, r2, r3 in ((4, 8, 2, 2, 2), (5, 3, 1, 4, 7), (9, 2, 3, 5, 2)):
        net = (f"VA T 0 {va}\nR1 T m {r1}\nVk m J 0\nR2 J 0 {r2}\nR3 T B {r3}\nVB B J {vb}\n")
        i = F(S.resolver_dc(red(net)).solucion.corrientes["R1"])
        assert i == F(r2 * vb + r3 * va, r1 * r2 + r1 * r3 + r2 * r3)
    # iL(nτ) = 2 mA − 1 mA·e^(−n): evaluación del motor frente a RK4 (n = 1…5)
    for n in range(1, 6):
        eng = float(sol.evalua(F(n, 10 ** 6)))
        rk = _rk4(float(x0), float(xinf), float(tau), n * 1e-6)
        assert abs(eng - rk) <= 1e-12, (n, eng, rk)
        assert abs(eng - (2e-3 - 1e-3 * math.exp(-n))) <= 1e-12
    # el valor en t = 0⁺ es el de la bobina (no cambia bruscamente)
    assert F(sol.evalua(F(0))) == x0


T2_T1 = "R1 a N 2k\nR3 a X 1k\nR2 N 0 1k\nI1 0 N 8m\nC1 X 0 2u\n"
T2_T2 = T2_T1 + "R4 X 0 4k\n"


@pytest.mark.parametrize("k", [5, 2])
def test_treball_2(k):
    t1 = F(8 * k, 1000)                                       # t1 = k·τ1 con τ1 = 8 ms
    sol = solve_transitorio([Tramo(red(T2_T1), F(0), t1), Tramo(red(T2_T2), t1, None)],
                            "C1", EstadoInicial("valor", F(0)))
    a, b = sol.tramos
    assert (F(a.tau), F(a.x0), F(a.xinf)) == (F(8, 1000), 0, 8)
    assert (F(b.tau), F(b.xinf)) == (F(4, 1000), 4)
    # segundo camino por tramo: Vc(∞) por DC con C abierto, Rth por Thévenin
    for net, tau, vinf in ((T2_T1, F(8, 1000), 8), (T2_T2, F(4, 1000), 4)):
        sin = net.replace("C1 X 0 2u\n", "")
        dc = S.resolver_dc(red(sin)).solucion
        th = S.resolver_dc(red(sin), objetivo="THEVENIN", puerto=("X", "0"))
        assert _v(dc, "X") == vinf and F(th.equivalente["Rth"]) * F(2, 10 ** 6) == tau
    # evolución: motor frente a RK4 por tramos (el segundo parte del valor real Vc(t1))
    v1 = _rk4(0.0, 8.0, 8e-3, float(t1), 8000)
    assert abs(float(b.x0) - v1) <= 1e-9
    for t_ms in (4, 8, 16, 24, 32, 40, 44, 48, 52, 56, 60, 70):
        t = F(t_ms, 1000)
        eng = float(sol.evalua(t))
        if t <= t1:
            rk = _rk4(0.0, 8.0, 8e-3, float(t))
        else:
            rk = _rk4(v1, 4.0, 4e-3, float(t - t1))
        assert abs(eng - rk) <= 1e-9, (k, t_ms, eng, rk)


# Tabla impresa por los estudiantes (Vc en V, «Temps (µs)» en realidad ms), leída de las imágenes
TABLA_E = {8: "5.0569", 16: "6.917", 24: "7.601", 32: "7.853", 40: "7.946", 44: "5.71", 48: "4.541",
           52: "4.199", 56: "4.073", 60: "4.026", 70: "4"}
TABLA_F = {8: "5.0569", 16: "6.917", 20: "5.71", 28: "4.541", 40: "4.199", 56: "4.073", 76: "4.026", 85: "4"}


def _trunca(valor, impreso: str) -> bool:
    """Las tablas de los estudiantes están truncadas (5,05696 → 5,0569), no redondeadas."""
    d = len(impreso.split(".")[1]) if "." in impreso else 0
    return F(math.trunc(F(valor) * 10 ** d), 10 ** d) == F(impreso)


def _formula_estudiantes(t1_ms, t_ms):
    """Su fórmula: 8(1−e^(−t/8)) hasta t1 y 4 + (8 − 4)·e^(−(t−t1)/4) después (usa Vc(t1)=8)."""
    return 8 * (1 - math.exp(-t_ms / 8)) if t_ms <= t1_ms else 4 + 4 * math.exp(-(t_ms - t1_ms) / 4)


def test_treball_2_tablas_de_los_estudiantes():
    # e) t1 = 40 ms: la tabla sigue su fórmula salvo en t = 44 (5,71 frente a 5,4715)
    malas_e = [t for t, v in TABLA_E.items() if not _trunca(F(_formula_estudiantes(40, t)), v)]
    assert malas_e == [44]
    assert round(_formula_estudiantes(40, 44), 4) == 5.4715
    # f) t1 = 16 ms: salvo t ≤ 16, ninguna fila cuadra con la fórmula: son los valores de e) con
    #    los tiempos cambiados
    malas_f = [t for t, v in TABLA_F.items() if not _trunca(F(_formula_estudiantes(16, t)), v)]
    assert malas_f == [20, 28, 40, 56, 76]
    assert [TABLA_F[t] for t in (20, 28, 40, 56, 76)] == [TABLA_E[t] for t in (44, 48, 52, 56, 60)]
    # exacto con el motor (Vc(t1) real, no 8 V)
    ex = {}
    for k, tabla in ((5, TABLA_E), (2, TABLA_F)):
        t1 = F(8 * k, 1000)
        sol = solve_transitorio([Tramo(red(T2_T1), F(0), t1), Tramo(red(T2_T2), t1, None)],
                                "C1", EstadoInicial("valor", F(0)))
        ex[k] = {t: float(sol.evalua(F(t, 1000))) for t in tabla}
    # lo impreso en e) se aparta del exacto menos de 10 mV (usa 8 V en vez de 7,946 V en t1)
    assert all(abs(ex[5][t] - float(F(v))) < 0.01 for t, v in TABLA_E.items() if t != 44)
    DISCREPANCIAS["2e"] = ("tabla: Vc(44 ms) = 5,71 V; con su fórmula 4+4e⁻¹ = 5,4715 V; exacto "
                           f"{ex[5][44]:.4f} V")
    DISCREPANCIAS["2f"] = ("tabla: copia de las filas de e) con otros tiempos; exactos "
                           + ", ".join(f"{t} ms: {ex[2][t]:.4f} V" for t in (20, 28, 40, 56, 76)))
    assert abs(ex[2][20] - (4 + (ex[2][16] - 4) * math.exp(-1))) < 1e-9


def test_inventario():
    """5 trabajos: 4 transcritos y 1 FUERA con motivo."""
    transcritos = {"1", "2", "3", "4"}
    assert transcritos | set(FUERA) == {"1", "2", "3", "4", "5"}
    assert not transcritos & set(FUERA)
    assert set(LECTURAS) == transcritos
