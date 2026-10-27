# SPDX-License-Identifier: MIT
"""CI-9 ola 38: lo que la ola 33 dejó sin probar en semiconductores.

- **Movilidad de Ge y GaAs**: transcripción de las leyes publicadas con
  mpmath desde las constantes citadas; un punto de anclaje independiente (un
  trabajo que cita a Sotoodeh da ≈ 340 cm²/V·s para huecos de GaAs con
  2·10¹⁶ cm⁻³); la dispersión entre dos ajustes publicados de los electrones
  de GaAs (Sotoodeh 2000 frente a Hilsum 1974) medida, no escondida; y µ_p(N)
  del Ge (Bradley 2020, forma de Philips) en la gate CI9-43.
- **Fermi-Dirac**: `F_{1/2}(η) = −Li_{3/2}(−e^η)` (mpmath `polylog`) para los
  dos caminos del dominio, y la neutralidad degenerada resuelta con
  `mpmath.findroot` sobre el polylog.
- **Diamante de índice alto**: conteo geométrico por disco (independiente del
  conteo exacto del dominio y de su fórmula de subredes).
- **C–V con ruido**: pendientes frente a `numpy.polyfit` y calibración de
  `σ_N` por Monte Carlo (la cobertura del intervalo t de Student al 95 %).
"""

from __future__ import annotations

import random
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits import dispositivos_ext as dx
from academic_core.domain.engineering.circuits import fisica_semiconductores as fs
from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida,
    con_precision,
)
from academic_core.domain.engineering.circuits.semiconductores import calc_cv_perfil

mp = pytest.importorskip("mpmath")
np = pytest.importorskip("numpy")
stats = pytest.importorskip("scipy.stats")


def _d(x) -> Decimal:
    return Decimal(mp.nstr(x, 50))


# ---------------------------------------------------------------------------
# Movilidad
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("n", ["0", "1e14", "1e16", "2e16", "1e18", "1e20"])
def test_movilidad_gaas_sotoodeh_transcrita(n):
    mp.mp.dps = 50
    nn = mp.mpf(n)

    def ct(mn, mx, nref, a):
        mn, mx = mp.mpf(mn), mp.mpf(mx)
        return mn + (mx - mn) / (1 + (nn / mp.mpf(nref)) ** mp.mpf(a))
    ref_n = ct(500, 9400, "6.0e16", "0.394")
    ref_p = ct(20, "491.5", "1.48e17", "0.38")
    assert abs(dx.movilidad("GaAs", "n", n)[0] / _d(ref_n) - 1) < Decimal("1e-40")
    assert abs(dx.movilidad("GaAs", "p", n)[0] / _d(ref_p) - 1) < Decimal("1e-40")


def test_movilidad_gaas_huecos_anclaje_independiente():
    # Un trabajo posterior que usa el modelo de Sotoodeh da ≈ 340 cm²/V·s
    # para huecos con 2·10¹⁶ cm⁻³: la fila transcrita lo reproduce (±1 %).
    mu = dx.movilidad("GaAs", "p", "2e16")[0]
    assert abs(mu / 340 - 1) < Decimal("0.01")


def test_dispersion_entre_ajustes_publicados_de_gaas():
    # Sotoodeh (2000, deriva) frente a Hilsum (1974, Hall, vía Ioffe) en los
    # electrones de GaAs: difieren hasta un 32 % en 1e14–1e18 cm⁻³. Es la
    # incertidumbre del modelo empírico, que el resultado declara.
    razones = []
    for n in ("1e14", "1e15", "1e16", "1e17", "1e18"):
        s = dx.movilidad("GaAs", "n", n)[0]
        h = Decimal(9400) / (1 + Decimal(n) / Decimal("1e17")).sqrt()
        razones.append(s / h)
    assert min(razones) > Decimal("0.65") and max(razones) < Decimal("1.0")


