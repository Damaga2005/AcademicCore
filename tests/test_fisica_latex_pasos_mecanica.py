# SPDX-License-Identifier: MIT
"""Fase 2, tanda Física-A: los pasos de mecánica de Física llevan LaTeX.

Por la entrada pública (``physics.calculadoras.calcular``) sobre un corpus fijo:
las muestras canónicas (``physics.muestras.MUESTRAS``) de las operaciones de
mecánica más entradas que recorren las demás ramas (``EXTRA``).

1. **Inventario cerrado**: cada ``traza.add`` de los ficheros de mecánica tiene su
   regla en ``REGLAS``, y el corpus emite **todas** (si una rama no se recorre,
   falla). Todo paso con esas reglas lleva ``latex``.
2. **KaTeX real** (node) acepta todos los LaTeX.
3. **Oráculo independiente** (``sympy.parsing.latex``): en cada línea
   ``A = B = … ≈ valor unidad``, todo trozo que sympy lee como un número (sin
   símbolos libres; tuplas componente a componente) tiene que dar el valor del
   motor escrito al final. Tolerancia relativa ``TOL`` = 3·10⁻³: los datos y el
   resultado van redondeados a 4 cifras significativas (error relativo ≤ 5·10⁻⁴
   cada uno) y una fórmula combina unos pocos. Si el resultado es pequeño frente
   a los datos (cancelación), la tolerancia se toma sobre la escala de los datos
   (:func:`_tolerancia`): ahí el oráculo es más débil. Un error de evaluación en algo que
   sympy leyó hace fallar. Se exige un mínimo de líneas comprobadas.

   Comprueba que la fórmula escrita, con los números escritos, da el número que
   escribió el motor. No comprueba que la ley sea la adecuada al problema ni
   valida el motor contra soluciones oficiales (regla 11): gap declarado en
   ``docs/specs/PASOS-LATEX-COBERTURA.md``.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from academic_core.domain.circuits.physics import calculadoras as C
from academic_core.domain.circuits.physics import muestras as M
from tests.test_mathlab_latex_expr import _normaliza, katex_errores

FIS = Path(__file__).resolve().parents[1] / "src/academic_core/domain/circuits/physics"
FICHEROS = ("cinematica.py", "dinamica.py", "momento_cinetico.py", "energia.py",
            "oscilaciones.py", "cinematica_elemental.py")
#: de clasica_motor.py solo entran sus tres operaciones de mecánica de la partícula
CLASICA = ("cinematica.analisis_3d", "newton.dinamica_rozamiento", "energia.pozo_potencial")
#: energia.py: la energía del inductor es electromagnetismo (tanda Física-B)
FUERA = ("energia.inductor.corrent",)
TOL = 3e-3

OPERACIONES = (
    "analisis_datos_discretos_1d", "integrar_aceleracion_1d", "componentes_intrinsecas",
    "movimiento_relativo_rotatorio", "cinematica_polar", "cruce_rio_relativo", "leyes_newton",
    "gravedad_efectiva", "cuna_sin_rozamiento", "friccion_viscosa_1d", "impulso_y_momento_lineal",
    "curva_peraltada_rozamiento", "escalera_apoyada_estatica", "momento_cinetico_particula",
    "momento_fuerza_y_fuerzas_centrales", "rotacion_radio_variable", "trabajo_y_potencia",
    "trabajo_circulacion_poligonal", "analisis_pozo_potencial_1d", "pendulo_vertical_huygens",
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
    ("pendulo_vertical_huygens", {"modo": "vuelta_completa", "m": 1.5, "R": 0.8}),
    ("pendulo_vertical_huygens", {"modo": "suelta_con_angulo", "m": 1.0, "R": 2.0,
                                  "theta0_grados": 60.0}),
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "mru", "x0": 2.0, "v": 3.0, "t": 5.0}),
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "caida_libre", "y0": 20.0, "v0": 0.0,
                                                    "t": 1.5}),
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "tiro_vertical", "y0": 0.0, "v0": 12.0,
                                                    "t": 0.5}),
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "mrua", "x0": 0.0, "v0": 2.0, "a": 1.5,
                                                    "t": 4.0}),
    ("calculadora_moviment_circular_mcu_mcua", {"modo": "mcu", "radio_m": 2.0, "omega_rad_s": 3.0,
                                                "t": 2.0}),
    ("calculadora_moviment_circular_mcu_mcua", {"modo": "mcu", "radio_m": 0.3, "rpm": 120.0,
                                                "t": 0.25}),
    ("oscilador_amortiguado", {"m": 1.0, "k": 4.0, "b": 4.0}),
    ("oscilador_amortiguado", {"m": 1.0, "k": 4.0, "b": 10.0}),
    ("calculadora_dinamica_newton_general", {"masa_kg": 5.0, "angulo_plano_deg": 10.0,
                                             "coeficiente_rozamiento_estatico": 0.4,
                                             "coeficiente_rozamiento_cinetico": 0.25,
                                             "fuerza_externa_paralela_N": 0.0}),
    ("calculadora_dinamica_newton_general", {"masa_kg": 5.0, "angulo_plano_deg": 20.0,
                                             "coeficiente_rozamiento_estatico": 0.3,
                                             "coeficiente_rozamiento_cinetico": 0.2,
                                             "fuerza_externa_paralela_N": 60.0}),
    # ramas internas del LaTeX (las líneas cambian según el caso)
    ("calculadora_cinematica_general_3d", {"tipo": "aceleracion_potencial", "posicion_inicial_m": [0, 0, 0],
                                           "velocidad_inicial_m_s": [1, 0, 0], "alpha": [1.0, 2.0, 0.0],
                                           "exponente_n": 2.0, "tiempo_s": 1.5}),
    ("calculadora_cinematica_general_3d", {"tipo": "armonica", "velocidad_inicial_m_s": [0, 0, 0.5],
                                           "amplitud_m": 3.0, "omega_rad_s": 2.0, "tiempo_s": 0.7}),
    ("curva_peraltada_rozamiento", {"R": 5.0, "mu_e": 0.5, "cilindro_vertical": True}),
    ("curva_peraltada_rozamiento", {"R": 50.0, "mu_e": 0.4, "theta_grados": 15.0}),
    ("curva_peraltada_rozamiento", {"R": 50.0, "mu_e": 1.5, "theta_grados": 40.0}),
    ("oscilador_amortiguado", {"m": 1.0, "k": 1.0, "b": 2.0}),
    ("talud_cilindrico_despegue", {"r": 2.5, "m": 2.0, "phi_c_grados": 60.0, "vc": 4.6}),
    ("talud_cilindrico_despegue", {"r": 2.5, "m": 2.0, "phi_c_grados": 50.0}),
    ("talud_cilindrico_despegue", {"r": 1.0, "m": 2.0, "v0": 5.0}),
    ("calculadora_energia_pozo_potencial_general", {"coeficientes_U": {"x4": 1.0, "x2": -2.0}, "masa_kg": 1.0,
                                                    "x_eval_m": 0.0, "energia_mecanica_E_J": 1.0}),
    ("calculadora_energia_pozo_potencial_general", {"coeficientes_U": {"x2": 20.0}, "masa_kg": 1.0,
                                                    "x_eval_m": 1.0, "energia_mecanica_E_J": 5.0}),
    ("potencial_lennard_jones", {"U0": 1.0, "x0": 1.0, "m": 2.0, "x": 1.1, "v": 0.1}),
    ("escalera_apoyada_estatica", {"L": 3.0, "M": 20.0, "alpha_grados": 30.0, "mu": 0.3, "M_persona": 70.0,
                                   "L_persona": 2.0}),
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "caida_libre", "y0": -5.0, "v0": 0.0, "t": 1.0}),
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "tiro_parabolico", "v0": 20.0, "angulo_deg": 30.0,
                                                    "y0": 10.0, "x0": 2.0, "t": 1.0}),
    ("calculadora_moviment_circular_mcu_mcua", {"modo": "mcu", "radio_m": 0.5, "frecuencia_hz": 2.0, "t": 1.0}),
    ("calculadora_moviment_circular_mcu_mcua", {"modo": "mcu", "radio_m": 0.5, "periodo_s": 4.0, "t": 1.0}),
    ("calculadora_moviment_circular_mcu_mcua", {"modo": "mcu", "radio_m": 0.5, "v_lineal_m_s": 3.0, "t": 1.0}),
    ("momento_fuerza_y_fuerzas_centrales", {"m": 1.0, "r": [1.0, 0.0, 0.0], "v": [0.0, 2.0, 0.0],
                                            "F": [0.0, 3.0, 0.0]}),
    ("trabajo_circulacion_poligonal", {"c": 0.0, "a": 2.0}),
    # la muestra del forzado está en resonancia (φ_Z = 0): fuera de ella, φ_Z ≠ 0
    ("oscilador_forzado_estacionario", {"m": 1.0, "k": 169.0, "b": 1.0, "F0": 2.0, "omega": 9.0}),
]


def _reglas_de_fuente() -> set[str]:
    reglas: set[str] = set()
    for f in FICHEROS + ("clasica_motor.py",):
        arbol = ast.parse((FIS / f).read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Call) and getattr(nodo.func, "attr", "") == "add":
                for k in nodo.keywords:
                    if (k.arg == "rule" and isinstance(k.value, ast.Constant)
                            and (f != "clasica_motor.py" or k.value.value in CLASICA)):
                        reglas.add(k.value.value)
    return reglas - set(FUERA)


def _corpus():
    casos = [(op, M.MUESTRAS[op]) for op in OPERACIONES] + EXTRA
    out = []
    for op, entrada in casos:
        r = C.calcular({"operacion": op, "entrada": entrada})
        out += [(op, r, p) for p in r.traza.steps]
    return out


@pytest.fixture(scope="module")
def pasos():
    return _corpus()


@pytest.fixture(scope="module")
def reglas():
    r = _reglas_de_fuente()
    assert len(r) == 38, sorted(r)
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

_UNIDAD = re.compile(r"\\,\\mathrm\{(?:[^{}]|\{[^{}]*\})*\}\s*$")
_GRADOS = re.compile(r"(\d+(?:\.\d+)?)\^\{\\circ\}")
_SEP = re.compile(r"\\;=\\;|\\;\\approx\\;")


_CIENTIFICO = re.compile(r"(\d+(?:\.\d+)?) \\times 10\^\{(-?\d+)\}")
#: un número escrito (no un subíndice «_{0}» ni un exponente «^{2}», ni un trozo
#: de otro número)
_LITERAL = re.compile(r"(?<![\w.])(?<!_\{)(?<!\^\{)\d+(?:\.\d+)?")


def _escala(trozo: str) -> float:
    """El mayor valor absoluto de los números escritos en el trozo."""
    vals = [float(m) * 10.0 ** int(e) for m, e in _CIENTIFICO.findall(trozo)]
    resto = _CIENTIFICO.sub(" ", trozo)
    vals += [float(x) for x in _LITERAL.findall(resto)]
    return max(vals or [0.0])


def _tolerancia(valor: complex, escala: float) -> float:
    """Relativa al valor; si el valor es pequeño frente a los datos (cancelación,
    p. ej. a_t ≈ 0 como suma de productos), sobre la escala de los datos: L², con
    L el mayor número escrito en el trozo. Así el redondeo a 4 cifras de datos que
    se cancelan no se toma por un error de la fórmula."""
    if abs(valor) < TOL * escala:
        return TOL * max(escala * escala, 1.0)
    return TOL * abs(valor) + 1e-9


def _lineas(tex: str) -> list[str]:
    t = tex.removeprefix(r"\begin{gathered}").removesuffix(r"\end{gathered}")
    return [x.strip() for x in t.split(r" \\ ")]


def _componentes(trozo: str) -> list[str]:
    """``\\left(a,\\ b\\right)`` → [a, b] (comas de nivel superior); otro → [trozo]."""
    t = trozo.strip()
    if not (t.startswith(r"\left(") and t.endswith(r"\right)")):
        return [t]
    dentro = t[len(r"\left("):-len(r"\right)")]
    partes, nivel, actual = [], 0, ""
    i = 0
    while i < len(dentro):
        if dentro.startswith(r"\left", i):
            nivel += 1
        elif dentro.startswith(r"\right", i):
            nivel -= 1
        c = dentro[i]
        if c in "{":
            nivel += 1
        elif c in "}":
            nivel -= 1
        if c == "," and nivel == 0:
            partes.append(actual)
            actual = ""
            i += 1
            continue
        actual += c
        i += 1
    partes.append(actual)
    if len(partes) == 1:
        return [t]
    return [p.replace(r"\ ", " ").strip() for p in partes]


def test_oraculo_sustitucion_numerica(pasos):
    sympy = pytest.importorskip("sympy")
    pytest.importorskip("antlr4")
    from sympy.parsing.latex import parse_latex

    def numero(trozo: str):
        # «E» es la energía en Física: el número e (\mathrm{e}) se lee aparte
        t = trozo.replace(r"\mathrm{e}", r"\exp(1)")
        t = _normaliza(t.replace(r"\times", r"\cdot"))
        # grados → radianes después de normalizar (paréntesis simples: «\tan (…)»)
        t = _GRADOS.sub(r"{(\1 \\cdot \\frac{\\pi}{180})}", t)
        try:
            s = parse_latex(t)
        except Exception:  # noqa: BLE001 - lo que sympy no lee no se comprueba (se cuenta aparte)
            return None
        if not isinstance(s, sympy.Expr):
            return None
        s = s.subs({sympy.Symbol("pi"): sympy.pi})
        if s.free_symbols:
            return None
        return complex(s.evalf(30))

    comprobadas, cancelacion, falsos = 0, 0, []
    for op, _, p in pasos:
        for linea in _lineas(p.latex or ""):
            if r"\text{" in linea or r"\Longrightarrow" in linea:
                continue
            trozos = _SEP.split(linea)
            if len(trozos) < 3:
                continue
            final = _UNIDAD.sub("", trozos[-1]).strip()
            grados = final.endswith(r"^{\circ}")
            final = final.removesuffix(r"^{\circ}")
            esperado = _componentes(final)
            vals = [numero(c) for c in esperado]
            if grados and all(v is not None for v in vals):
                # un ángulo en grados: los trozos (arcsen…) lo dan en radianes
                vals = [v * 3.141592653589793 / 180 for v in vals]
            if any(v is None for v in vals):
                falsos.append(f"{op}: el valor final no se lee: {linea}")
                continue
            hubo = False
            for trozo in trozos[1:-1]:
                comps = _componentes(trozo)
                if len(comps) != len(vals):
                    continue
                leidos = [numero(c) for c in comps]
                if any(v is None for v in leidos):
                    continue
                hubo = True
                escala = _escala(trozo)
                cancelacion += any(abs(b) < TOL * escala for b in vals)
                if any(abs(a - b) > _tolerancia(b, escala) for a, b in zip(leidos, vals)):
                    falsos.append(f"{op}: {p.rule}: {linea}  ({leidos} ≠ {vals})")
            comprobadas += hubo
    print(f"oráculo Física-A: {comprobadas} líneas comprobadas"
          f" ({cancelacion} trozos con tolerancia de cancelación)")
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


def test_escala_de_los_datos():
    assert _escala(r"\arccos\frac{0.7778}{1.556}") == 1.556
    assert _escala(r"\sqrt{v_{0}^{2}} + 3.5^{2} \cdot 2") == 3.5
    assert _escala(r"9.81 \cdot \left(\frac{6.371 \times 10^{6}}{2}\right)") == 6.371e6
