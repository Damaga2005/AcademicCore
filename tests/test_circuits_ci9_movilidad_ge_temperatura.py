# SPDX-License-Identifier: MIT
"""µp(N, T) del Ge entre 20 y 300 K (gate CI9-45).

Fuente: L. J. Bradley, tesis (Newcastle, 2020), ecs. (3.52)–(3.55) y tabla
3.2 (huecos: µ_máx 2100, µ_mín 100 cm²/V·s, θ 2, α 0,55, N_ref 4·10¹⁷ cm⁻³),
válido «from room temperature down to 20 K». Contrastes:

1. **Transcripción**: las ecuaciones escritas aquí en mpmath desde la tesis,
   sin pasar por el dominio.
2. **300 K**: igual a la µ(N) de 300 K que ya había (Caughey–Thomas).
3. **Forma experimental**: Morin (Phys. Rev. 93, 62, 1954) mide T^−2,33 para
   huecos en Ge poco dopado entre 100 y 300 K (citado en arXiv:1908.08246).
   El modelo (θ = 2) da ~T^−2: la razón µ(100)/µ(300) queda un 32 % por
   debajo de la de Morin. Se declara, no se corrige.
4. **La figura 3.8(b) de la propia tesis** (curvas del modelo digitalizadas
   por color de píxel, 300 ppp): la transcripción difiere entre −25 % y
   +37 %. La curva de 1,2·10¹³ pasa de 2100 a 290 K, así que la figura no se
   hizo con la tabla 3.2 tal como está impresa. Se declara; la prueba solo
   fija que la dispersión no crece.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits import dispositivos_ext as dx
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida

mp = pytest.importorskip("mpmath")


def _bradley(n, t):
    """Ecs. (3.52)–(3.55) de la tesis, mayoritario sin compensar: N_sc = N_sc,eff = n + p = N."""
    mx, mn, theta, a, nref = mp.mpf(2100), mp.mpf(100), mp.mpf(2), mp.mpf("0.55"), mp.mpf("4e17")
    mu_l = mx * (t / 300) ** (-theta)                       # (3.53)
    if n == 0:
        return mu_l
    mu_n = mx ** 2 / (mx - mn) * (t / 300) ** (3 * a - mp.mpf("1.5"))   # (3.55a)
    mu_c = mx * mn / (mx - mn) * (300 / t) ** mp.mpf("0.5")             # (3.55b)
    mu_a = mu_n * (n / n) * (nref / n) ** a + mu_c * (n / n)            # (3.54)
    return 1 / (1 / mu_l + 1 / mu_a)                                    # (3.52)


@pytest.mark.parametrize("t", ["20", "30", "50", "77", "100", "150", "200", "250", "299.5"])
@pytest.mark.parametrize("n", ["0", "1e13", "3e15", "1.6e16", "4e17", "1e19"])
def test_transcripcion_frente_a_mpmath(n, t):
    mp.mp.dps = 60
    mu, modelo, fuente = dx.movilidad("Ge", "p", n, t, ionizada=True)
    assert modelo == "philips" and "3.52" in fuente
    ref = _bradley(mp.mpf(n), mp.mpf(t))
    assert abs(mu / Decimal(mp.nstr(ref, 55)) - 1) < Decimal("1e-40")


@pytest.mark.parametrize("n", ["0", "1e13", "1e16", "4e17", "1e21"])
def test_a_300_k_es_la_ley_de_300_k(n):
    # con temperatura se usa Philips también a 300 K; para huecos es la ley de la tabla
    a, modelo, _f = dx.movilidad("Ge", "p", n, "300")
    assert modelo == "philips"
    assert abs(a / dx.movilidad("Ge", "p", n)[0] - 1) < Decimal("1e-40")


@pytest.mark.parametrize("material, portador, t", [
    ("Ge", "p", "19.99"), ("Ge", "p", "300.01"), ("Ge", "p", "4"), ("Ge", "n", "301"),
    ("Si", "p", "77"), ("GaAs", "n", "200"),
])
def test_falla_cerrado_fuera_del_modelo(material, portador, t):
    with pytest.raises(EntradaInvalida):
        dx.movilidad(material, portador, "1e16", t)


def test_tendencias():
    ts = [Decimal(x) for x in ("20", "50", "100", "200", "300")]
    ns = ["1e13", "1e15", "1e16", "1e17", "1e18"]
    for t in ts:
        mus = [dx.movilidad("Ge", "p", n, t, ionizada=True)[0] for n in ns]
        assert all(a > b for a, b in zip(mus, mus[1:]))      # cae con N
    # «la dependencia en T se reduce al subir el dopaje» (tesis, §3.4.3)
    razon = {n: dx.movilidad("Ge", "p", n, "50", ionizada=True)[0] / dx.movilidad("Ge", "p", n, "300")[0]
             for n in ns}
    assert all(razon[a] > razon[b] for a, b in zip(ns, ns[1:]))


def test_forma_frente_a_morin():
    # Exponente efectivo en 100–300 K con dopaje bajo: θ = 2 frente a 2,33.
    mu100 = dx.movilidad("Ge", "p", "1e13", "100", ionizada=True)[0]
    mu300 = dx.movilidad("Ge", "p", "1e13", "300")[0]
    exponente = float((mu100 / mu300).ln()) / float(Decimal(3).ln())
    assert 1.95 < exponente < 2.05
    dispersion = float(mu100 / mu300) / 3 ** 2.33 - 1
    assert -0.34 < dispersion < -0.30, dispersion       # −32 %, declarada en el gate


# Curvas del modelo en la fig. 3.8(b) de la tesis, digitalizadas (mediana de
# los píxeles del color de cada curva en ±6 columnas; 1 px ≈ 1 % en µ; en
# algunas columnas entran también los marcadores experimentales).
_FIGURA = {
    "1.2e13": [(20, 217771), (30, 137404), (40, 94624), (50, 65766), (77, 31046),
               (100, 19320), (150, 9120), (200, 5346), (250, 3499), (290, 2655)],
    "3.0e15": [(20, 24660), (30, 23442), (40, 21478), (50, 19953), (77, 14388),
               (100, 11535), (150, 6950), (200, 4508), (250, 3133), (290, 2805)],
    "1.6e16": [(20, 6855), (30, 7211), (40, 6982), (50, 6577), (77, 5888),
               (100, 5297), (150, 4055), (200, 3076), (250, 2377), (290, 1941)],
}


def test_dispersion_frente_a_la_figura_de_la_tesis():
    errores = [float(dx.movilidad("Ge", "p", n, t, ionizada=True)[0]) / mu - 1
               for n, puntos in _FIGURA.items() for t, mu in puntos]
    assert max(errores) < 0.40 and min(errores) > -0.30, (min(errores), max(errores))
    # la figura pasa de µ_máx a 290 K con dopaje bajo: no es la tabla 3.2 impresa
    assert _FIGURA["1.2e13"][-1][1] > 2100


# Fracción ionizada de la fig. 3.1(b) de la tesis (huecos, digitalizada; la
# meseta de 190 K como referencia): justifica GE_P_T_IONIZACION = 150 K.
_IONIZADA = {"2.4e16": {30: 0.328, 100: 0.884, 150: 0.970},
             "9.0e15": {30: 0.271, 100: 0.919, 150: 0.985}}


def test_por_debajo_de_150_k_exige_la_concentracion_ionizada():
    assert dx.GE_P_T_IONIZACION == 150
    assert all(f[150] >= 0.97 and f[100] < 0.95 for f in _IONIZADA.values())
    for t in ("20", "100", "149.9"):
        with pytest.raises(EntradaInvalida, match="ionizada"):
            dx.movilidad("Ge", "p", "1e16", t)
        dx.movilidad("Ge", "p", "1e16", t, ionizada=True)
    dx.movilidad("Ge", "p", "0", "20")                    # sin impurezas no hace falta
    dx.movilidad("Ge", "p", "1e16", "150")                 # ≥ 150 K: error de ionización ≤ 3 %
    # pasar la total en vez de la ionizada a 100 K (2,4·10¹⁶): µ un 4,6 % baja
    total = dx.movilidad("Ge", "p", "2.4e16", "100", ionizada=True)[0]
    ionizada = dx.movilidad("Ge", "p", str(0.884 * 2.4e16), "100", ionizada=True)[0]
    assert Decimal("1.02") < ionizada / total < Decimal("1.08")


def test_la_vista_ci9_de_la_movilidad():
    from academic_core.application.ci9_lab import CALCULOS, calcula
    defectos = {k: v for k, _e, v in CALCULOS["movilidad"][2]}
    vista = calcula("movilidad", defectos)
    filas = dict(vista.filas)
    assert vista.ok and filas["Modelo"] == "philips"
    assert filas["µ"].startswith(str(dx.movilidad("Ge", "p", "1e16", "77", ionizada=True)[0])[:6])
    assert vista.avisos and "Morin" in vista.avisos[0]
    # por debajo de 150 K sin «ionizada» y Si fuera de 300 K: entrada inválida
    assert calcula("movilidad", {**defectos, "ionizada": "no"}).estado == "INVALID_INPUT"
    assert calcula("movilidad", {**defectos, "material": "Si"}).estado == "INVALID_INPUT"
    # Si a 300 K resuelve pero sin segundo camino: la comprobación sale «no»
    si = calcula("movilidad", {**defectos, "material": "Si", "t": ""})
    assert si.estado == "SOLVED" and not si.ok



# -- electrones del Ge (tabla 3.2: µ_máx 3900, θ 1,65, N_ref 3·10¹⁷) ---------

def _bradley_n(n, t):
    mx, mn, theta, a, nref = mp.mpf(3900), mp.mpf(100), mp.mpf("1.65"), mp.mpf("0.55"), mp.mpf("3e17")
    mu_l = mx * (t / 300) ** (-theta)
    if n == 0:
        return mu_l
    mu_n = mx ** 2 / (mx - mn) * (t / 300) ** (3 * a - mp.mpf("1.5"))
    mu_c = mx * mn / (mx - mn) * (300 / t) ** mp.mpf("0.5")
    return 1 / (1 / mu_l + 1 / (mu_n * (nref / n) ** a + mu_c))


@pytest.mark.parametrize("t", ["20", "77", "150", "300"])
@pytest.mark.parametrize("n", ["0", "1.4e14", "7.5e15", "5e16", "1e19"])
def test_electrones_transcripcion(n, t):
    mp.mp.dps = 60
    mu, modelo, fuente = dx.movilidad("Ge", "n", n, t, ionizada=True)
    assert modelo == "philips" and "1.65" in fuente
    assert abs(mu / Decimal(mp.nstr(_bradley_n(mp.mpf(n), mp.mpf(t)), 55)) - 1) < Decimal("1e-40")


def test_electrones_a_300_k_frente_a_hilsum():
    # Dos leyes publicadas de 300 K: Bradley (CT) y Hilsum (la de la tabla).
    # Iguales en N = 0 (3900); con dopaje Bradley queda por debajo: −3,6 % (1e15),
    # −8,8 % (1e16), −7,3 % (1e17). Declarado.
    assert dx.movilidad("Ge", "n", "0", "300")[0] == dx.movilidad("Ge", "n", "0")[0] == 3900
    for n, lo, hi in (("1e15", -0.045, -0.025), ("1e16", -0.10, -0.075), ("1e17", -0.085, -0.06)):
        d = float(dx.movilidad("Ge", "n", n, "300")[0] / dx.movilidad("Ge", "n", n)[0]) - 1
        assert lo < d < hi, (n, d)


def test_electrones_frente_a_morin():
    # Morin 1954: T^−1,66 en 100–300 K (vía arXiv:1908.08246); θ = 1,65
    mu100 = dx.movilidad("Ge", "n", "1e13", "100", ionizada=True)[0]
    mu300 = dx.movilidad("Ge", "n", "1e13", "300")[0]
    exponente = float((mu100 / mu300).ln()) / float(Decimal(3).ln())
    assert abs(exponente - 1.66) < 0.03, exponente


# Curvas de la fig. 3.8(a) de la tesis (electrones), digitalizadas como las de huecos.
_FIGURA_N = {
    "1.4e14": [(20, 154170), (50, 46774), (100, 18030), (200, 6855), (298, 3945)],
    "1.7e15": [(20, 74131), (50, 36983), (100, 16596), (200, 6699), (298, 3873)],
    "7.5e15": [(20, 24547), (50, 20512), (100, 12823), (200, 6109), (290, 3837)],
    "5.0e16": [(20, 4169), (50, 5012), (100, 4920), (200, 3750), (298, 2754)],
}


def test_electrones_dispersion_frente_a_la_figura_y_eleccion_de_3900():
    errores = [float(dx.movilidad("Ge", "n", n, t, ionizada=True)[0]) / mu - 1
               for n, pts in _FIGURA_N.items() for t, mu in pts]
    assert max(errores) < 0.80 and min(errores) > -0.50, (min(errores), max(errores))
    # cerca de 300 K y poco dopado la figura es la de µ_máx = 3900, no 3500
    cerca = [float(dx.movilidad("Ge", "n", n, t)[0]) / mu - 1
             for n in ("1.4e14", "1.7e15") for t, mu in _FIGURA_N[n] if t == 298]
    assert all(abs(e) < 0.05 for e in cerca), cerca


# -- la barra de Ge con temperatura -------------------------------------------

def _ni_ge(t):
    """n_i(T) del Ge escrita aquí: n_i(300)·(T/300)^1,5·exp[−E_g(T)/2kT + E_g(300)/2k·300],
    E_g de Varshni (0,7437 eV, 4,774e-4 eV/K, 235 K), n_i(300) = 2,4e13 cm⁻³ (Sze)."""
    k, q = mp.mpf("1.380649e-23"), mp.mpf("1.602176634e-19")

    def eg(tt):
        return mp.mpf("0.7437") - mp.mpf("4.774e-4") * tt ** 2 / (tt + 235)
    return mp.mpf("2.4e13") * (t / 300) ** mp.mpf("1.5") * mp.e ** (
        -eg(t) * q / (2 * k * t) + eg(mp.mpf(300)) * q / (2 * k * 300))


@pytest.mark.parametrize("tipo", ["p", "n"])
@pytest.mark.parametrize("t, ionizada", [("300", False), ("200", False), ("77", True), ("20", True)])
def test_barra_ge_con_temperatura_frente_a_mpmath(tipo, t, ionizada):
    mp.mp.dps = 50
    r = dx.calc_resistencia_barra("1e16 cm-3", tipo, "100 um", "10 um", "1 um", material="Ge",
                                  temperatura=f"{t} K", ionizada=ionizada)
    assert r.sello.ok, r.sello.detalle
    assert not r.valor["avisos"]                  # e y h de la misma fuente
    tt, n_ = mp.mpf(t), mp.mpf("1e16")
    ni = _ni_ge(tt)
    mayor = n_ / 2 + mp.sqrt(n_ ** 2 / 4 + ni ** 2)
    menor = ni ** 2 / mayor
    mu_h, mu_e = _bradley(n_, tt), _bradley_n(n_, tt)
    p, n = (mayor, menor) if tipo == "p" else (menor, mayor)
    sigma = mp.mpf("1.602176634e-19") * (p * mu_h + n * mu_e) * 100      # S/m (cm → m)
    ref = (1 / sigma) * mp.mpf("100e-6") / (mp.mpf("10e-6") * mp.mpf("1e-6"))
    assert abs(r.valor["R"] / Decimal(mp.nstr(ref, 40)) - 1) < Decimal("1e-15")


def test_barra_ge_con_temperatura_falla_cerrado():
    for kw in ({"temperatura": "77 K"},                         # sin ionizada
               {"temperatura": "400 K"}, {"temperatura": "10 K", "ionizada": True}):
        with pytest.raises(EntradaInvalida):
            dx.calc_resistencia_barra("1e16 cm-3", "p", "100 um", "10 um", "1 um",
                                      material="Ge", **kw)
    with pytest.raises(EntradaInvalida):
        dx.calc_resistencia_barra("1e16 cm-3", "p", "100 um", "10 um", "1 um",
                                  material="Si", temperatura="200 K")