@pytest.mark.parametrize("n", ["0", "1e15", "1e17", "1e19"])
def test_movilidad_ge_hilsum_transcrita(n):
    mp.mp.dps = 50
    ref = 3900 / mp.sqrt(1 + mp.mpf(n) / mp.mpf("1e17"))
    mu, modelo, fuente = dx.movilidad("Ge", "n", n)
    assert modelo == "hilsum" and "Hilsum" in fuente
    assert abs(mu / _d(ref) - 1) < Decimal("1e-40")
    assert mu <= 3900


def _philips_ge_huecos(n):
    # Bradley (tesis Newcastle 2020), ec. 3.52–3.55 y tabla 3.2, a 300 K, en
    # su forma original: 1/µ = 1/µ_L + 1/µ_A, sin pasar por Caughey–Thomas.
    mx, mn, a, nref = mp.mpf(2100), mp.mpf(100), mp.mpf("0.55"), mp.mpf("4e17")
    if n == 0:
        return mx
    mu_n = mx ** 2 / (mx - mn)
    mu_c = mx * mn / (mx - mn)
    mu_a = mu_n * (nref / n) ** a + mu_c          # N_sc = N_sc,eff = n + p = N
    return 1 / (1 / mx + 1 / mu_a)


@pytest.mark.parametrize("n", ["0", "1e13", "1e15", "4e17", "1e19", "1e21"])
def test_movilidad_ge_huecos_philips_transcrita(n):
    mp.mp.dps = 50
    mu, modelo, fuente = dx.movilidad("Ge", "p", n)
    assert modelo == "ct" and "Bradley" in fuente
    assert abs(mu / _d(_philips_ge_huecos(mp.mpf(n))) - 1) < Decimal("1e-40")
    assert 100 < mu <= 2100


def test_ge_huecos_frente_a_la_deriva_medida():
    # Límite de red de la ley (2100) frente a la deriva de Prince 1953 que
    # cita Ioffe (1900 ± 50): un 10,5 % por encima; es la dispersión del
    # ajuste, que se declara, no se corrige.
    mu0 = dx.movilidad("Ge", "p", "0")[0]
    assert Decimal("1.09") < mu0 / 1900 < Decimal("1.11")


def test_barra_ge_p_contra_la_formula():
    mp.mp.dps = 50
    r = dx.calc_resistencia_barra("1e16 cm-3", "p", "100 um", "10 um", "1 um",
                                  material="Ge")
    assert r.sello.ok, r.sello.detalle
    p = mp.mpf("1e16") * 1e6
    ni = mp.mpf(str(fs.MATERIALES["Ge"].ni)) * 1e6
    p = p / 2 + mp.sqrt(p * p / 4 + ni * ni)
    n = ni * ni / p
    mu_p = _philips_ge_huecos(mp.mpf("1e16")) * mp.mpf("1e-4")
    mu_e = 3900 / mp.sqrt(1 + mp.mpf("1e16") / mp.mpf("1e17")) * mp.mpf("1e-4")
    rho = 1 / (mp.mpf("1.602176634e-19") * (p * mu_p + n * mu_e))
    ref = rho * mp.mpf("100e-6") / (mp.mpf("10e-6") * mp.mpf("1e-6"))
    assert abs(r.valor["R"] / _d(ref) - 1) < Decimal("1e-15")
    assert any("Hilsum" in a for a in r.valor["avisos"])     # fuentes mezcladas


def test_barra_ge_n_ya_no_depende_de_la_cota():
    # Antes, con 1e16 y µ_p solo acotada, no se sellaba.
    r = dx.calc_resistencia_barra("1e16 cm-3", "n", "100 um", "10 um", "1 um",
                                  material="Ge")
    assert r.sello.ok, r.sello.detalle
    lo, hi = r.valor["R_intervalo"]
    assert lo <= r.valor["R"] <= hi


