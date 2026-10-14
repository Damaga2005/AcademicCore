# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Registro central de operaciones y despachador.

Punto de entrada unificado:
  calcular(peticion: PeticionFisica | dict) -> ResultadoFisica
"""

from __future__ import annotations

from typing import Any, Callable

from academic_core.domain.engineering.mathlab.trace import Trace
from academic_core.domain.engineering.physics import (
    capacitat,
    cinematica,
    colisiones,
    dinamica,
    electrostatica,
    energia,
    errores,
    estadistica_termica,
    momento_cinetico,
    oscilaciones,
    sistema_particulas,
    solido_rigido,
    termodinamica,
    transferencia_calor,
)
from academic_core.domain.engineering.physics.contrato import (
    PeticionFisica,
    ResultadoFisica,
    error,
)

OPERACIONES: dict[str, Callable[[dict[str, Any], Trace], dict[str, Any]]] = {
    # 1. Cinemática
    "analisis_datos_discretos_1d": cinematica.analisis_datos_discretos_1d,
    "integrar_aceleracion_1d": cinematica.integrar_aceleracion_1d,
    "componentes_intrinsecas": cinematica.componentes_intrinsecas,
    "movimiento_relativo_rotatorio": cinematica.movimiento_relativo_rotatorio,
    "cinematica_polar": cinematica.cinematica_polar,
    "cruce_rio_relativo": cinematica.cruce_rio_relativo,

    # 2. Dinámica de Newton
    "leyes_newton": dinamica.leyes_newton,
    "gravedad_efectiva": dinamica.gravedad_efectiva,
    "cuna_sin_rozamiento": dinamica.cuna_sin_rozamiento,
    "friccion_viscosa_1d": dinamica.friccion_viscosa_1d,
    "impulso_y_momento_lineal": dinamica.impulso_y_momento_lineal,
    "curva_peraltada_rozamiento": dinamica.curva_peraltada_rozamiento,
    "escalera_apoyada_estatica": dinamica.escalera_apoyada_estatica,

    # 3. Momento Cinético y Fuerzas Centrales
    "momento_cinetico_particula": momento_cinetico.momento_cinetico_particula,
    "momento_fuerza_y_fuerzas_centrales": momento_cinetico.momento_fuerza_y_fuerzas_centrales,
    "rotacion_radio_variable": momento_cinetico.rotacion_radio_variable,

    # 4. Trabajo, Potencia y Conservación de Energía
    "trabajo_y_potencia": energia.trabajo_y_potencia,
    "trabajo_circulacion_poligonal": energia.trabajo_circulacion_poligonal,
    "analisis_pozo_potencial_1d": energia.analisis_pozo_potencial_1d,
    "pendulo_vertical_huygens": energia.pendulo_vertical_huygens,
    "despegue_cupula_esferica": energia.despegue_cupula_esferica,
    "potencial_lennard_jones": energia.potencial_lennard_jones,
    "talud_cilindrico_despegue": energia.talud_cilindrico_despegue,

    # 5. Oscilaciones y Resonancia
    "oscilador_armonico_simple": oscilaciones.oscilador_armonico_simple,
    "oscilador_amortiguado": oscilaciones.oscilador_amortiguado,
    "oscilador_forzado_estacionario": oscilaciones.oscilador_forzado_estacionario,

    # 6. Metrología y Errores Experimentales
    "propagacion_errores": errores.propagacion_errores,
    "estadistica_experimental": errores.estadistica_experimental,

    # 7. Sistemas de Partículas y Centro de Masas (UPC Tema B.1)
    "centro_de_masas_discreto": sistema_particulas.centro_de_masas_discreto,
    "centro_de_masas_continuo": sistema_particulas.centro_de_masas_continuo,
    "momento_cinetico_sistema": sistema_particulas.momento_cinetico_sistema,
    "masa_reducida_y_dos_cuerpos": sistema_particulas.masa_reducida_y_dos_cuerpos,
    "centro_masas_barra_no_uniforme": sistema_particulas.centro_masas_barra_no_uniforme,

    # 8. Dinámica de Sólido Rígido y Rodadura (UPC Tema B.2)
    "momento_inercia_geometrias": solido_rigido.momento_inercia_geometrias,
    "teorema_steiner": solido_rigido.teorema_steiner,
    "momento_inercia_compuesto": solido_rigido.momento_inercia_compuesto,
    "rodadura_rueda": solido_rigido.rodadura_rueda,
    "rodadura_billar": solido_rigido.rodadura_billar,
    "rodadura_plano_inclinado": solido_rigido.rodadura_plano_inclinado,
    "frenado_zapata_cilindro": solido_rigido.frenado_zapata_cilindro,
    "atwood_con_inercia_polea": solido_rigido.atwood_con_inercia_polea,
    "cilindro_deslizamiento_a_rodadura": solido_rigido.cilindro_deslizamiento_a_rodadura,

    # 9. Conservación de Energía y Colisiones (UPC Tema B.3)
    "teorema_konig_energia": colisiones.teorema_konig_energia,
    "energia_solido_rodante": colisiones.energia_solido_rodante,
    "colision_dos_cuerpos_1d": colisiones.colision_dos_cuerpos_1d,
    "colision_masa_pesada": colisiones.colision_masa_pesada,
    "choque_con_muelle_1d": colisiones.choque_con_muelle_1d,

    # 10. Principio Cero y Transferencia de Calor (UPC Tema C.2)
    "equilibrio_termico_contacto": transferencia_calor.equilibrio_termico_contacto,
    "conduccion_termica_fourier": transferencia_calor.conduccion_termica_fourier,
    "conduccion_cilindrica_transitorio": transferencia_calor.conduccion_cilindrica_transitorio,
    "radiacion_stefan_boltzmann": transferencia_calor.radiacion_stefan_boltzmann,
    "ley_desplazamiento_wien": transferencia_calor.ley_desplazamiento_wien,
    "conveccion_termica": transferencia_calor.conveccion_termica,

    # 11. Termodinámica Clásica y Procesos de Gases Ideales (UPC Temas C.1, C.3, C.4, C.5)
    "gas_ideal_estado": termodinamica.gas_ideal_estado,
    "equiparticion_energia_gas": termodinamica.equiparticion_energia_gas,
    "proceso_termodinamico": termodinamica.proceso_termodinamico,
    "ciclo_carnot": termodinamica.ciclo_carnot,
    "ciclo_otto": termodinamica.ciclo_otto,
    "oscilaciones_piston_gas": termodinamica.oscilaciones_piston_gas,

    # 12. Entropía y Mecánica Estadística de Maxwell-Boltzmann (UPC Temas C.5, C.6)
    "variacion_entropia_gas_ideal": estadistica_termica.variacion_entropia_gas_ideal,
    "entropia_boltzmann": estadistica_termica.entropia_boltzmann,
    "distribucion_maxwell_boltzmann_velocidades": estadistica_termica.distribucion_maxwell_boltzmann_velocidades,
    "distribucion_maxwell_boltzmann_energias": estadistica_termica.distribucion_maxwell_boltzmann_energias,
    "atmosfera_barometrica_distribucion": estadistica_termica.atmosfera_barometrica_distribucion,
    "niveles_poblacion_boltzmann": estadistica_termica.niveles_poblacion_boltzmann,

    # 13. Electrostática y Potencial Eléctrico (UPC / Tipler Cap. 23)
    "canvi_base_cilindriques_esferiques": electrostatica.canvi_base_cilindriques_esferiques,
    "dipol_electric_eixos": electrostatica.dipol_electric_eixos,
    "potencial_sistema_carregues_puntuals": electrostatica.potencial_sistema_carregues_puntuals,
    "energia_electrostica_sistema_puntual": electrostatica.energia_electrostica_sistema_puntual,
    "potencial_distribucions_continues_canoniques": electrostatica.potencial_distribucions_continues_canoniques,
    "equilibri_conductors_esferics_connectats": electrostatica.equilibri_conductors_esferics_connectats,
    "ruptura_dielectrica_van_der_graaff": electrostatica.ruptura_dielectrica_van_der_graaff,

    # 14. Capacidad, Condensadores y Dieléctricos (UPC / Tipler Cap. 24)
    "capacitat_geometries_fonamentals": capacitat.capacitat_geometries_fonamentals,
    "energia_densitat_i_forca_condensador": capacitat.energia_densitat_i_forca_condensador,
    "associacio_condensadors_circuits": capacitat.associacio_condensadors_circuits,
    "reconnexio_condensadors_dissipacio": capacitat.reconnexio_condensadors_dissipacio,
    "condensador_amb_dielectric_polaritzacio": capacitat.condensador_amb_dielectric_polaritzacio,
    "indicador_capacitiu_combustible": capacitat.indicador_capacitiu_combustible,
}


def calcular(peticion: PeticionFisica | dict[str, Any]) -> ResultadoFisica:
    """Ejecuta una operación del laboratorio de física bajo el contrato unificado."""
    if isinstance(peticion, dict):
        op = peticion.get("operacion", "")
        entrada = peticion.get("entrada", {})
        convenciones = peticion.get("convenciones", {})
        nivel = peticion.get("nivel_detalle", "paso")
        peticion_obj = PeticionFisica(operacion=op, entrada=entrada, convenciones=convenciones, nivel_detalle=nivel)
    else:
        peticion_obj = peticion

    op = peticion_obj.operacion
    if op not in OPERACIONES:
        raise error("UNKNOWN_OPERATION", f"Operación física «{op}» no encontrada en el catálogo")

    fn = OPERACIONES[op]
    traza = Trace(level=peticion_obj.nivel_detalle)

    res = fn(peticion_obj.entrada, traza)

    return ResultadoFisica(
        operacion=op,
        valores=res.get("valores", {}),
        unidades=res.get("unidades", {}),
        traza=traza,
        sello=res.get("sello"),
        hipotesis=tuple(res.get("hipotesis", ())),
        grafica=res.get("grafica"),
        avisos=tuple(res.get("avisos", ())),
    )
