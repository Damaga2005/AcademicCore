# SPDX-License-Identifier: MIT
"""Las 36 áreas temáticas de la especificación y a cuál pertenece cada operación.

Los nombres de las áreas son los de ``PHYSICS_TRACEABILITY_AUDIT.md`` §3. La asignación sale del
PHY-ID de cada operación; cuando varias áreas comparten PHY-ID se reparte operación por operación.
Es una clasificación de trazabilidad, no una afirmación de que el área esté completa. Lo que no
encaja en ninguna de las 36 (experimentación, cómputo, fabricación, fotónica) se dice aparte.
"""

from __future__ import annotations

from academic_core.domain.circuits.physics.inventario import phy_de_operacion

AREAS = {
    "9.4.1": "Cinemática", "9.4.2": "Estática", "9.4.3": "Dinámica", "9.4.4": "Trabajo y energía",
    "9.4.5": "Partículas y colisiones", "9.4.6": "Rotación y sólido rígido", "9.5": "Gravitación",
    "9.6.1": "Hidrostática", "9.6.2": "Hidrodinámica", "9.6.3": "Elasticidad",
    "9.7.1": "Electrostática", "9.7.2": "Gauss y conductores", "9.7.3": "Capacidad",
    "9.7.4": "Corriente continua", "9.7.5": "Magnetostática", "9.7.6": "Inducción",
    "9.7.7": "Maxwell y potenciales", "9.7.8": "Ondas electromagnéticas", "9.7.9": "Radiación",
    "9.8.1": "Oscilaciones", "9.8.2": "Ondas mecánicas", "9.8.3": "Acústica",
    "9.9.1": "Fundamentos de termodinámica", "9.9.2": "Primer principio", "9.9.3": "Segundo principio",
    "9.9.4": "Ciclos", "9.9.5": "Transferencia de calor", "9.10.1": "Estadística",
    "9.10.2": "Materia condensada", "9.11.1": "Óptica geométrica", "9.11.2": "Óptica ondulatoria",
    "9.12.1": "Fundamentos cuánticos", "9.12.2": "Átomos y moléculas", "9.12.3": "Nuclear",
    "9.12.4": "Partículas", "9.12.5": "Relatividad",
}
FUERA = "fuera"

_POR_PHY = {
    "PHY-MEC-001": "9.4.1", "PHY-MEC-002": "9.4.2", "PHY-MEC-003": "9.4.3", "PHY-MEC-007": "9.4.3",
    "PHY-MEC-004": "9.4.4", "PHY-MEC-005": "9.4.5", "PHY-MEC-006": "9.4.6", "PHY-GRA-001": "9.5",
    "PHY-FLU-001": "9.6.1", "PHY-FLU-002": "9.6.2", "PHY-ELC-001": "9.7.1", "PHY-ELC-002": "9.7.2",
    "PHY-ELC-003": "9.7.3", "PHY-COR-001": "9.7.4", "PHY-MAG-001": "9.7.5", "PHY-IND-001": "9.7.6",
    "PHY-MAX-001": "9.7.7", "PHY-MAX-002": "9.7.8", "PHY-WAV-001": "9.8.1", "PHY-WAV-002": "9.8.2",
    "PHY-ACU-001": "9.8.3", "PHY-TER-001": "9.9.1", "PHY-TER-002": "9.9.3", "PHY-CAL-001": "9.9.5",
    "PHY-CMP-002": "9.9.5", "PHY-STA-001": "9.10.1", "PHY-MAT-001": "9.10.2", "PHY-MAT-002": "9.10.2",
    "PHY-MAT-003": "9.10.2", "PHY-MAT-004": "9.10.2", "PHY-MAT-005": "9.6.3", "PHY-SEM-001": "9.10.2",
    "PHY-SEM-004": "9.10.2", "PHY-SEM-005": "9.10.2", "PHY-DEV-001": "9.10.2", "PHY-OPT-001": "9.11.1",
    "PHY-OPT-002": "9.11.2", "PHY-QNT-001": "9.12.1", "PHY-ATM-001": "9.12.2", "PHY-ATM-002": "9.12.2",
    "PHY-NUC-001": "9.12.3", "PHY-PAR-001": "9.12.4", "PHY-PAR-002": "9.12.4", "PHY-REL-001": "9.12.5",
}

#: operaciones cuyo área no es la de su PHY-ID
_PROPIAS = {
    area: ops.split() for area, ops in {
        "9.6.2": "calculadora_hidrodinamica_bernoulli_poiseuille navier_stokes_canal_2d "
                 "tension_superficial_presion",
        "9.6.3": "elasticidad_deformacion elasticidad_poisson_corte tensor_tensiones_2d "
                 "tensor_tensiones_3d_principales plasticidad_endurecimiento_puntos",
        "9.7.9": "antena_dipol_radiacio_i_espectre pressio_radiacio_i_propulsio_fotonica "
                 "campo_cercano_lejano_dipolo",
        "9.9.2": "proceso_termodinamico balance_volumen_control balance_volumen_control_abierto "
                 "calculadora_termodinamica_processos_cicles_general",
        "9.9.4": "ciclo_carnot ciclo_otto ciclos_termicos_avanzados rankine_sobrecalentado",
    }.items()
}
_EXCEPCION = {op: area for area, ops in _PROPIAS.items() for op in ops}


def area_de_operacion(operacion: str) -> str:
    """Código de área (``"9.7.5"``) o ``FUERA``."""
    if operacion in _EXCEPCION:
        return _EXCEPCION[operacion]
    phy = phy_de_operacion(operacion)
    return _POR_PHY[phy] if phy in _POR_PHY else FUERA
