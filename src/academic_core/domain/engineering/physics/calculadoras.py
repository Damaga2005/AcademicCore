# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Registro central de operaciones y despachador.

Punto de entrada unificado:
  calcular(peticion: PeticionFisica | dict) -> ResultadoFisica
"""

from __future__ import annotations

from typing import Any, Callable

from academic_core.domain.engineering.mathlab.trace import Trace
from academic_core.domain.engineering.physics import (
    cinematica,
    colisiones,
    dinamica,
    energia,
    errores,
    momento_cinetico,
    oscilaciones,
    sistema_particulas,
    solido_rigido,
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

    # 2. Dinámica de Newton
    "leyes_newton": dinamica.leyes_newton,
    "gravedad_efectiva": dinamica.gravedad_efectiva,
    "cuna_sin_rozamiento": dinamica.cuna_sin_rozamiento,
    "friccion_viscosa_1d": dinamica.friccion_viscosa_1d,
    "impulso_y_momento_lineal": dinamica.impulso_y_momento_lineal,

    # 3. Momento Cinético y Fuerzas Centrales
    "momento_cinetico_particula": momento_cinetico.momento_cinetico_particula,
    "momento_fuerza_y_fuerzas_centrales": momento_cinetico.momento_fuerza_y_fuerzas_centrales,
    "rotacion_radio_variable": momento_cinetico.rotacion_radio_variable,

    # 4. Trabajo, Potencia y Conservación de Energía
    "trabajo_y_potencia": energia.trabajo_y_potencia,
    "trabajo_circulacion_poligonal": energia.trabajo_circulacion_poligonal,
    "analisis_pozo_potencial_1d": energia.analisis_pozo_potencial_1d,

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

    # 8. Dinámica de Sólido Rígido y Rodadura (UPC Tema B.2)
    "momento_inercia_geometrias": solido_rigido.momento_inercia_geometrias,
    "teorema_steiner": solido_rigido.teorema_steiner,
    "momento_inercia_compuesto": solido_rigido.momento_inercia_compuesto,
    "rodadura_rueda": solido_rigido.rodadura_rueda,
    "rodadura_billar": solido_rigido.rodadura_billar,
    "rodadura_plano_inclinado": solido_rigido.rodadura_plano_inclinado,

    # 9. Conservación de Energía y Colisiones (UPC Tema B.3)
    "teorema_konig_energia": colisiones.teorema_konig_energia,
    "energia_solido_rodante": colisiones.energia_solido_rodante,
    "colision_dos_cuerpos_1d": colisiones.colision_dos_cuerpos_1d,
    "colision_masa_pesada": colisiones.colision_masa_pesada,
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
