# SPDX-License-Identifier: MIT
"""CI-15 3.ª pasada: Touchstone Y/Z/H/G — normalización por versión y conversión a S.

Oráculos independientes: **scikit-rf** (`z2s`, `y2s`, `h2s`, `g2s`, `s2z`, `s2y`…), implementación
ajena y en coma flotante; los **ejemplos 9, 10 y 11 de la especificación Touchstone 2.0** (IBIS
Open Forum), cuyos números salen del texto de la especificación; y los 19 ficheros medidos que trae
scikit-rf (S → Z/Y por `skrf` → fichero v1 → mi lector → `a_parametros_s` ≈ la S original).

Límites: la tolerancia es la de la doble precisión de `skrf` (1e-12 relativa); no hay ficheros
Y/Z/H/G reales de otras marcas, solo los de la especificación y los generados aquí; `H`/`G` solo
con 2 puertas (lo único que define la especificación); `R` real por puerta.
"""

from __future__ import annotations

import glob
import os
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuits import touchstone as T
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.math import DecimalComplex

np = pytest.importorskip("numpy")
skrf = pytest.importorskip("skrf")


def _c(z) -> DecimalComplex:
    return DecimalComplex(D(repr(float(z.real))), D(repr(float(z.imag))))


def _red(M, par, z0, normalizada=False):
    nf, n = M.shape[0], M.shape[1]
    return T.RedTouchstone(
        n, tuple(D(i + 1) * D(10) ** 6 for i in range(nf)),
        tuple(tuple(tuple(_c(x) for x in f) for f in m) for m in M),
        tuple(D(repr(float(z))) for z in z0), par, normalizada=normalizada)


def _num(red) -> np.ndarray:
    return np.array([[[complex(float(x.re), float(x.im)) for x in f] for f in m]
                     for m in red.matrices])


def _aleatoria(rng, nf, n):
    return rng.normal(size=(nf, n, n)) + 1j * rng.normal(size=(nf, n, n)) + 3 * np.eye(n)


FUNCIONES = {"Z": skrf.network.z2s, "Y": skrf.network.y2s,
             "H": skrf.network.h2s, "G": skrf.network.g2s}


# -- contra scikit-rf ---------------------------------------------------------------------------
@pytest.mark.parametrize("semilla", range(25))
@pytest.mark.parametrize("par,n", [("Z", 1), ("Y", 1), ("Z", 2), ("Y", 2), ("H", 2), ("G", 2),
                                   ("Z", 3), ("Y", 3), ("Z", 5), ("Y", 5)])
def test_a_parametros_s_coincide_con_scikit_rf(par, n, semilla):
    rng = np.random.default_rng(1000 * n + semilla)
    nf = 3
    M = _aleatoria(rng, nf, n)
    z0 = rng.choice([25.0, 50.0, 75.0, 100.0, 12.5], size=n)         # R distinta por puerta
    ref = FUNCIONES[par](M, np.tile(z0, (nf, 1)))
    got = _num(T.a_parametros_s(_red(M, par, z0)))
    assert np.abs(got - ref).max() < 1e-12 * max(1, np.abs(ref).max())


def test_el_resultado_es_una_s_con_las_mismas_frecuencias_y_referencias():
    rng = np.random.default_rng(3)
    red = _red(_aleatoria(rng, 4, 2), "Z", [50, 75])
    s = T.a_parametros_s(red)
    assert s.parametro == "S" and s.frecuencias == red.frecuencias and s.z0 == red.z0
    assert T.a_parametros_s(s) is s                       # una S se devuelve igual


# -- ejemplos de la especificación -----------------------------------------------------------------
EJEMPLO_9 = """!1-port Z-parameter file, multiple frequency points
# MHz Z MA R 75
!freq  magZ11 angZ11
100    0.99   -4
200    0.80   -22
300    0.707  -45
400    0.40   -62
500    0.01   -89
"""
EJEMPLO_10 = """!1-port Z-parameter file, multiple frequency points
[Version] 2.0
# MHz Z MA
[Number of Ports] 1
[Number of Frequencies] 5
[Reference] 20.0
[Network Data]
!freq  magZ11 angZ11
100    74.25   -4
200    60      -22
300    53.025  -45
400    30      -62
500    0.75    -89
[End]
"""


def test_ejemplos_9_y_10_de_la_especificacion_son_la_misma_red():
    v1 = T.lee_touchstone(EJEMPLO_9, puertos=1)
    v2 = T.lee_touchstone(EJEMPLO_10)
    assert v1.normalizada and not v2.normalizada
    real = T.cambia_normalizacion(v1, False)
    for a, b in zip(real.matrices, v2.matrices):
        d = a[0][0] - b[0][0]
        assert d.modulus() < D("1e-20")                    # 0,99·75 = 74,25 … con el ángulo
    # y las dos versiones, vistas como S respecto a su propia R, **no** son la misma S (R=75 vs 20),
    # pero sí lo son si se refieren a la misma R
    s1 = T.a_parametros_s(v1)
    s2 = T.a_parametros_s(T.RedTouchstone(1, v2.frecuencias, v2.matrices, (D(75),), "Z",
                                          normalizada=False))
    for a, b in zip(s1.matrices, s2.matrices):
        assert (a[0][0] - b[0][0]).modulus() < D("1e-20")