def test_barra_gaas_contra_la_formula():
    mp.mp.dps = 50
    r = dx.calc_resistencia_barra("1e17 cm-3", "n", "100 um", "10 um", "1 um",
                                  material="GaAs")
    assert r.sello.ok, r.sello.detalle
    n = mp.mpf("1e17") * 1e6
    mu = (500 + (9400 - 500) / (1 + (mp.mpf("1e17") / mp.mpf("6e16")) ** mp.mpf("0.394"))) * mp.mpf("1e-4")
    rho = 1 / (mp.mpf("1.602176634e-19") * n * mu)
    ref = rho * mp.mpf("100e-6") / (mp.mpf("10e-6") * mp.mpf("1e-6"))
    assert abs(r.valor["R"] / _d(ref) - 1) < Decimal("1e-15")


def test_silicio_no_cambia():
    a = dx.calc_resistencia_barra("1e16 cm-3", "n", "100 um", "10 um", "1 um")
    b = dx.calc_resistencia_barra("1e16 cm-3", "n", "100 um", "10 um", "1 um",
                                  material="Si")
    assert a.valor["R"] == b.valor["R"] and a.sello.ok


# ---------------------------------------------------------------------------
# Fermi-Dirac
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("eta", ["-80", "-10", "-1", "-0.3", "0", "1e-6", "0.5",
                                 "2", "7", "25", "80", "200"])
def test_fd_contra_polylog(eta):
    mp.mp.dps = 60
    ref = _d(mp.re(-mp.polylog(mp.mpf("1.5"), -mp.e ** mp.mpf(eta))))
    principal, segundo = fs.fermi_dirac_medio(eta)
    assert abs(principal / ref - 1) < Decimal("1e-24")
    assert abs(segundo / ref - 1) < Decimal("1e-18")


def _ef_mpmath(mat, nd, na):
    mp.mp.dps = 50
    m = fs.MATERIALES[mat]
    kt = mp.mpf("1.380649e-23") * 300 / mp.mpf("1.602176634e-19")
    nc, nv, eg = mp.mpf(str(m.nc)), mp.mpf(str(m.nv)), mp.mpf(str(m.eg))
    nd, na = mp.mpf(nd), mp.mpf(na)

    def f12(x):
        return mp.re(-mp.polylog(mp.mpf("1.5"), -mp.e ** x))

    def carga(ef):
        return nv * f12(-ef / kt) + nd - nc * f12((ef - eg) / kt) - na
    lo, hi = -2 * eg, 3 * eg
    for _ in range(200):
        mid = (lo + hi) / 2
        if carga(mid) > 0:
            lo = mid
        else:
            hi = mid
    ef = mp.findroot(carga, (lo + hi) / 2)
    return ef, nc * f12((ef - eg) / kt)


@pytest.mark.parametrize("mat,nd,na", [("GaAs", "1e18", "0"), ("GaAs", "5e17", "0"),
                                       ("Si", "0", "1e20"), ("Ge", "1e19", "0"),
                                       ("Si", "1e16", "0")])
def test_neutralidad_fd_contra_mpmath(mat, nd, na):
    r = fs.calc_portadores_fd(mat, "300 K", f"{nd} cm-3", f"{na} cm-3")
    assert r.sello.ok, r.sello.detalle
    ef, n = _ef_mpmath(mat, nd, na)
    assert abs(r.valor["EF_EV"] - _d(ef)) < Decimal("1e-20")
    assert abs(r.valor["n_cm3"] / _d(n) - 1) < Decimal("1e-15")


