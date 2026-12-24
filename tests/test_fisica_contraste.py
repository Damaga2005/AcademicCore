"""El sello «verificado» de Física solo sale de una segunda cuenta que cuadra, y a cualquier escala."""
from __future__ import annotations

import ast
import math
from pathlib import Path

import pytest

from academic_core.application import physics_desk as desk
from academic_core.application.physics_catalog import TITLES
from academic_core.domain.circuits.physics import contraste as C
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.errors import ValidationError

FISICA = Path(C.__file__).parent


def corre(op, **entrada):
    return calcular({"operacion": op, "entrada": entrada})


# --- las herramientas, contra resultados cerrados -------------------------------------------------------------------

def test_iguales_es_relativo():
    assert C.iguales(1e-13, 1e-13 * (1 + 1e-12)) and not C.iguales(1e-13, 1.01e-13)      # |a − b| < 1e-12 los daría por buenos
    assert C.iguales(1e20, 1e20 * (1 + 1e-12)) and not C.iguales(0.0, 1e-30)
    assert C.iguales(0.0, 1e-12, escala=1.0) and not C.iguales(0.0, 1e-6, escala=1.0)


def test_contraste_dice_discrepa_ante_cualquier_par_malo():
    assert C.contraste("m", "d", (1.0, 1.0), (2.0, 2.0)).verdict == "verificado"
    for malo in ((1.0, 1.001), (math.nan, 1.0), (1.0, math.nan), (0.0, 1e-300)):
        assert C.contraste("m", "d", (1.0, 1.0), malo).verdict == "discrepa"


def test_integral_y_avance():
    assert C.integral(math.sin, 0.0, math.pi) == pytest.approx(2.0, rel=1e-14)
    assert C.integral(lambda w: 1 / math.cosh(w) ** 2, -C.LEJOS, C.LEJOS) == pytest.approx(2.0, rel=1e-10)
    x, v = C.avanzar(lambda _t, y: (y[1], -y[0]), (1.0, 0.0), 2.0)
    assert (x, v) == (pytest.approx(math.cos(2.0), rel=1e-11), pytest.approx(-math.sin(2.0), rel=1e-11))


def test_campo_de_tramo_contra_la_formula_de_los_angulos():
    # a distancia R de un tramo que se ve entre θ₁ y θ₂: (sen θ₂ − sen θ₁)/R
    campo = C.campo_de_tramo((-1.0, 0.0, 0.0), (2.0, 0.0, 0.0), (0.0, 0.5, 0.0))
    assert campo[:2] == [0.0, 0.0] and campo[2] == pytest.approx((2 / math.hypot(2, 0.5) + 1 / math.hypot(1, 0.5)) / 0.5, rel=1e-12)
    assert C.campo_de_tramo((0, 0, 0), (1, 0, 0), (3, 0, 0)) == [0.0, 0.0, 0.0]


def test_menos_gradiente_de_una_carga():
    campo, tope = C.menos_gradiente(9e9, [(2e-9, (0.0, 0.0, 0.0))], (3.0, 4.0))
    assert campo == pytest.approx([18 / 25 * 0.6, 18 / 25 * 0.8, 0.0], rel=1e-10, abs=1e-12) and tope == pytest.approx(18 / 25)


# --- el motor --------------------------------------------------------------------------------------------------------

def test_ningun_sello_se_regala():
    """`Seal(VERIFIED, …)` a secas, sin condición, no puede volver a aparecer."""
    regalados = []
    for fichero in FISICA.glob("*.py"):
        for nodo in ast.walk(ast.parse(fichero.read_text(encoding="utf-8"))):
            if isinstance(nodo, ast.Call) and getattr(nodo.func, "id", "") == "Seal" and nodo.args and getattr(nodo.args[0], "id", "") == "VERIFIED":
                regalados.append(f"{fichero.name}:{nodo.lineno}")
    assert not regalados


CASOS = [(op, caso) for op in TITLES for caso in ([v for v, _ in desk.casos(op)] or [""])]


def test_los_ejemplos_no_discrepan():
    veredictos = {(op, caso): desk._run(op, desk.datos(op, caso)).sello.verdict for op, caso in CASOS}
    assert not [k for k, v in veredictos.items() if v == "discrepa"]