def test_ejemplo_11_h_de_dos_puertas_se_normaliza_a_1_ohm():
    red = T.lee_touchstone("# kHz H MA R 1\n2 .95 -26 3.57 157 .04 76 .66 -14\n", puertos=2)
    assert red.parametro == "H" and red.normalizada
    # R = 1 Ω: normalizado y real coinciden
    real = T.cambia_normalizacion(red, False)
    assert all((a - b).modulus() == 0 for a, b in zip(real.matrices[0][0], red.matrices[0][0]))
    s = T.a_parametros_s(red)
    M = _num(red)
    ref = skrf.network.h2s(M, np.ones((1, 2)))
    assert np.abs(_num(s) - ref).max() < 1e-12


# -- normalización v1 ↔ v2 ---------------------------------------------------------------------------
@pytest.mark.parametrize("par,n", [("Z", 2), ("Y", 2), ("H", 2), ("G", 2), ("Z", 4), ("Y", 3)])
@pytest.mark.parametrize("version", [1, 2])
def test_escribir_en_cualquier_version_conserva_el_significado(par, n, version):
    rng = np.random.default_rng(n + 7)
    red = _red(_aleatoria(rng, 3, n), par, [50.0] * n, normalizada=False)
    texto = T.escribe_touchstone(red, version=version)
    leida = T.lee_touchstone(texto, puertos=n)
    assert leida.normalizada == (version == 1)
    real = T.cambia_normalizacion(leida, False)
    for a, b in zip(real.matrices, red.matrices):
        for fa, fb in zip(a, b):
            for x, y in zip(fa, fb):
                assert (x - y).modulus() < D("1e-15") * max(D(1), y.modulus())


def test_defecto_previo_un_z_de_la_v2_ya_no_se_reescribe_como_v1_sin_convertir():
    """Antes: `canonico` escribía v1 (uniforme) los mismos números de un Z v2: pasaban a leerse
    como «normalizados por R» y el significado cambiaba por un factor R."""
    v2 = T.lee_touchstone(EJEMPLO_10)
    canon = T.lee_touchstone(v2.canonico(), puertos=1)
    real = T.cambia_normalizacion(canon, False)
    assert (real.matrices[0][0][0] - v2.matrices[0][0][0]).modulus() < D("1e-20")
    # y la huella no depende de con qué versión llegó la misma red
    v1 = T.lee_touchstone(EJEMPLO_9, puertos=1)
    v2_igual = T.RedTouchstone(1, v2.frecuencias, T.cambia_normalizacion(v1, False).matrices,
                               (D(75),), "Z", normalizada=False)
    assert v1.digest() == v2_igual.digest()


def test_el_ruido_tambien_cambia_de_convencion_con_la_version():
    s = T.lee_touchstone("# GHz S RI R 50\n1 0.1 0 2 0 0.05 0 0.3 0\n2 0.1 0 2 0 0.05 0 0.3 0\n"
                         "1 1.5 0.4 30 0.2\n", puertos=2)
    assert s.ruido and s.ruido[0][4] == D("0.2")
    v2 = T.escribe_touchstone(s, version=2)
    assert "[Noise Data]" in v2
    leida = T.lee_touchstone(v2)
    assert leida.ruido[0][4] == D("10")                    # 0,2 · 50 Ω
    v1 = T.lee_touchstone(T.escribe_touchstone(leida, version=1), puertos=2)
    assert v1.ruido[0][4] == D("0.2")


def test_cambia_normalizacion_idempotente_y_rechaza_r_distintas():
    rng = np.random.default_rng(1)
    red = _red(_aleatoria(rng, 2, 2), "Z", [50, 50], normalizada=False)
    assert T.cambia_normalizacion(red, False) is red
    norm = T.cambia_normalizacion(red, True)
    assert norm.normalizada and T.cambia_normalizacion(norm, True) is norm
    back = T.cambia_normalizacion(norm, False)
    assert max((a - b).modulus() for ma, mb in zip(back.matrices, red.matrices)
               for fa, fb in zip(ma, mb) for a, b in zip(fa, fb)) < D("1e-25")
    mixta = _red(_aleatoria(rng, 2, 2), "Z", [50, 75], normalizada=False)
    with pytest.raises(EntradaInvalida, match="R por puerta"):
        T.cambia_normalizacion(mixta, True)
    with pytest.raises(EntradaInvalida, match="R por puerta|una sola R"):
        T.escribe_touchstone(mixta, version=1)


def test_s_sin_ruido_solo_cambia_la_marca():
    rng = np.random.default_rng(2)
    s = _red(_aleatoria(rng, 2, 2), "S", [50, 50], normalizada=True)
    t = T.cambia_normalizacion(s, False)
    assert t.matrices == s.matrices and not t.normalizada


