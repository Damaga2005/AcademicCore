# SPDX-License-Identifier: MIT
"""Qué esquema corresponde a cada operación y cómo obtenerlo.

El dibujo se genera con los datos del enunciado y los resultados del motor; si la operación no tiene
esquema, o sus datos no admiten uno honesto, no se dibuja nada.
"""

from __future__ import annotations

from typing import Any, Callable

from academic_core.domain.circuits.physics import esquemas_calculo as calculo
from academic_core.domain.circuits.physics import esquemas_circuitos as circuitos
from academic_core.domain.circuits.physics import esquemas_fluidos as fluidos
from academic_core.domain.circuits.physics import esquemas_materia as materia
from academic_core.domain.circuits.physics import esquemas_mecanica as mecanica
from academic_core.domain.circuits.physics import esquemas_movimiento as movimiento
from academic_core.domain.circuits.physics import esquemas_ondas as ondas
from academic_core.domain.circuits.physics import esquemas_optica as optica
from academic_core.domain.circuits.physics import esquemas_orbitas_iman as iman
from academic_core.domain.circuits.physics import esquemas_termo_campos as termo
from academic_core.domain.circuits.physics.esquemas_lienzo import Esquema

ESQUEMAS: dict[str, Callable[[dict[str, Any], dict[str, Any]], Esquema | None]] = {
    "cuna_sin_rozamiento": mecanica.cuna,
    "rodadura_plano_inclinado": mecanica.rodadura,
    "calculadora_dinamica_newton_general": mecanica.plano_dinamica,
    "colision_dos_cuerpos_1d": mecanica.colision_1d,
    "calculadora_sistemes_particules_colisions_general": mecanica.colision_sistemas,
    "choque_con_muelle_1d": mecanica.choque_muelle,
    "calculadora_cinematica_mru_mrua_parabolico": mecanica.parabola,
    "atwood_con_inercia_polea": mecanica.atwood,
    "viga_biapoyada_cargas": mecanica.viga,
    "escalera_apoyada_estatica": mecanica.escalera,
    "equilibrio_general_2d": mecanica.equilibrio,
    "leyes_newton": mecanica.newton,
    "calculadora_moviment_circular_mcu_mcua": mecanica.circular,
    "calculadora_lents_primes_i_dioptres": optica.lente,
    "calculadora_snell_reflexio_total": optica.snell,
    "incidencia_normal_dielectric_reflexio_transmissio": optica.incidencia_normal,
    "balanc_potencia_fem_bateria": circuitos.bateria,
    "maxima_transferencia_potencia": circuitos.maxima_potencia,
    "associacio_resistencies_xarxes": circuitos.resistencias,
    "associacio_condensadors_circuits": circuitos.condensadores,
    "lleis_kirchhoff_malles_nusos": circuitos.kirchhoff,
    "transitori_circuit_rc_carrega_descarrega": circuitos.rc,
    "transitori_circuit_rl_i_superconductivitat": circuitos.rl,
    "ciclo_carnot": termo.carnot_ts,
    "ciclo_otto": termo.otto,
    "proceso_termodinamico": termo.proceso,
    "conduccion_termica_fourier": termo.pared,
    "potencial_sistema_carregues_puntuals": termo.potencial_cargas,
    "multipolos_cargas_puntuales": termo.multipolos,
    "niveles_atomicos_hidrogenoides": termo.hidrogenoide,
    "calculadora_schrodinger_pou_i_tunel": termo.pozo_infinito,
    "oscilador_armonico_simple": ondas.oscilador,
    "oscilador_amortiguado": ondas.amortiguado,
    "calculadora_ones_estacionaries_tubs": ondas.tubo,
    "calculadora_doppler_acustic": ondas.doppler,
    "calculadora_interferencia_young_films": ondas.young,
    "calculadora_difraccio_fraunhofer_i_xarxes": ondas.red,
    "fibra_optica_parametros": ondas.fibra,
    "calculadora_polaritzacio_malus_brewster": ondas.brewster,
    "calculadora_hidrodinamica_bernoulli_poiseuille": fluidos.venturi,
    "calculadora_hidrostatica_arquimedes": fluidos.flotacion,
    "fuerza_hidrostatica_plana": fluidos.compuerta,
    "vasos_comunicantes_estratificados": fluidos.vasos,
    "intercambiador_calor_ntu": fluidos.intercambiador,
    "curva_peraltada_rozamiento": movimiento.peralte,
    "despegue_cupula_esferica": movimiento.cupula,
    "pendulo_vertical_huygens": movimiento.pendulo,
    "friccion_viscosa_1d": movimiento.frenado,
    "cruce_rio_relativo": movimiento.rio,
    "potencial_lennard_jones": movimiento.lennard_jones,
    "tensor_tensiones_2d": movimiento.mohr,
    "calculadora_maniobres_hohmann": iman.hohmann,
    "calculadora_gravitacio_kepler_orbites": iman.kepler,
    "moviment_carrega_camp_magnetic": iman.carga_en_campo,
    "selector_velocitats_wien": iman.selector,
    "espectrometre_masses_separacio_isotops": iman.espectrometro,
    "forca_entre_fils_paral_lels_i_balanca_corrent": iman.hilos,
    "fem_moviment_vareta_rails_frenat": iman.varilla,
    "calculadora_radiacio_cos_negre_planck": materia.cuerpo_negro,
    "fracciones_fase_palanca": materia.palanca,
}


def esquema(resultado) -> Esquema | None:
    """El dibujo físico de un resultado, o ``None``."""
    if resultado.operacion not in ESQUEMAS:
        return None
    dibuja = ESQUEMAS[resultado.operacion]
    try:
        return dibuja(resultado.entrada, resultado.valores)
    except (KeyError, ValueError, TypeError, ArithmeticError, IndexError):
        return None  # un modo de la operación sin esos datos: se queda sin dibujo


def vistas(resultado) -> list[tuple[str, Esquema]]:
    """Lo que se puede enseñar de un resultado: el dibujo, si lo hay, y el mapa del cálculo."""
    salida = []
    dibujo = esquema(resultado)
    if dibujo is not None:
        salida.append(("Dibujo", dibujo))
    mapa = calculo.mapa(resultado)
    if mapa is not None:
        salida.append(("Mapa del cálculo", mapa))
    return salida