def test_cada_contraste_nota_un_error_del_uno_por_ciento(monkeypatch):
    """Se estropea a propósito el resultado de cada contraste: alguna de sus cuentas tiene que notarlo."""
    import sys

    vistos = []

    def espia(metodo, detalle, *pares, rel=1e-9):
        vistos.append((metodo, pares, rel))
        return C.contraste(metodo, detalle, *pares, rel=rel)

    for nombre, modulo in list(sys.modules.items()):
        if nombre.startswith("academic_core.domain.circuits.physics.") and nombre != C.__name__ and getattr(modulo, "contraste", None) is C.contraste:
            monkeypatch.setattr(modulo, "contraste", espia)
    for op, caso in CASOS:
        desk._run(op, desk.datos(op, caso))
    metodos = {m for m, _, _ in vistos}
    assert len(metodos) > 60
    sordos = [m for m, pares, rel in vistos if not any(C.contraste(m, "", (p[0] + 0.01 * (p[0] or (p[2] if len(p) > 2 else 0.0)), *p[1:]), rel=rel).verdict == "discrepa" for p in pares)]
    assert sorted(set(sordos)) == ["superconductor.diamagnetisme_perfecte"]      # es cero por definición


@pytest.mark.parametrize("escala", [1e-9, 1e-3, 1.0, 1e6])
def test_a_cualquier_escala(escala):
    r = corre("forca_entre_fils_paral_lels_i_balanca_corrent", mode="dos_fils", I1=5.0 * escala, I2=3.0, distancia=0.1, L=1.0)
    assert r.sello.verdict == "verificado"
    r = corre("oscilador_armonico_simple", m=1.0, k=100.0 * escala, A=30.0)
    assert r.sello.verdict == "verificado"


# --- lo que las segundas cuentas han destapado -----------------------------------------------------------------------

RADAR = {"modo": "radar_pulsat", "c": 3e8, "frecuencia_hz": 150e6, "tan_delta": 0.08, "E_pico_V_m": 9500.0, "tau_FWHM_s": 12e-9, "area_captacion_m2": 0.056, "energia_minima_pulso_J": 1.2e-9, "alpha_incluye_k0": False}


@pytest.mark.parametrize("n", [1.33, 2.2, 4.0, 9.0])
def test_radar_en_un_medio_que_no_es_el_del_examen(n):
    """El 60·√(2π·ln 2) escrito a mano solo valía para n = 4. La energía del pulso se suma aquí aparte, a mano."""
    v = corre("calculadora_medis_amb_perdues_general", **RADAR, n=n).valores
    paso = 1e-12
    pulso = sum(math.exp(-4 * math.log(2) * (k * paso / 12e-9) ** 2) ** 2 for k in range(-60000, 60001)) * paso
    llega = 9500.0**2 * n / (120 * math.pi) * 0.056 * pulso * math.exp(-4 * v["alpha_atenuacion_Np_m"] * v["alcance_maximo_L_R_m"])
    assert llega == pytest.approx(1.2e-9, rel=1e-6)


def _larga(a, b, m, n, f, v):
    return 2 * math.pi / math.sqrt((2 * math.pi * f / v) ** 2 - (m * math.pi / a) ** 2 - (n * math.pi / b) ** 2)


GUIA = {"tipo_guia": "rectangular", "c": 3e8, "mu_r": 1.0}


@pytest.mark.parametrize("er", [1.0, 2.25])
def test_guia_rellena_recupera_sus_medidas(er):
    a, b, f, v = 0.05, 0.022, 7.2e9 / math.sqrt(er), 3e8 / math.sqrt(er)
    r = corre("calculadora_guia_ones_rectangular_i_slab", **GUIA, epsilon_r=er, frecuencia_hz=f, lambda_gA_m=_larga(a, b, 2, 0, f, v), lambda_gB_m=_larga(a, b, 0, 1, f, v), num_modos_propagandose=3)
    assert r.sello.verdict == "verificado", r.sello
    assert (r.valores["dimension_a_m"], r.valores["dimension_b_m"]) == (pytest.approx(a, rel=1e-9), pytest.approx(b, rel=1e-9))
    r = corre("calculadora_guia_ones_rectangular_i_slab", **GUIA, epsilon_r=er, frecuencia_hz=f, fc_TM_min_hz=v / 2 * math.hypot(1 / a, 1 / b), lambda_g_TE10_m=_larga(a, b, 1, 0, f, v), frecuencia_operacion_hz=f, frecuencia_test_hz=v / 2 * 5.5 / a)
    assert (r.valores["dimension_a_cm"], r.valores["dimension_b_cm"]) == (pytest.approx(100 * a, rel=1e-9), pytest.approx(100 * b, rel=1e-9))
    assert "TE50" in r.valores["modos_a_frecuencia_test"]      # antes la lista se cortaba en el índice 3