def test_degenerado_frente_a_boltzmann():
    gaas = fs.calc_portadores_fd("GaAs", "300 K", "1e18 cm-3")
    si = fs.calc_portadores_fd("Si", "300 K", "1e16 cm-3")
    # GaAs 1e18 (Nc = 4,7e17): E_F dentro de la banda; Boltzmann lo pone
    # 19 meV más abajo. Si 1e16 (η ≈ −7,9): F ≈ e^η(1 − e^η/2^{3/2}), así que
    # Boltzmann yerra en kT·e^η/2√2 ≈ 3 µeV (primer orden de la serie).
    assert gaas.valor["degenerado"] and gaas.valor["EC_EF"] < 0
    assert gaas.valor["error_boltzmann_eV"] > Decimal("0.01")
    kt = si.valor["kT"]
    eta = -si.valor["EC_EF"] / kt
    esperado = kt * eta.exp() / (2 * Decimal(2).sqrt())
    assert abs(si.valor["error_boltzmann_eV"] / esperado - 1) < Decimal("0.01")


def test_fd_entradas_invalidas():
    with pytest.raises(EntradaInvalida):
        fs.fermi_dirac_medio("500")
    with pytest.raises(EntradaInvalida):
        fs.calc_portadores_fd("GaAs", "300 K", "-1 cm-3")


# ---------------------------------------------------------------------------
# Diamante de índice alto
# ---------------------------------------------------------------------------

def _disco_diamante(hkl, radio):
    from fractions import Fraction as F
    fcc = [(0, 0, 0), (F(1, 2), F(1, 2), 0), (F(1, 2), 0, F(1, 2)), (0, F(1, 2), F(1, 2))]
    base = fcc + [tuple(c + F(1, 4) for c in p) for p in fcc]
    h, k, l = hkl
    cuenta = 0
    lim = int(radio) + 2
    for i in range(-lim, lim + 1):
        for j in range(-lim, lim + 1):
            for m in range(-lim, lim + 1):
                for b in base:
                    x, y, z = b[0] + i, b[1] + j, b[2] + m
                    if h * x + k * y + l * z == 0 and x * x + y * y + z * z <= radio * radio:
                        cuenta += 1
    return cuenta / (mp.pi * radio * radio)


@pytest.mark.parametrize("hkl", [(2, 1, 0), (2, 1, 1), (3, 1, 1), (3, 2, 1),
                                 (3, 3, 1), (1, -1, 1)])
def test_diamante_alto_indice_contra_el_disco(hkl):
    r = fs.calc_cristal("diamante", *hkl, a="1 nm")
    assert r.sello.ok, r.sello.detalle
    estimado = _disco_diamante(hkl, 10)
    assert abs(r.valor["densidad_superficial"] * Decimal("1e-18") / _d(estimado) - 1) < Decimal("0.03")


def test_diamante_coplanaridad_de_subredes():
    # (211): (h+k+l)/4 = 1 es múltiplo del paso ½ → las dos subredes en el
    # plano del origen; (210): 3/4 no lo es. Con el disco: (211) tiene el
    # doble que la fcc sola en el mismo plano.
    with con_precision():
        d211 = fs.calc_cristal("diamante", 2, 1, 1, a="1 nm").valor["densidad_superficial"]
        f211 = fs.calc_cristal("fcc", 2, 1, 1, a="1 nm").valor["densidad_superficial"]
        d210 = fs.calc_cristal("diamante", 2, 1, 0, a="1 nm").valor["densidad_superficial"]
        f210 = fs.calc_cristal("fcc", 2, 1, 0, a="1 nm").valor["densidad_superficial"]
    assert abs(d211 / f211 - 2) < Decimal("1e-30")
    assert abs(d210 / f210 - 1) < Decimal("1e-30")


# ---------------------------------------------------------------------------
# C–V con ruido
# ---------------------------------------------------------------------------

Q = 1.602176634e-19
EPS = 11.7 * 8.8541878128e-12
A = 1e-7                                   # m²
VBI = 0.8


