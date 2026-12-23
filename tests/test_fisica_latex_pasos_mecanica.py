# SPDX-License-Identifier: MIT
"""Fase 2, tanda Física-A: los pasos de mecánica de Física llevan LaTeX.

Por la entrada pública (``physics.calculadoras.calcular``) sobre un corpus fijo:
las muestras canónicas (``physics.muestras.MUESTRAS``) de las operaciones de
mecánica más entradas que recorren las demás ramas (``EXTRA``).

1. **Inventario cerrado**: cada ``traza.add`` de los ficheros de mecánica tiene su
   regla en ``REGLAS``, y el corpus emite **todas** (si una rama no se recorre,
   falla). Todo paso con esas reglas lleva ``latex``.
2. **KaTeX real** (node) acepta todos los LaTeX.
3. **Oráculo independiente** (``tests/fisica_latex_comun.py``): sympy
   (``parse_latex``) evalúa cada fórmula con los números escritos y la compara con
   el resultado del motor, con una tolerancia sacada de la cota de error por
   redondeo de esos números. Se exige un mínimo de líneas comprobadas.

   Comprueba que la fórmula escrita, con los números escritos, da el número que
   escribió el motor. No comprueba que la ley sea la adecuada al problema ni
   valida el motor contra soluciones oficiales (regla 11): gap declarado en
   ``docs/specs/PASOS-LATEX-COBERTURA.md``.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.physics import muestras as M
from tests.fisica_latex_comun import corpus, cota_redondeo, oraculo, reglas_de_fuente
from tests.test_mathlab_latex_expr import katex_errores

FICHEROS = ("cinematica.py", "dinamica.py", "momento_cinetico.py", "energia.py",
            "oscilaciones.py", "cinematica_elemental.py")
#: de clasica_motor.py solo entran sus tres operaciones de mecánica de la partícula
CLASICA = ("cinematica.analisis_3d", "newton.dinamica_rozamiento", "energia.pozo_potencial")
FUERA: tuple[str, ...] = ()

OPERACIONES = (
    "analisis_datos_discretos_1d", "integrar_aceleracion_1d", "componentes_intrinsecas",
    "movimiento_relativo_rotatorio", "cinematica_polar", "cruce_rio_relativo", "leyes_newton", "masa_variable_general",
    "gravedad_efectiva", "cuna_sin_rozamiento", "friccion_viscosa_1d", "impulso_y_momento_lineal",
    "curva_peraltada_rozamiento", "escalera_apoyada_estatica", "momento_cinetico_particula",
    "momento_fuerza_y_fuerzas_centrales", "rotacion_radio_variable", "trabajo_y_potencia",
    "trabajo_circulacion_poligonal", "analisis_pozo_potencial_1d", "pendulo_vertical_huygens", "periodo_oscilacion_cuadratura", "hodografa_trayectoria",
    "despegue_cupula_esferica", "potencial_lennard_jones", "talud_cilindrico_despegue",
    "oscilador_armonico_simple", "oscilador_amortiguado", "oscilador_forzado_estacionario",
    "calculadora_cinematica_general_3d", "calculadora_dinamica_newton_general",
    "calculadora_energia_pozo_potencial_general", "calculadora_cinematica_mru_mrua_parabolico",
    "calculadora_moviment_circular_mcu_mcua",
)

#: entradas que recorren las ramas que las muestras no tocan
EXTRA: list[tuple[str, dict]] = [
    ("integrar_aceleracion_1d", {"tipo": "constante", "alpha": 2.0, "v0": 1.0, "x0": 3.0, "t": 4.0}),
    ("leyes_newton", {"m": 2.0, "aceleracion": [1.0, -2.0, 0.5]}),
    ("trabajo_y_potencia", {"modo": "fuerza_constante", "F": [0.0, -9.81, 0.0],
                            "r_inicial": [0.0, 0.0, 0.0], "r_final": [3.0, 4.0, 0.0]}),
    ("pendulo_vertical_huygens", {"modo": "vuelta_completa", "m": 1.5, "R": 0.8, "g": 9.81}),
    ("pendulo_vertical_huygens", {"modo": "suelta_con_angulo", "m": 1.0, "R": 2.0,
                                  "theta0_grados": 60.0,
                                  "g": 9.81}),
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "mru", "x0": 2.0, "v": 3.0, "t": 5.0}),
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "caida_libre", "y0": 20.0, "v0": 0.0,
                                                    "t": 1.5,
                                                    "g": 9.80665}),
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "tiro_vertical", "y0": 0.0, "v0": 12.0,
                                                    "t": 0.5,
                                                    "g": 9.80665}),
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "mrua", "x0": 0.0, "v0": 2.0, "a": 1.5,
                                                    "t": 4.0}),
    ("calculadora_moviment_circular_mcu_mcua", {"modo": "mcu", "radio_m": 2.0, "omega_rad_s": 3.0,
                                                "t": 2.0,
                                                "theta0_deg": 0.0}),
    ("calculadora_moviment_circular_mcu_mcua", {"modo": "mcu", "radio_m": 0.3, "rpm": 120.0,
                                                "t": 0.25,
                                                "theta0_deg": 0.0}),
    ("oscilador_amortiguado", {"m": 1.0, "k": 4.0, "b": 4.0}),
    ("oscilador_amortiguado", {"m": 1.0, "k": 4.0, "b": 10.0}),
    ("calculadora_dinamica_newton_general", {"masa_kg": 5.0, "angulo_plano_deg": 10.0,
                                             "coeficiente_rozamiento_estatico": 0.4,
                                             "coeficiente_rozamiento_cinetico": 0.25,
                                             "fuerza_externa_paralela_N": 0.0,
                                             "gravedad_m_s2": 9.80665}),
    ("calculadora_dinamica_newton_general", {"masa_kg": 5.0, "angulo_plano_deg": 20.0,
                                             "coeficiente_rozamiento_estatico": 0.3,
                                             "coeficiente_rozamiento_cinetico": 0.2,
                                             "fuerza_externa_paralela_N": 60.0,
                                             "gravedad_m_s2": 9.80665}),
    # ramas internas del LaTeX (las líneas cambian según el caso)
    ("calculadora_cinematica_general_3d", {"tipo": "aceleracion_potencial", "posicion_inicial_m": [0, 0, 0],
                                           "velocidad_inicial_m_s": [1, 0, 0], "alpha": [1.0, 2.0, 0.0],
                                           "exponente_n": 2.0, "tiempo_s": 1.5}),
    ("calculadora_cinematica_general_3d", {"tipo": "armonica", "velocidad_inicial_m_s": [0, 0, 0.5],
                                           "amplitud_m": 3.0, "omega_rad_s": 2.0, "tiempo_s": 0.7,
                                           "posicion_inicial_m": [0.0, 0.0, 0.0]}),
    ("curva_peraltada_rozamiento", {"R": 5.0, "mu_e": 0.5, "cilindro_vertical": True, "g": 9.81}),
    ("curva_peraltada_rozamiento", {"R": 50.0, "mu_e": 0.4, "theta_grados": 15.0, "g": 9.81, "cilindro_vertical": False}),
    ("curva_peraltada_rozamiento", {"R": 50.0, "mu_e": 1.5, "theta_grados": 40.0, "g": 9.81, "cilindro_vertical": False}),
    ("oscilador_amortiguado", {"m": 1.0, "k": 1.0, "b": 2.0}),
    ("talud_cilindrico_despegue", {"r": 2.5, "m": 2.0, "phi_c_grados": 60.0, "vc": 4.6, "v0": 0.0, "g": 9.8}),
    ("talud_cilindrico_despegue", {"r": 2.5, "m": 2.0, "phi_c_grados": 50.0, "v0": 0.0, "g": 9.8}),
    ("talud_cilindrico_despegue", {"r": 1.0, "m": 2.0, "v0": 5.0, "g": 9.8}),
    ("calculadora_energia_pozo_potencial_general", {"coeficientes_U": {"x4": 1.0, "x3": 0.0, "x2": -2.0, "x1": 0.0, "c": 0.0}, "masa_kg": 1.0,
                                                    "x_eval_m": 0.0, "energia_mecanica_E_J": 1.0}),
    ("calculadora_energia_pozo_potencial_general", {"coeficientes_U": {"x4": 0.0, "x3": 0.0, "x2": 20.0, "x1": 0.0, "c": 0.0}, "masa_kg": 1.0,
                                                    "x_eval_m": 1.0, "energia_mecanica_E_J": 5.0}),
    # todos los coeficientes distintos de 0 (c1 ≠ 0) y punto que no es de equilibrio
    ("calculadora_energia_pozo_potencial_general", {"coeficientes_U": {"x4": 1.0, "x3": 0.5, "x2": -2.0, "x1": 0.3,
                                                                       "c": 1.0},
                                                    "masa_kg": 1.0, "x_eval_m": 0.7, "energia_mecanica_E_J": 3.0}),
    ("potencial_lennard_jones", {"U0": 1.0, "x0": 1.0, "m": 2.0, "x": 1.1, "v": 0.1}),
    ("escalera_apoyada_estatica", {"L": 3.0, "M": 20.0, "alpha_grados": 30.0, "mu": 0.3, "M_persona": 70.0,
                                   "L_persona": 2.0,
                                   "g": 9.8}),
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "caida_libre", "y0": -5.0, "v0": 0.0, "t": 1.0, "g": 9.80665}),
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "tiro_parabolico", "v0": 20.0, "angulo_deg": 30.0,
                                                    "y0": 10.0, "x0": 2.0, "t": 1.0, "g": 9.80665}),
    ("calculadora_moviment_circular_mcu_mcua", {"modo": "mcu", "radio_m": 0.5, "frecuencia_hz": 2.0, "t": 1.0, "theta0_deg": 0.0}),
    ("calculadora_moviment_circular_mcu_mcua", {"modo": "mcu", "radio_m": 0.5, "periodo_s": 4.0, "t": 1.0, "theta0_deg": 0.0}),
    ("calculadora_moviment_circular_mcu_mcua", {"modo": "mcu", "radio_m": 0.5, "v_lineal_m_s": 3.0, "t": 1.0, "theta0_deg": 0.0}),
    ("momento_fuerza_y_fuerzas_centrales", {"m": 1.0, "r": [1.0, 0.0, 0.0], "v": [0.0, 2.0, 0.0],
                                            "F": [0.0, 3.0, 0.0]}),
    ("trabajo_circulacion_poligonal", {"c": 0.0, "a": 2.0}),
    # la muestra del forzado está en resonancia (φ_Z = 0): fuera de ella, φ_Z ≠ 0
    ("oscilador_forzado_estacionario", {"m": 1.0, "k": 169.0, "b": 1.0, "F0": 2.0, "omega": 9.0}),
]


def _reglas_de_fuente() -> set[str]:
    return reglas_de_fuente(FICHEROS + ("clasica_motor.py",), solo={"clasica_motor.py": CLASICA}, fuera=FUERA)


def _corpus():
    return corpus([(op, M.MUESTRAS[op]) for op in OPERACIONES] + EXTRA)


@pytest.fixture(scope="module")
def pasos():
    return _corpus()


@pytest.fixture(scope="module")
def reglas():
    r = _reglas_de_fuente()
    assert len(r) == 41, sorted(r)  # + periodo_oscilacion_cuadratura (§9.190) + hodografa/masa variable (§9.191)
    return r


def test_el_corpus_recorre_todas_las_reglas(pasos, reglas):
    emitidas = {p.rule for _, _, p in pasos}
    assert reglas - emitidas == set(), f"reglas sin recorrer: {sorted(reglas - emitidas)}"


def test_todo_paso_de_mecanica_lleva_latex(pasos, reglas):
    faltan = sorted({(op, p.rule) for op, _, p in pasos if p.rule in reglas and not p.latex})
    assert not faltan, faltan


def test_katex_acepta_los_latex(pasos):
    formulas = sorted({p.latex for _, _, p in pasos if p.latex})
    assert len(formulas) >= 30
    assert katex_errores(formulas) == []


# --------------------------------------------------------------------------
# Oráculo
# --------------------------------------------------------------------------

def test_oraculo_sustitucion_numerica(pasos):
    comprobadas, cancelacion, falsos = oraculo(pasos)
    print(f"oráculo Física-A: {comprobadas} líneas comprobadas"
          f" ({cancelacion} trozos sensibles al redondeo)")
    assert not falsos, "\n".join(falsos[:15])
    assert comprobadas >= 60, comprobadas


def test_rio_imposible_tiene_latex_aunque_el_motor_falle():
    # cruce_rio_relativo con v_barca <= v_río lanza TypeError al formatear «after»
    # (t2_min es None): defecto previo del motor, anotado en el catálogo. El LaTeX
    # de esa rama se prueba directamente.
    from academic_core.domain.circuits.physics import cinematica as CIN

    tex = CIN._latex_rio(100.0, 3.0, 2.0, 50.0, 150.0, None, None, None)
    assert r"\text{no se puede llegar enfrente}" in tex
    assert katex_errores([tex]) == []


def test_cota_de_redondeo():
    sympy = pytest.importorskip("sympy")
    # sin cancelación: la cota es del orden de 5·10⁻⁴ relativo por número
    producto = sympy.Mul(sympy.Float(3), sympy.Float(4), evaluate=False)
    assert cota_redondeo(producto) == pytest.approx(2 * 12 * 5e-4, rel=1e-6)
    # con cancelación (1000 - 999.9): la cota es grande frente al resultado
    c = cota_redondeo(sympy.Add(sympy.Float(1000), -sympy.Float("999.9"), evaluate=False))
    assert c > 0.9 and abs(1000 - 999.9) < c


def test_trozo_solo_numeros():
    from tests.fisica_latex_comun import _solo_numeros

    assert _solo_numeros(r"\frac{2\pi}{8.082}")
    assert _solo_numeros(r"3 \cdot \operatorname{sen}\left(1.1\right) \cdot \mathrm{e}^{-1}")
    assert not _solo_numeros(r"\frac{2\pi}{\omega_{0}}")
    assert not _solo_numeros(r"3 - 2\,\cos \theta_{0}")
    assert not _solo_numeros(r"m\,g")


def test_ruido_de_cero():
    from tests.fisica_latex_comun import _escala, _ruido_de_cero

    assert _escala(r"\left(8.05 \times 10^{6}\right) \cdot \cos\left(90^{\circ}\right)") == pytest.approx(8.05e6)
    assert _ruido_de_cero(0j, 8e-17, r"\left(8.05 \times 10^{6}\right) \cdot 1.64")
    assert not _ruido_de_cero(0j, 1e-3, r"\left(8.05 \times 10^{6}\right) \cdot 1.64")
    assert not _ruido_de_cero(1e-20 + 0j, 8e-17, r"8.05")


def test_periodo_armonico_cuadratura():
    # Oraculo analitico: oscilador armonico k=100, m=2, A=0.3 (E=4.5 J) con
    # el potencial muestreado; T exacto = 2*pi*sqrt(m/k). Tolerancia 3e-4
    # por la interpolacion lineal de las muestras (medida: 4.9e-5 a 401 ptos).
    import math as _math
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    k_res = 100.0
    muestras = [[-1.3 * 0.3 + 2.6 * 0.3 * i / 400, 0.5 * k_res * (-1.3 * 0.3 + 2.6 * 0.3 * i / 400) ** 2] for i in range(401)]
    r = calcular({"operacion": "periodo_oscilacion_cuadratura", "entrada": {
        "masa_kg": 2.0, "energia_J": 4.5, "muestras_potencial": muestras}})
    assert r.ok and r.sello.verdict == VERIFIED
    assert r.valores["periodo_s"] == pytest.approx(2 * _math.pi * _math.sqrt(2.0 / 100.0), rel=3e-4)


def test_periodo_quartico_cuadratura():
    # U = a x^4 (a=50, m=1, E=2): T analitico por funciones Gamma,
    # T = 4*sqrt(m/(2E))*xmax*Gamma(1/4)*Gamma(1/2)/(4*Gamma(3/4)).
    import math as _math
    from academic_core.domain.circuits.physics.calculadoras import calcular
    a_c = 50.0
    xmax = (2.0 / a_c) ** 0.25
    muestras = [[-1.3 * xmax + 2.6 * xmax * i / 1000, a_c * (-1.3 * xmax + 2.6 * xmax * i / 1000) ** 4] for i in range(1001)]
    r = calcular({"operacion": "periodo_oscilacion_cuadratura", "entrada": {
        "masa_kg": 1.0, "energia_J": 2.0, "muestras_potencial": muestras}})
    assert r.ok
    i_analitico = _math.gamma(0.25) * _math.gamma(0.5) / (4 * _math.gamma(0.75))
    t_esperado = 4 * _math.sqrt(1.0 / (2 * 2.0)) * xmax * i_analitico
    assert r.valores["periodo_s"] == pytest.approx(t_esperado, rel=1e-3)


def test_periodo_cuadratura_errores():
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "periodo_oscilacion_cuadratura", "entrada": entrada})
    base = {"masa_kg": 1.0, "energia_J": 4.5,
            "muestras_potencial": [[-0.4, 8.0], [-0.2, 2.0], [0.0, 0.0], [0.2, 2.0], [0.4, 8.0]]}
    with pytest.raises(Exception):
        _c(dict(base, energia_J=20.0))
    with pytest.raises(Exception):
        _c(dict(base, masa_kg=0.0))
    desorden = dict(base)
    desorden["muestras_potencial"] = [[0.0, 0.0], [-0.2, 2.0], [0.2, 2.0]]
    with pytest.raises(Exception):
        _c(desorden)


def test_hodografa_circular_y_rectilinea():
    # Oraculos a mano: movimiento circular uniforme (hodografa circular de
    # radio v0=3: L=2*pi*v0, area=pi*v0^2, giro=2*pi) y movil en linea
    # vertical (hodografa recta: L=20, abanico con signo -30).
    import math as _math
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "hodografa_trayectoria", "entrada": entrada})
    v0 = 3.0
    pts = [[v0 * _math.cos(2 * _math.pi * i / 720), v0 * _math.sin(2 * _math.pi * i / 720)] for i in range(721)]
    r = _c({"velocidades_m_s": pts})
    assert r.ok and r.sello.verdict == "solo_numerico"
    assert r.valores["longitud_hodografa_m_s"] == pytest.approx(2 * _math.pi * v0, rel=1e-4)
    assert r.valores["area_barrida_m2_s2"] == pytest.approx(_math.pi * v0 * v0, rel=1e-4)
    assert r.valores["angulo_total_giro_rad"] == pytest.approx(2 * _math.pi, abs=1e-9)
    r2 = _c({"velocidades_m_s": [[3.0, 10.0], [3.0, 0.0], [3.0, -10.0]]})
    assert r2.ok
    assert r2.valores["longitud_hodografa_m_s"] == pytest.approx(20.0, abs=1e-12)
    assert r2.valores["area_barrida_m2_s2"] == pytest.approx(-30.0, abs=1e-12)
    with pytest.raises(Exception):
        _c({"velocidades_m_s": [[1.0, 2.0]]})
    with pytest.raises(Exception):
        _c({"velocidades_m_s": [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]})


def test_masa_variable_casos_exactos():
    # Oraculos: cohete puro (Tsiolkovsky u*ln(m0/mf)), cohete con gravedad
    # (u*ln(m0/mf) - g*T con F=-m*g) y masa constante con fuerza constante.
    import math as _math
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "masa_variable_general", "entrada": entrada})
    ts = [i * 10.0 for i in range(11)]
    ms = [1000.0 - 60 * i for i in range(11)]
    r = _c({"tiempos_s": ts, "masas_kg": ms, "fuerzas_externas_N": [0.0] * 11,
            "velocidad_escape_relativa_m_s": 2500.0, "velocidad_inicial_m_s": 0.0})
    assert r.ok and r.sello.verdict == VERIFIED
    assert r.valores["velocidad_final_m_s"] == pytest.approx(2500 * _math.log(1000 / 400), rel=1e-9)
    ts2 = [i * 5.0 for i in range(9)]
    ms2 = [2000.0 - 100 * i for i in range(9)]
    r2 = _c({"tiempos_s": ts2, "masas_kg": ms2, "fuerzas_externas_N": [-m * 9.81 for m in ms2],
             "velocidad_escape_relativa_m_s": 2000.0, "velocidad_inicial_m_s": 0.0})
    assert r2.ok
    assert r2.valores["velocidad_final_m_s"] == pytest.approx(2000 * _math.log(2000 / 1200) - 9.81 * 40, rel=1e-9)
    r3 = _c({"tiempos_s": [0.0, 10.0], "masas_kg": [50.0, 50.0], "fuerzas_externas_N": [100.0, 100.0],
             "velocidad_escape_relativa_m_s": 300.0, "velocidad_inicial_m_s": 5.0})
    assert r3.valores["velocidad_final_m_s"] == pytest.approx(25.0, abs=1e-12)


def test_masa_variable_errores():
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "masa_variable_general", "entrada": entrada})
    base = {"tiempos_s": [0.0, 10.0], "masas_kg": [100.0, 90.0], "fuerzas_externas_N": [0.0, 0.0],
            "velocidad_escape_relativa_m_s": 200.0, "velocidad_inicial_m_s": 0.0}
    with pytest.raises(Exception):
        _c(dict(base, masas_kg=[100.0, 0.0]))
    with pytest.raises(Exception):
        _c(dict(base, tiempos_s=[10.0, 0.0]))
    with pytest.raises(Exception):
        _c(dict(base, velocidad_escape_relativa_m_s=-1.0))