@pytest.mark.parametrize(("alfa", "angulo"), [(0.0, 40.0), (90.0, 30.0), (90.0, 70.0), (45.0, 60.0), (80.0, 60.0)])
def test_campo_maximo_frente_al_metal(alfa, angulo):
    """El máximo de |E| recorriendo la distancia al metal, con las componentes escritas aquí."""
    r = corre("calculadora_incidencia_oblicua_i_conductors", tipo_medio_2="conductor_perfecte", c=3e8, n1=1.0, frecuencia_hz=1.5e9, alpha_i_deg=alfa, angulo_incidencia_deg=angulo, E0i=10.0)
    al, th = math.radians(alfa), math.radians(angulo)
    kz = 2 * math.pi * 1.5e9 / 3e8 * math.cos(th)

    def campo(z):
        s, c = math.sin(kz * z), math.cos(kz * z)
        return 20 * math.sqrt((math.cos(al) * s) ** 2 + (math.sin(al) * math.cos(th) * s) ** 2 + (math.sin(al) * math.sin(th) * c) ** 2)

    zs = [k * math.pi / kz / 2000 for k in range(1001)]
    mejor = max(zs, key=campo)
    assert r.sello.verdict == "verificado"
    assert r.valores["E_max_amplitud_V_m"] == pytest.approx(campo(mejor), rel=1e-6) and r.valores["distancia_primer_maximo_m"] == pytest.approx(mejor, abs=1e-9)


def test_lamina_gruesa_cuenta_todos_sus_modos():
    d, f, nf, ns = 40e-6, 3e8 / 1.55e-6, 1.5, 1.45
    r = corre("calculadora_guia_ones_rectangular_i_slab", tipo_guia="slab", c=3e8, frecuencia_hz=f, nf=nf, ns=ns, nc=ns, d_m=d, polarizacion_modo="TE")
    assert r.valores["num_modos_guiados"] == math.floor(2 * d / 1.55e-6 * math.sqrt(nf**2 - ns**2)) + 1 > 10
    assert r.sello.verdict == "verificado"


def test_lo_imposible_se_dice():
    for op, entrada in (
        ("calculadora_electromagnetisme_canonico_pau", {"modo": "electrostatica", "cargas": [{"q_C": 1e-9, "pos": [0, 0]}], "punto_eval": [0, 0], "Ke": 9e9}),
        ("calculadora_incidencia_oblicua_i_conductors", {"modo": "inversion_conductor_sensor", "tipo_medio_2": "conductor_perfecte", "c": 3e8, "n1": 1.0, "frecuencia_hz": 1e9, "sensor_Emax_V_m": 1.0, "sensor_Lz_m": 0.1, "sigma_f_nula": True}),
        ("curva_peraltada_rozamiento", {"g": 9.8, "cilindro_vertical": False, "R": 100.0, "theta_grados": 120.0, "mu_e": 0.3}),
    ):
        with pytest.raises(ValidationError) as fallo:
            corre(op, **entrada)
        assert str(fallo.value).startswith(("BAD_INPUT", "BAD_ANGLE", "PHYSICAL_LIMIT")), (op, fallo.value)


def test_un_resultado_que_no_cuadra_sale_en_rojo():
    """El motor dice «discrepa»; la pantalla esperaba otra palabra y lo enseñaba como uno más."""
    assert desk._SEALS["discrepa"][0] == "bad"


def test_campo_en_la_prolongacion_de_una_varilla():
    """Kλ(1/cerca − 1/lejos), hacia fuera; salía cero."""
    r = corre("calculadora_distribucio_lineal_general", mode="varilla", segmentos=[{"p1": [0.0, 0.0, 0.0], "p2": [1.0, 0.0, 0.0], "lambda": 1e-9}], punto_evaluacion=[1.5, 0.0, 0.0], carga_prueba_q=1e-9)
    ke = 8.9875517923e9
    assert r.valores["campo_E_vector"] == pytest.approx([ke * 1e-9 * (1 / 0.5 - 1 / 1.5), 0.0, 0.0], rel=1e-6)
    assert r.valores["potencial_V"] == pytest.approx(ke * 1e-9 * math.log(3), rel=1e-6)
    assert r.sello.verdict == "verificado"


def test_atwood_con_mas_peso_en_m1():
    v = corre("atwood_con_inercia_polea", g=9.8, m1=3.0, m2=1.0, M_polea=2.0, R=0.1, h=2.0).valores["velocidad_final_v_m_s"]
    assert v == pytest.approx(math.sqrt(2 * 2.0 * 9.8 * 2.0 / 5.0))      # a = 2·g/(3 + 1 + 1)


def test_osciladores_casi_sueltos_siguen_siendo_ortogonales():
    r = corre("osciladores_acoplados_modos_normales", m1_kg=214.0, m2_kg=0.206, k1_N_m=0.258, k2_N_m=0.245, k3_N_m=95500.0)
    assert r.sello.verdict == "verificado"