def _tabla(n_de_w, ruido, rng, vs):
    """C(V) de una unión unilateral con dopaje N(W) dado, más ruido relativo."""
    filas = []
    for v in vs:
        # W de la integral de Poisson: V + Vbi = (q/ε)∫ x N(x) dx (perfil
        # arbitrario), resuelta por bisección sobre W.
        lo, hi = 1e-9, 1e-4
        for _ in range(200):
            w = (lo + hi) / 2
            xs = np.linspace(0, w, 400)
            pot = Q / EPS * np.trapezoid(xs * n_de_w(xs), xs)
            if pot < v + VBI:
                lo = w
            else:
                hi = w
        c = EPS * A / w * (1 + rng.gauss(0, ruido))
        filas.append((f"{v!r} V", f"{c!r} F"))
    return filas


def test_pendientes_contra_numpy_polyfit():
    rng = random.Random(7)
    vs = [0.2 * i for i in range(1, 31)]
    tabla = _tabla(lambda x: np.full_like(x, 1e22), 1e-3, rng, vs)
    r = calc_cv_perfil(tabla, "1e-7 m2", ventana=7)
    assert r.sello.ok, r.sello.detalle
    v = np.array([float(Decimal(f.split()[0])) for f, _c in tabla])
    c = np.array([float(Decimal(cc.split()[0])) for _f, cc in tabla])
    y = 1 / c ** 2
    for i, p in enumerate(r.valor["perfil"]):
        b = np.polyfit(v[i:i + 7], y[i:i + 7], 1)[0]
        assert abs(float(p["pendiente"]) / b - 1) < 1e-9


def test_sigma_n_esta_calibrada_monte_carlo():
    # Perfil uniforme N = 1e22 m⁻³, ruido relativo 1e-3 en C, ventana de 7:
    # el intervalo N ± t(0,975; 5)·σ_N tiene que cubrir el valor verdadero en
    # ~95 % de las ventanas (se acepta 91–99 %: 200 réplicas × 24 ventanas,
    # correlacionadas entre vecinas).
    t = stats.t.ppf(0.975, 5)
    vs = [0.2 * i for i in range(1, 31)]
    dentro = total = 0
    for semilla in range(200):
        rng = random.Random(semilla)
        tabla = _tabla(lambda x: np.full_like(x, 1e22), 1e-3, rng, vs)
        r = calc_cv_perfil(tabla, "1e-7 m2", ventana=7)
        for n, s in zip(r.valor["N"], r.valor["sigma_N"]):
            total += 1
            dentro += abs(float(n) - 1e22) <= t * float(s)
    cobertura = dentro / total
    assert 0.91 < cobertura < 0.99, cobertura


def test_perfil_gradual_se_sigue_dentro_de_su_incertidumbre():
    # N(x) = 1e22·(1 + x/0,5 µm): el perfil extraído sigue al verdadero en
    # su W con error < 4·σ_N en todos los puntos (ruido 2e-4).
    rng = random.Random(3)
    perfil = lambda x: 1e22 * (1 + x / 0.5e-6)  # noqa: E731
    vs = [0.25 * i for i in range(1, 41)]
    r = calc_cv_perfil(_tabla(perfil, 2e-4, rng, vs), "1e-7 m2", ventana=5)
    assert r.sello.ok
    for n, s, w in zip(r.valor["N"], r.valor["sigma_N"], r.valor["W"]):
        verdadero = perfil(float(w))
        # El sesgo de la recta local en un perfil curvo es de segundo orden.
        assert abs(float(n) - verdadero) < 4 * float(s) + 0.01 * verdadero


def test_cv_perfil_entradas_invalidas():
    with pytest.raises(EntradaInvalida):
        calc_cv_perfil([("1 V", "1 pF")] * 3, "1e-7 m2", ventana=3)
    with pytest.raises(EntradaInvalida):
        calc_cv_perfil([(f"{i} V", "1 pF") for i in range(5)], "1e-7 m2", ventana=7)
    with pytest.raises(EntradaInvalida):
        calc_cv_perfil([("1 V", "1 pF")] * 5, "1e-7 m2", ventana=4)