# -- singularidades y errores ------------------------------------------------------------------------
def test_conversiones_singulares_se_rechazan_con_entrada_invalida():
    z = DecimalComplex
    # Z = −Z0 ⇒ (z̃ + I) singular
    singular = T.RedTouchstone(1, (D(1),), (((z(D(-50), D(0)),),),), (D(50),), "Z", normalizada=False)
    with pytest.raises(EntradaInvalida, match="singular"):
        T.a_parametros_s(singular)
    # Y = +1/Z0 con signo contrario: (I + ỹ) singular cuando ỹ = −1
    y = T.RedTouchstone(1, (D(1),), (((z(D("-0.02"), D(0)),),),), (D(50),), "Y", normalizada=False)
    with pytest.raises(EntradaInvalida, match="singular"):
        T.a_parametros_s(y)
    cero = z(D(0), D(0))
    h = T.RedTouchstone(2, (D(1),), (((z(D(1), D(0)), cero), (cero, cero)),), (D(50), D(50)), "H",
                        normalizada=False)
    with pytest.raises(EntradaInvalida, match="H22"):
        T.a_parametros_s(h)
    g = T.RedTouchstone(2, (D(1),), (((cero, cero), (cero, cero)),), (D(50), D(50)), "G",
                        normalizada=False)
    with pytest.raises(EntradaInvalida, match="singular"):
        T.a_parametros_s(g)


def test_h_y_g_de_tres_puertas_no_existen():
    z = DecimalComplex(D(1), D(0))
    for p in ("H", "G"):
        with pytest.raises(EntradaInvalida):
            T.RedTouchstone(3, (D(1),), ((((z,) * 3,) * 3),), (D(50),) * 3, p)


# -- ficheros medidos: S → Z/Y/H/G (skrf) → fichero v1 → mi lector → S -------------------------------------
FICHEROS = sorted(glob.glob(os.path.join(os.path.dirname(skrf.__file__), "**", "*.s[0-9]p"),
                            recursive=True))


def test_hay_19_ficheros_medidos():
    assert len(FICHEROS) == 19


@pytest.mark.parametrize("ruta", FICHEROS, ids=[os.path.basename(f) for f in FICHEROS])
@pytest.mark.parametrize("par", ["Z", "Y", "H", "G"])
def test_ida_y_vuelta_s_a_otro_parametro_y_de_vuelta(ruta, par):
    net = skrf.Network(ruta)
    n = net.nports
    if par in ("H", "G") and n != 2:
        pytest.skip("H y G solo con 2 puertas")
    if n > 5:
        pytest.skip("tamaño")
    z0 = float(np.real(net.z0[0, 0]))
    if not np.allclose(net.z0, z0):
        pytest.skip("R distinta por puerta")
    S = net.s
    conv = {"Z": skrf.network.s2z, "Y": skrf.network.s2y, "H": skrf.network.s2h,
            "G": skrf.network.s2g}[par]
    with np.errstate(all="ignore"):
        X = conv(S, net.z0)
    if not np.isfinite(X).all() or np.abs(X).max() > 1e8:
        pytest.skip("la red es singular en ese parámetro (referencia ideal)")
    # normalizado a R (v1): se escribe en un fichero real y se lee con mi lector
    fac = {"Z": 1 / z0, "Y": z0}.get(par)
    if par in ("H", "G"):
        f = np.array([[1 / z0, 1], [1, z0]]) if par == "H" else np.array([[z0, 1], [1, 1 / z0]])
        Xn = X * f
    else:
        Xn = X * fac
    red = T.RedTouchstone(
        n, tuple(D(repr(float(x))) for x in net.f),
        tuple(tuple(tuple(_c(x) for x in fila) for fila in m) for m in Xn),
        (D(repr(z0)),) * n, par, normalizada=True)
    leida = T.lee_touchstone(T.escribe_touchstone(red, unidad="Hz", formato="RI"), puertos=n)
    assert leida.parametro == par and leida.normalizada
    s = _num(T.a_parametros_s(leida))
    escala = max(1.0, np.abs(S).max())
    # la condición de la conversión limita la precisión de skrf; la comparación es relativa a ella
    tol = 1e-9 * escala * max(1.0, np.abs(X).max() / max(1e-300, np.abs(S).max()))
    assert np.abs(s - S).max() < min(tol, 1e-3)


# -- mutación dirigida a mano (se ejecuta en el script de la pasada; aquí, sus contraejemplos) ---------------
def test_ningun_factor_de_normalizacion_es_decorativo():
    """Con R ≠ 1, cada elemento de cada parámetro cambia de valor al (des)normalizar."""
    r = D(50)
    uno = DecimalComplex(D(1), D(0))
    for par, esperado in {"Z": ((50, 50), (50, 50)), "Y": ((D("0.02"),) * 2,) * 2,
                          "H": ((50, 1), (1, D("0.02"))), "G": ((D("0.02"), 1), (1, 50))}.items():
        red = T.RedTouchstone(2, (D(1),), (((uno, uno), (uno, uno)),), (r, r), par, normalizada=True)
        real = T.cambia_normalizacion(red, False).matrices[0]
        for i in range(2):
            for j in range(2):
                assert real[i][j].re == D(esperado[i][j]) and real[i][j].im == 0, (par, i, j)
