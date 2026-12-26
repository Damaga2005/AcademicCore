# SPDX-License-Identifier: MIT
"""Los segundos caminos de los modos secundarios: se aplican a algún ejemplo, coinciden y notan un error del 1 %."""

import copy
import math

import pytest

from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics import segundo_camino as S
from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular
from academic_core.domain.circuits.physics.unidades_declaradas import completar
from academic_core.domain.circuits.physics.variantes import casos, datos

CAMINOS = [(op, camino) for op, lista in S.MODOS.items() for camino in lista]


def _aplicables(op, camino):
    for caso in [v for v, _ in casos(op)] or [""]:
        r = calcular({"operacion": op, "entrada": datos(op, caso)})
        try:
            S._compara(camino, r.entrada, r.valores)
        except S._NO_APLICABLE:
            continue
        yield caso, r


@pytest.mark.parametrize("op, camino", CAMINOS, ids=lambda x: x if isinstance(x, str) else x[0].__name__)
def test_coincide_y_nota_un_error_del_uno_por_ciento(op, camino):
    vistos = 0
    for caso, r in _aplicables(op, camino):
        vistos += 1
        assert S._compara(camino, r.entrada, r.valores)[1] == [], caso
        assert r.sello.verdict == VERIFIED, caso
        for clave, valor in camino[0](r.entrada, r.valores).items():
            if not valor:
                continue
            mal = copy.deepcopy(r.valores)
            *ruta, ultima = clave.split(".")
            nodo = mal
            for k in ruta:
                nodo = nodo[k]
            nodo[ultima] *= 1.01
            assert S._compara(camino, r.entrada, mal)[1], (caso, clave)
    assert vistos, "ningún ejemplo usa esta comprobación"


def test_si_no_coincide_no_se_da_por_verificado():
    r = calcular({"operacion": "forca_lorentz_particula_i_fil", "entrada": datos("forca_lorentz_particula_i_fil", "fil")})
    malo = S.aplicar("forca_lorentz_particula_i_fil", Seal(NUMERIC_ONLY, "x", ""), r.entrada, {**r.valores, "F_modul_N": 2 * r.valores["F_modul_N"]})
    assert malo.verdict == NUMERIC_ONLY and "no coincide en F_modul_N" in malo.detail


def test_la_unidad_no_se_lee_de_un_simbolo():
    """«aumento_lateral_m» no son metros, ni «nucleos_restantes_N» newtons, ni la s de la desviación típica segundos."""
    u = completar(dict.fromkeys(("aumento_lateral_m", "nucleos_restantes_N", "desviacion_estandar_s", "constante_elastica_k_N_m", "altura_m"), 1.0), {})
    assert u == {"aumento_lateral_m": "1", "nucleos_restantes_N": "1", "desviacion_estandar_s": "según los datos", "constante_elastica_k_N_m": "N/m", "altura_m": "m"}


def test_seidel_con_datos_que_pierden_precision_ni_verifica_ni_acusa():
    from academic_core.domain.circuits.physics import seidel
    from academic_core.domain.circuits.physics.muestras import MUESTRAS
    e = copy.deepcopy(MUESTRAS["seidel_desde_geometria"])
    e["radios_m"][0] *= 1e-6
    s = seidel._Sistema(e)
    t = s.traza()
    assert not s.cuadra(t, 0.0) and s.veredicto(t, 0.0, False) == NUMERIC_ONLY
    s = seidel._Sistema(MUESTRAS["seidel_desde_geometria"])
    t = s.traza()
    t["sumas"][0] *= 1.5
    assert s.veredicto(t, 0.0, s.cuadra(t, 0.0)) == DISCREPANT


#: Los ejemplos que salen de la fórmula sin que nada los compruebe por otro camino, y por qué. Uno nuevo que
#: aparezca aquí sin apuntarlo es una comprobación perdida; uno que sobre, una ganada.
SIN_COMPROBAR = {
    ("gas_ideal_estado", "presion"): "p·V = n·R·T: una sola ecuación",
    ("gas_ideal_estado", "volumen"): "p·V = n·R·T: una sola ecuación",
    ("gas_ideal_estado", "temperatura"): "p·V = n·R·T: una sola ecuación",
    ("entropia_boltzmann", "microestados"): "definición: S = k·ln Ω",
    ("ciclos_termicos_avanzados", "rankine"): "restas de entalpías dadas",
    ("aleta_e_intercambiador_cruzado", "ntu_cruzado"): "fórmula ajustada; al lado va la serie exacta",
    ("perdida_carga_darcy", "turbulento"): "definición de Darcy con f dado",
    ("singularidades_campos_electrostaticos", "esfera"): "dentro de la esfera el campo es cero",
    ("moment_dipolar_magnetic_i_efecte_hall", "efecte_hall"): "I·B/(q·n·t): una sola ecuación",
    ("magnetisme_materia_susceptibilitat_curie", "superconductor_meissner"): "χ = −1 por definición",
    ("transitori_circuit_rl_i_superconductivitat", "fluxo_superconductor"): "cuanto de flujo h/2e: una constante",
    ("antena_dipol_radiacio_i_espectre", "patro_angular_dipol"): "sen²θ/r² a partir del máximo dado",
    ("instrumentos_opticos_aumentos", "lupa"): "depende del convenio del aumento",
    ("actividad_optica", ""): "definición: α = [α]·l·c",
    ("calculadora_fisica_nuclear_i_particules", "reaccion_nuclear"): "suma de masas dadas",
    ("contacto_metal_semiconductor", "p"): "resta de energías dadas",
    ("degeneracion_sistema_cuantico", "hidrogenoide_con_espin"): "cuenta exacta de estados",
    ("degeneracion_sistema_cuantico", "oscilador_3d_isotropo"): "cuenta exacta de estados",
    ("degeneracion_sistema_cuantico", "rotor_rigido"): "cuenta exacta de estados",
    ("degeneracion_sistema_cuantico", "caja_3d_cubica"): "cuenta exacta de estados",
    ("secciones_eficaces_235u_evaluadas", ""): "valor leído de una tabla",
    ("calculadora_medis_amb_perdues_general", "muro_estratificado_d"): "una sola pasada, como los problemas oficiales; al lado va con rebotes",
}


def test_los_que_no_se_comprueban_estan_apuntados():
    vistos = set()
    for op in OPERACIONES:
        for caso in [v for v, _ in casos(op)] or [""]:
            if calcular({"operacion": op, "entrada": datos(op, caso)}).sello.verdict != VERIFIED:
                vistos.add((op, caso))
    assert vistos == set(SIN_COMPROBAR)


@pytest.mark.parametrize("perfil, media", [("sech", lambda u: 1 / math.cosh(u)), ("sech2", lambda u: 1 / math.cosh(u) ** 2)])
def test_la_anchura_de_un_pulso_sech_es_la_exacta(perfil, media):
    """Antes, 2,62 y 1,76 redondeados: la potencia de pico salía un 0,5 % y un 0,2 % fuera."""
    v = calcular({"operacion": "ona_pulsada_parametres_i_fwhm", "entrada": datos("ona_pulsada_parametres_i_fwhm", "gaussia") | {"perfil": perfil}}).valores
    assert media(v["T_fwhm_s"] / 2 / v["T0_s"]) == pytest.approx(0.5, rel=1e-12)
    area = sum(media(-40 + 80 * (i + 0.5) / 20000) for i in range(20000)) * 80 / 20000
    assert v["energia_pols_J"] == pytest.approx(v["potencia_pic_W"] * v["T0_s"] * area, rel=1e-9)
