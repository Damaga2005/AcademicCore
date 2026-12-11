# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: inventario reconciliado operacion -> requisito PHY (oleada 1).

Fuente de datos del inventario de la primera fase del spec (§9.37 paso 1
y §9.45.1): cada operacion registrada se enlaza a su requisito PHY
primario de las tablas §9.26/§9.36 de PHYSICS_LAB.md. La tabla legible
generada vive en docs/labs/PHYSICS_INVENTARIO_PHY.md y una puerta de
test exige que el mapa cubra exactamente el registro OPERACIONES.
"""

from __future__ import annotations

from academic_core.domain.circuits.physics.calculadoras import OPERACIONES

# Requisitos PHY estables de §9.26 y §9.36 (especificacion, no afirmacion de cobertura).
PHY_VALIDOS: frozenset[str] = frozenset({
    "PHY-CORE-001", "PHY-CORE-002", "PHY-CORE-003", "PHY-CORE-004",
    "PHY-MEC-001", "PHY-MEC-002", "PHY-MEC-003", "PHY-MEC-004", "PHY-MEC-005", "PHY-MEC-006",
    "PHY-GRA-001", "PHY-FLU-001", "PHY-FLU-002",
    "PHY-ELC-001", "PHY-ELC-002", "PHY-ELC-003", "PHY-COR-001",
    "PHY-MAG-001", "PHY-IND-001", "PHY-MAX-001", "PHY-MAX-002",
    "PHY-WAV-001", "PHY-WAV-002", "PHY-ACU-001",
    "PHY-TER-001", "PHY-TER-002", "PHY-CAL-001", "PHY-STA-001",
    "PHY-OPT-001", "PHY-OPT-002", "PHY-QNT-001", "PHY-ATM-001",
    "PHY-NUC-001", "PHY-PAR-001", "PHY-REL-001", "PHY-MAT-001",
    "PHY-EXP-001", "PHY-EXP-002", "PHY-CMP-001", "PHY-CMP-002",
    "PHY-VIS-001", "PHY-VIS-002", "PHY-VIS-003", "PHY-VIS-004",
    "PHY-VIS-005", "PHY-VIS-006", "PHY-VIS-007",
    "PHY-ACA-001", "PHY-ACA-002", "PHY-INT-001",
    "PHY-MAT-002", "PHY-MAT-003", "PHY-MAT-004", "PHY-MAT-005",
    "PHY-SEM-001", "PHY-SEM-002", "PHY-SEM-003", "PHY-SEM-004", "PHY-SEM-005",
    "PHY-FAB-001", "PHY-FAB-002", "PHY-FAB-003", "PHY-FAB-004", "PHY-FAB-005",
    "PHY-DEV-001", "PHY-DEV-002",
    "PHY-PHO-001", "PHY-PHO-002", "PHY-PHO-003", "PHY-PHO-004",
    "PHY-INT-002", "PHY-INT-003",
})

_POR_MODULO: dict[str, str] = {
    "cinematica": "PHY-MEC-001",
    "cinematica_elemental": "PHY-MEC-001",
    "dinamica": "PHY-MEC-003",
    "momento_cinetico": "PHY-MEC-005",
    "energia": "PHY-MEC-004",
    "oscilaciones": "PHY-WAV-001",
    "errores": "PHY-EXP-001",
    "sistema_particulas": "PHY-MEC-005",
    "solido_rigido": "PHY-MEC-006",
    "colisiones": "PHY-MEC-005",
    "transferencia_calor": "PHY-CAL-001",
    "termodinamica": "PHY-TER-001",
    "estadistica_termica": "PHY-TER-002",
    "gravitacio_i_fluids": "PHY-GRA-001",
    "camp_gravitatori": "PHY-GRA-001",
    "electrostatica": "PHY-ELC-001",
    "capacitat": "PHY-ELC-003",
    "corrent_continu": "PHY-COR-001",
    "camp_magnetic": "PHY-MAG-001",
    "fonts_camp_magnetic": "PHY-MAG-001",
    "induccio_magnetica": "PHY-IND-001",
    "maxwell_ones": "PHY-MAX-001",
    "medis_dielectrics_magnetics": "PHY-ELC-002",
    "electromagnetisme_canonico": "PHY-ELC-001",
    "electromagnetisme_motor": "PHY-ELC-001",
    "ones_electromagnetiques_motor": "PHY-MAX-002",
    "ones_electromagnetiques_cw": "PHY-MAX-002",
    "ones_electromagnetiques_pulsades": "PHY-MAX-002",
    "guies_dones_i_incidencia": "PHY-MAX-002",
    "medis_amb_perdues": "PHY-MAX-002",
    "acustica_ones": "PHY-WAV-002",
    "vibracions_ones_optica": "PHY-WAV-001",
    "optica_geometrica_abcd": "PHY-OPT-001",
    "optica_ondulatoria": "PHY-OPT-002",
    "cuantica_estat_solid": "PHY-QNT-001",
    "relativitat_nuclear_particules": "PHY-REL-001",
}
_EXCEPCIONES: dict[str, str] = {
    "gravedad_efectiva": "PHY-GRA-001",
    "escalera_apoyada_estatica": "PHY-MEC-002",
    "ciclo_carnot": "PHY-TER-002",
    "ciclo_otto": "PHY-TER-002",
    "distribucion_maxwell_boltzmann_velocidades": "PHY-STA-001",
    "distribucion_maxwell_boltzmann_energias": "PHY-STA-001",
    "atmosfera_barometrica_distribucion": "PHY-STA-001",
    "niveles_poblacion_boltzmann": "PHY-STA-001",
    "calculadora_hidrostatica_arquimedes": "PHY-FLU-001",
    "calculadora_hidrodinamica_bernoulli_poiseuille": "PHY-FLU-001",
    "equilibri_conductors_esferics_connectats": "PHY-ELC-002",
    "ruptura_dielectrica_van_der_graaff": "PHY-ELC-002",
    "ona_electromagnetica_plana_relacions": "PHY-MAX-002",
    "vector_poynting_i_intensitat": "PHY-MAX-002",
    "pressio_radiacio_i_propulsio_fotonica": "PHY-MAX-002",
    "antena_dipol_radiacio_i_espectre": "PHY-MAX-002",
    "calculadora_conductors_i_capacitat_general": "PHY-ELC-002",
    "calculadora_magnetostatica_corrents_general": "PHY-MAG-001",
    "calculadora_induccio_i_acoblament_general": "PHY-IND-001",
    "calculadora_poynting_i_medis_general": "PHY-MAX-002",
    "calculadora_electromagnetisme_canonico_pau": "PHY-ELC-001",
    "esferes_conductores_closca_connexio_terra": "PHY-ELC-002",
    "densitat_volum_no_uniforme_esfera_cilindre": "PHY-ELC-001",
    "distribucio_lineal_no_uniforme_arc_varetes": "PHY-ELC-001",
    "potencial_polinomic_i_flux_cub": "PHY-ELC-001",
    "fil_indefinit_espira_rectangular_forca_i_fem": "PHY-IND-001",
    "solenoide_amb_espira_giratoria_acoblament": "PHY-IND-001",
    "espira_poligonal_regular_biot_savart": "PHY-MAG-001",
    "ona_electromagnetica_propagacio_arbitraria": "PHY-MAX-002",
    "conductor_bimetal_lic_coaxial_paral_lel": "PHY-COR-001",
    "cable_coaxial_energia_magnetica_densitat": "PHY-IND-001",
    "cable_coaxial_poynting_dissipacio": "PHY-MAX-002",
    "cilindre_corrent_azimutal_faraday_poynting": "PHY-MAX-002",
    "calculadora_polaritzacio_i_cascada_retardadors": "PHY-OPT-002",
    "multiples_reflexions_slab_dielectric": "PHY-OPT-002",
    "transformacio_camps_coordenades_curvilinies": "PHY-MAX-001",
    "descomposicio_vectorial_i_projeccio": "PHY-MAX-001",
    "difraccio_obertura_i_criteri_ona_plana": "PHY-OPT-002",
    "calculadora_acustica_i_decibels": "PHY-ACU-001",
    "calculadora_doppler_acustic": "PHY-ACU-001",
    "calculadora_semiconductors_fermi_i_dopatge": "PHY-MAT-001",
    "viga_biapoyada_cargas": "PHY-MEC-002",
    "elasticidad_deformacion": "PHY-FLU-001",
    "exergia_flujo_gas_ideal": "PHY-TER-002",
    "fibra_optica_parametros": "PHY-PHO-002",
    "semiconductor_canonico": "PHY-MAT-001",
    "banda_parabolica_dos": "PHY-SEM-001",
    "transporte_semiconductor_canonico": "PHY-SEM-004",
    "union_pn_canonica": "PHY-DEV-001",
    "heterounion_bandas": "PHY-SEM-005",
    "recombinacion_srh": "PHY-SEM-004",
    "contacto_metal_semiconductor": "PHY-SEM-005",
    "fibra_dispersion_modal": "PHY-PHO-002",
    "enlace_optico_modulado": "PHY-PHO-001",
    "equilibrio_general_3d": "PHY-MEC-002",
    "tensor_inercia_rotacion_3d": "PHY-MEC-006",
    "precesion_y_rotacion_libre": "PHY-MEC-006",
    "fuerza_hidrostatica_plana": "PHY-FLU-001",
    "perdida_carga_darcy": "PHY-FLU-002",
    "elasticidad_poisson_corte": "PHY-FLU-001",
    "destruccion_exergia_proceso": "PHY-TER-002",
    "osciladores_acoplados_modos_normales": "PHY-WAV-001",
    "batidos_ondas": "PHY-ACU-001",
    "aleta_e_intercambiador_cruzado": "PHY-CAL-001",
    "ondas_dispersion_viga": "PHY-WAV-002",
    "acustica_potencia_directividad": "PHY-ACU-001",
    "instrumentos_opticos_aumentos": "PHY-OPT-001",
    "aberracion_esferica_lente": "PHY-OPT-001",
    "potenciales_gauge": "PHY-MAX-001",
    "superconductor_criticos": "PHY-MAT-004",
    "equilibrio_general_2d": "PHY-MEC-002",
    "ciclos_termicos_avanzados": "PHY-TER-002",
    "cambio_fase_energia": "PHY-TER-001",
    "intercambiador_calor_ntu": "PHY-CAL-001",
    "ondas_dispersion_viga": "PHY-WAV-002",
    "acustica_potencia_directividad": "PHY-ACU-001",
    "instrumentos_opticos_aumentos": "PHY-OPT-001",
    "superconductor_criticos": "PHY-MAT-004",
    "mareas_potencial_efectivo": "PHY-GRA-001",
    "calculadora_fisica_nuclear_i_particules": "PHY-NUC-001",
    "calculadora_cinematica_mru_mrua_parabolico": "PHY-MEC-001",
    "calculadora_moviment_circular_mcu_mcua": "PHY-MEC-001",
    "calculadora_cinematica_general_3d": "PHY-MEC-001",
    "calculadora_dinamica_newton_general": "PHY-MEC-003",
    "calculadora_energia_pozo_potencial_general": "PHY-MEC-004",
    "calculadora_sistemes_particules_colisions_general": "PHY-MEC-005",
    "calculadora_solido_rigido_rodadura_general": "PHY-MEC-006",
    "calculadora_termodinamica_processos_cicles_general": "PHY-TER-001",
}


def _construir_mapa() -> dict[str, str]:
    mapa: dict[str, str] = {}
    for op, fn in OPERACIONES.items():
        if op in _EXCEPCIONES:
            continue
        modulo = fn.__module__.rsplit(".", 1)[-1]
        if modulo not in _POR_MODULO:
            raise ValueError(f"modulo sin familia PHY en el inventario: {modulo} ({op})")
        mapa[op] = _POR_MODULO[modulo]
    for op, phy in _EXCEPCIONES.items():
        if op in OPERACIONES:
            mapa[op] = phy
    return mapa


MAPA_PHY: dict[str, str] = _construir_mapa()


def phy_de_operacion(operacion: str) -> str:
    if operacion not in MAPA_PHY:
        raise KeyError(f"operacion sin asignacion PHY: {operacion!r}")
    return MAPA_PHY[operacion]


# Símbolos públicos no-operación, superficies UI y gates (oleada 1, §9.37 paso 1).

SIMBOLOS_PHY: dict[str, tuple[str, str]] = {
    "calculadoras.OPERACIONES": ("src/academic_core/domain/circuits/physics/calculadoras.py", "PHY-CORE-003"),
    "calculadoras.calcular": ("src/academic_core/domain/circuits/physics/calculadoras.py", "PHY-CORE-003"),
    "constantes.CATALOGO": ("src/academic_core/domain/circuits/physics/constantes.py", "PHY-CORE-002"),
    "constantes.Constante": ("src/academic_core/domain/circuits/physics/constantes.py", "PHY-CORE-002"),
    "constantes.VERSION": ("src/academic_core/domain/circuits/physics/constantes.py", "PHY-CORE-002"),
    "constantes.obtener": ("src/academic_core/domain/circuits/physics/constantes.py", "PHY-CORE-002"),
    "constantes.valor": ("src/academic_core/domain/circuits/physics/constantes.py", "PHY-CORE-002"),
    "contrato.CONTRACT_VERSION": ("src/academic_core/domain/circuits/physics/contrato.py", "PHY-CORE-003"),
    "contrato.normalizar_entradas": ("src/academic_core/domain/circuits/physics/contrato.py", "PHY-CORE-003"),
    "contrato.ModeloFisico": ("src/academic_core/domain/circuits/physics/contrato.py", "PHY-CORE-001"),
    "contrato.PeticionFisica": ("src/academic_core/domain/circuits/physics/contrato.py", "PHY-CORE-001"),
    "contrato.ResultadoFisica": ("src/academic_core/domain/circuits/physics/contrato.py", "PHY-CORE-003"),
    "contrato.angulo_rad": ("src/academic_core/domain/circuits/physics/contrato.py", "PHY-CORE-003"),
    "contrato.error": ("src/academic_core/domain/circuits/physics/contrato.py", "PHY-CORE-003"),
    "contrato.falta": ("src/academic_core/domain/circuits/physics/contrato.py", "PHY-CORE-003"),
    "contrato.num": ("src/academic_core/domain/circuits/physics/contrato.py", "PHY-CORE-003"),
    "contrato.num_en": ("src/academic_core/domain/circuits/physics/contrato.py", "PHY-CORE-003"),
    "contrato.req": ("src/academic_core/domain/circuits/physics/contrato.py", "PHY-CORE-003"),
    "contrato.unsupported": ("src/academic_core/domain/circuits/physics/contrato.py", "PHY-CORE-003"),
    "contrato.vector": ("src/academic_core/domain/circuits/physics/contrato.py", "PHY-CORE-003"),
    "corrector.Correccion": ("src/academic_core/domain/circuits/physics/corrector.py", "PHY-CORE-004"),
    "corrector.Diagnostico": ("src/academic_core/domain/circuits/physics/corrector.py", "PHY-CORE-004"),
    "corrector.diagnosticar": ("src/academic_core/domain/circuits/physics/corrector.py", "PHY-CORE-004"),
    "corrector.parse_unidad": ("src/academic_core/domain/circuits/physics/corrector.py", "PHY-CORE-004"),
    "enunciado.ACRONIMOS": ("src/academic_core/domain/circuits/physics/enunciado.py", "PHY-ACA-001"),
    "enunciado.ALIAS": ("src/academic_core/domain/circuits/physics/enunciado.py", "PHY-ACA-001"),
    "enunciado.BorradorEnunciado": ("src/academic_core/domain/circuits/physics/enunciado.py", "PHY-ACA-001"),
    "enunciado.Extraccion": ("src/academic_core/domain/circuits/physics/enunciado.py", "PHY-ACA-001"),
    "enunciado.Sugerencia": ("src/academic_core/domain/circuits/physics/enunciado.py", "PHY-ACA-001"),
    "enunciado.extraer_datos": ("src/academic_core/domain/circuits/physics/enunciado.py", "PHY-ACA-001"),
    "enunciado.proponer_borrador": ("src/academic_core/domain/circuits/physics/enunciado.py", "PHY-ACA-001"),
    "enunciado.proponer_borrador_apartados": ("src/academic_core/domain/circuits/physics/enunciado.py", "PHY-ACA-001"),
    "enunciado.recomendar_operaciones": ("src/academic_core/domain/circuits/physics/enunciado.py", "PHY-ACA-001"),
    "enunciado.recomendar_por_apartados": ("src/academic_core/domain/circuits/physics/enunciado.py", "PHY-ACA-001"),
    "errores.contar_cifras_significativas": ("src/academic_core/domain/circuits/physics/errores.py", "PHY-EXP-001"),
    "errores.formatear_cifra_error": ("src/academic_core/domain/circuits/physics/errores.py", "PHY-EXP-001"),
    "inventario.MAPA_PHY": ("src/academic_core/domain/circuits/physics/inventario.py", "PHY-ACA-002"),
    "inventario.PHY_VALIDOS": ("src/academic_core/domain/circuits/physics/inventario.py", "PHY-ACA-002"),
    "inventario.phy_de_operacion": ("src/academic_core/domain/circuits/physics/inventario.py", "PHY-ACA-002"),
    "latex_fisica.componentes": ("src/academic_core/domain/circuits/physics/latex_fisica.py", "PHY-VIS-001"),
    "latex_fisica.dato": ("src/academic_core/domain/circuits/physics/latex_fisica.py", "PHY-VIS-001"),
    "latex_fisica.ec": ("src/academic_core/domain/circuits/physics/latex_fisica.py", "PHY-VIS-001"),
    "latex_fisica.ec_vector": ("src/academic_core/domain/circuits/physics/latex_fisica.py", "PHY-VIS-001"),
    "latex_fisica.num": ("src/academic_core/domain/circuits/physics/latex_fisica.py", "PHY-VIS-001"),
    "latex_fisica.plantillas_cruz": ("src/academic_core/domain/circuits/physics/latex_fisica.py", "PHY-VIS-001"),
    "latex_fisica.plantillas_suma": ("src/academic_core/domain/circuits/physics/latex_fisica.py", "PHY-VIS-001"),
    "latex_fisica.sistema": ("src/academic_core/domain/circuits/physics/latex_fisica.py", "PHY-VIS-001"),
    "latex_fisica.texto": ("src/academic_core/domain/circuits/physics/latex_fisica.py", "PHY-VIS-001"),
    "latex_fisica.unidad": ("src/academic_core/domain/circuits/physics/latex_fisica.py", "PHY-VIS-001"),
    "latex_fisica.vector": ("src/academic_core/domain/circuits/physics/latex_fisica.py", "PHY-VIS-001"),
    "materiales.CATALOGO_MATERIALES": ("src/academic_core/domain/circuits/physics/materiales.py", "PHY-INT-002"),
    "materiales.MaterialCatalogo": ("src/academic_core/domain/circuits/physics/materiales.py", "PHY-INT-002"),
    "materiales.VERSION": ("src/academic_core/domain/circuits/physics/materiales.py", "PHY-INT-002"),
    "materiales.eg_ev": ("src/academic_core/domain/circuits/physics/materiales.py", "PHY-INT-002"),
    "materiales.obtener_material": ("src/academic_core/domain/circuits/physics/materiales.py", "PHY-INT-002"),
    "muestras.MUESTRAS": ("src/academic_core/domain/circuits/physics/muestras.py", "PHY-CORE-003"),
    "muestras.audita_laboratorio_fisica": ("src/academic_core/domain/circuits/physics/muestras.py", "PHY-CORE-003"),
    "unidades.a_si": ("src/academic_core/domain/circuits/physics/unidades.py", "PHY-CORE-002"),
    "unidades.convertir": ("src/academic_core/domain/circuits/physics/unidades.py", "PHY-CORE-002"),
    "unidades.parse_unidad": ("src/academic_core/domain/circuits/physics/unidades.py", "PHY-CORE-002"),
    "unidades.unidad_base_de_dimension": ("src/academic_core/domain/circuits/physics/unidades.py", "PHY-CORE-002"),
    "unidades.unidad_esperada_de_clave": ("src/academic_core/domain/circuits/physics/unidades.py", "PHY-CORE-002"),
}


UI_PHY: dict[str, tuple[str, str]] = {
    "ui/optoelectronica.CelulaSolarPanel": ("src/academic_core/ui/optoelectronica.py", "PHY-PHO-001"),
    "ui/optoelectronica.FotodetectorPanel": ("src/academic_core/ui/optoelectronica.py", "PHY-PHO-001"),
    "ui/optoelectronica.HeterounionPanel": ("src/academic_core/ui/optoelectronica.py", "PHY-DEV-001"),
    "ui/optoelectronica.LaserPanel": ("src/academic_core/ui/optoelectronica.py", "PHY-PHO-001"),
    "ui/optoelectronica.LedPanel": ("src/academic_core/ui/optoelectronica.py", "PHY-PHO-001"),
    "ui/physics_lab.BLOQUES_FISICA": ("src/academic_core/ui/physics_lab.py", "PHY-VIS-001"),
    "ui/physics_lab.PhysicsLabPanel": ("src/academic_core/ui/physics_lab.py", "PHY-ACA-001"),
    "ui/physics_lab.VisorTrazaFisica": ("src/academic_core/ui/physics_lab.py", "PHY-VIS-001"),
}


GATES_PHY: dict[str, tuple[str, str, str]] = {
    "GATE-F8H": ("docs/gates/GATE-F8H.md", "PHY-DEV-002", "Gate original F8-H; alcance exacto en el fichero del gate y en §9.38.1 del spec."),
    "GATE-F8I": ("docs/gates/GATE-F8I.md", "PHY-DEV-002", "Gate original F8-I; alcance exacto en el fichero del gate y en §9.38.1 del spec."),
    "GATE-F8J": ("docs/gates/GATE-F8J.md", "PHY-DEV-002", "Gate original F8-J; alcance exacto en el fichero del gate y en §9.38.1 del spec."),
    "GATE-F8K": ("docs/gates/GATE-F8K.md", "PHY-DEV-002", "MOSFET Level1/Shichman-Hodges, JFET cuadratico y diodos Zener/LED/Schottky/fotodiodo en DC; exclusiones originales (transitorio, capacitancias, ruido, BSIM/RF, dinamica optica, resistencias serie) en §9.38.1."),
}


# Simbolos de Circuits (semiconductores/optoelectronica): (fichero, PHY, CI-DEV, tests).
# Fuente: __all__ de cada modulo + filas CI-DEV de CIRCUITS_MATRIX.md; los
# tests sin fila en la matriz se localizaron por nombre en tests/.
CIRCUITS_SIMBOLOS_PHY: dict[str, tuple[str, str, str, str]] = {
    "fisica_semiconductores.DiagramaBandas": ("src/academic_core/domain/circuits/circuits/fisica_semiconductores.py", "PHY-SEM-001,PHY-DEV-001", "CI-DEV-07", "test_circuits_ci9_1_semiconductores.py"),
    "fisica_semiconductores.MATERIALES": ("src/academic_core/domain/circuits/circuits/fisica_semiconductores.py", "PHY-INT-002", "CI-DEV-01,CI-DEV-02", "test_circuits_ci9_1_semiconductores.py,test_circuits_ci9_ola38_semiconductores.py,test_circuits_ola53_tabla_materiales.py"),
    "fisica_semiconductores.Material": ("src/academic_core/domain/circuits/circuits/fisica_semiconductores.py", "PHY-INT-002", "CI-DEV-01", "test_circuits_ejercicios_cce_resueltos.py,test_circuits_ejercicios_cce_transitorios.py,test_circuits_examenes_tc_resueltos.py"),
    "fisica_semiconductores.calc_corriente_inversa": ("src/academic_core/domain/circuits/circuits/fisica_semiconductores.py", "PHY-DEV-001", "CI-DEV-10", "test_circuits_ci9_1_semiconductores.py"),
    "fisica_semiconductores.calc_cristal": ("src/academic_core/domain/circuits/circuits/fisica_semiconductores.py", "PHY-MAT-002", "", "test_circuits_ci9_1_semiconductores.py,test_circuits_ci9_ola38_semiconductores.py"),
    "fisica_semiconductores.calc_portadores": ("src/academic_core/domain/circuits/circuits/fisica_semiconductores.py", "PHY-MAT-001,PHY-SEM-003", "CI-DEV-01", "test_circuits_ci8_ola3.py,test_circuits_ci9_1_semiconductores.py,test_circuits_ci9_ola38_semiconductores.py"),
    "fisica_semiconductores.calc_portadores_fd": ("src/academic_core/domain/circuits/circuits/fisica_semiconductores.py", "PHY-MAT-001,PHY-SEM-003", "CI-DEV-01", "test_circuits_ci8_ola3.py,test_circuits_ci9_1_semiconductores.py,test_circuits_ci9_ola38_semiconductores.py"),
    "fisica_semiconductores.calc_union_perfil": ("src/academic_core/domain/circuits/circuits/fisica_semiconductores.py", "PHY-SEM-005,PHY-DEV-001", "CI-DEV-07,CI-DEV-08", "test_circuits_ci34_dispositivos_ext.py,test_circuits_ci8_ola3.py,test_circuits_ci9_1_ngspice.py"),
    "fisica_semiconductores.diagrama_bandas": ("src/academic_core/domain/circuits/circuits/fisica_semiconductores.py", "PHY-SEM-001,PHY-DEV-001", "CI-DEV-07", "test_circuits_ci9_1_semiconductores.py"),
    "fisica_semiconductores.fermi_dirac_medio": ("src/academic_core/domain/circuits/circuits/fisica_semiconductores.py", "PHY-MAT-001,PHY-SEM-003", "CI-DEV-01", "test_circuits_ci9_ola38_semiconductores.py"),
    "fisica_semiconductores.svg_bandas": ("src/academic_core/domain/circuits/circuits/fisica_semiconductores.py", "PHY-SEM-001,PHY-DEV-001", "CI-DEV-07", "test_circuits_ci9_1_semiconductores.py"),
    "optoelectronica.C_LUZ": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-CORE-002", "CI-DEV-37", "test_circuits_ci9_optoelectronica.py"),
    "optoelectronica.CelulaSolar": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-39", "test_circuits_ci9_fotodetectores.py"),
    "optoelectronica.DimensionadoFV": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-39", "circuits_matriz_datos.py,test_circuits_cierre_no_verificados_oraculos.py"),
    "optoelectronica.Fotodiodo": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-38", "test_circuits_ci34_dispositivos_ext.py,test_circuits_ci9_fotodetectores.py,test_circuits_ci9_optoelectronica.py"),
    "optoelectronica.H_PLANCK": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-CORE-002", "CI-DEV-37", "test_circuits_ci9_optoelectronica.py"),
    "optoelectronica.Heterounion": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-SEM-005", "CI-DEV-21", "test_circuits_ci9_optoelectronica.py"),
    "optoelectronica.K_BOLTZMANN": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-CORE-002", "CI-DEV-11", "test_circuits_ci9_optoelectronica.py"),
    "optoelectronica.LAMBDA_UM_EV": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-CORE-002", "CI-DEV-37", "test_circuits_ci9_optoelectronica.py"),
    "optoelectronica.LED": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-37", "test_aero_e0_enlace.py,test_circuits_actions_reachable.py,test_circuits_ci15_circuitjs_modelos.py"),
    "optoelectronica.Laser": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-40", "test_circuits_ci9_laser.py"),
    "optoelectronica.ModuloFV": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-39", "circuits_matriz_datos.py,test_circuits_cierre_no_verificados_oraculos.py"),
    "optoelectronica.Q_ELECTRON": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-CORE-002", "CI-DEV-01", "test_circuits_ci9_optoelectronica.py"),
    "optoelectronica.celula_solar": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-39", "test_circuits_ci9_fotodetectores.py,test_circuits_cierre_no_verificados_oraculos.py"),
    "optoelectronica.dimensiona_fotovoltaica": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-39", "circuits_matriz_datos.py,test_circuits_cierre_no_verificados_oraculos.py"),
    "optoelectronica.energia_de_gap": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-37", "test_circuits_ci9_optoelectronica.py"),
    "optoelectronica.fotodiodo": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-21,CI-DEV-38", "test_circuits_ci34_dispositivos_ext.py,test_circuits_ci9_fotodetectores.py,test_circuits_ci9_optoelectronica.py"),
    "optoelectronica.heterounion": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-SEM-005", "CI-DEV-21", "test_circuits_ci16_calculadoras_hilo.py,test_circuits_ci9_optoelectronica.py"),
    "optoelectronica.longitud_de_onda": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-37", "test_circuits_ci9_optoelectronica.py"),
    "optoelectronica.modo_de_cavidad": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-40", "test_circuits_ci9_laser.py"),
    "optoelectronica.modulo_fotovoltaico": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-39", "circuits_matriz_datos.py,test_circuits_cierre_no_verificados_oraculos.py"),
    "optoelectronica.nep": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-38", "circuits_matriz_datos.py,test_aero_calendario.py,test_circuits_ci15_touchstone_reales.py"),
    "optoelectronica.responsividad": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-38", "test_circuits_ci9_fotodetectores.py"),
    "optoelectronica.ruido_shot": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-38", "test_circuits_ci9_fotodetectores.py"),
    "optoelectronica.ruido_termico": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-38", "test_circuits_ci8_ola4.py,test_circuits_ci9_11_catalogo.py,test_circuits_ci9_fotodetectores.py"),
    "optoelectronica.separacion_modal": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-40", "test_circuits_ci9_laser.py"),
    "optoelectronica.solve_laser": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-40", "test_circuits_ci9_laser.py"),
    "optoelectronica.solve_led": ("src/academic_core/domain/circuits/circuits/optoelectronica.py", "PHY-PHO-001", "CI-DEV-21,CI-DEV-37", "test_circuits_ci34_dispositivos_ext.py,test_circuits_ci9_fotodetectores.py,test_circuits_ci9_optoelectronica.py"),
    "semiconductores.calc_arrastre_difusion": ("src/academic_core/domain/circuits/circuits/semiconductores.py", "PHY-SEM-004", "CI-DEV-03", "test_circuits_ci30_semiconductores.py"),
    "semiconductores.calc_cv_dopaje": ("src/academic_core/domain/circuits/circuits/semiconductores.py", "PHY-SEM-003", "CI-DEV-09", "test_circuits_ci30_semiconductores.py,test_circuits_ci9_ola38_semiconductores.py"),
    "semiconductores.calc_cv_perfil": ("src/academic_core/domain/circuits/circuits/semiconductores.py", "PHY-SEM-003", "CI-DEV-09", "test_circuits_ci30_semiconductores.py,test_circuits_ci9_ola38_semiconductores.py"),
    "semiconductores.calc_difusion_minoritarios": ("src/academic_core/domain/circuits/circuits/semiconductores.py", "PHY-SEM-004", "CI-DEV-06", "test_circuits_ci30_semiconductores.py,test_circuits_dispositivos_inversos.py"),
    "semiconductores.calc_diodo_temperatura": ("src/academic_core/domain/circuits/circuits/semiconductores.py", "PHY-DEV-001", "CI-DEV-11", "test_circuits_ci30_semiconductores.py,test_circuits_ci9_1_semiconductores.py"),
    "semiconductores.calc_estabilidad_termica": ("src/academic_core/domain/circuits/circuits/semiconductores.py", "PHY-DEV-001", "CI-DEV-29", "test_circuits_ci30_semiconductores.py"),
    "semiconductores.calc_hall": ("src/academic_core/domain/circuits/circuits/semiconductores.py", "PHY-SEM-004", "CI-DEV-05", "test_circuits_ci30_semiconductores.py"),
    "semiconductores.calc_ruptura": ("src/academic_core/domain/circuits/circuits/semiconductores.py", "PHY-DEV-001", "CI-DEV-14", "test_circuits_ci33_extras.py"),
    "ui/optoelectronica.CelulaSolarPanel": ("src/academic_core/ui/optoelectronica.py", "PHY-PHO-001", "CI-DEV-39", "test_circuits_ci9_fotodetectores.py"),
    "ui/optoelectronica.FotodetectorPanel": ("src/academic_core/ui/optoelectronica.py", "PHY-PHO-001", "CI-DEV-38", "test_circuits_ci9_fotodetectores.py"),
    "ui/optoelectronica.HeterounionPanel": ("src/academic_core/ui/optoelectronica.py", "PHY-SEM-005", "CI-DEV-21", ""),
    "ui/optoelectronica.LaserPanel": ("src/academic_core/ui/optoelectronica.py", "PHY-PHO-001", "CI-DEV-40", "test_circuits_ci9_laser.py"),
    "ui/optoelectronica.LedPanel": ("src/academic_core/ui/optoelectronica.py", "PHY-PHO-001", "CI-DEV-37", "test_circuits_ci9_optoelectronica.py"),
}
