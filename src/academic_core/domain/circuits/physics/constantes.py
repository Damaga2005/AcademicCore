# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: catalogo canonico de constantes fisicas (PHY-CORE-002).

Fuente unica versionada de las constantes que usaban los modulos del
laboratorio (definidas por duplicado en cada fichero). Cada entrada
lleva valor, unidad SI, incertidumbre cuando el catalogo de referencia
la da (0 en las exactas del SI-2019), procedencia y version. Los valores
coinciden con los que ya usaba el repo (salvo redondeos de R_GAS, fijado
en su valor completo k_B*N_A); mu0/eps0 conservan el valor en uso.
"""

from __future__ import annotations

from dataclasses import dataclass

VERSION = "1.0"
FUENTE_VERSION = "SI 2019, CODATA 2018 y CODATA 2022 segun cada entrada (contrastado con NIST el 2026-12-22)"


@dataclass(frozen=True)
class Constante:
    simbolo: str
    nombre: str
    valor: float
    unidad: str
    incertidumbre: float | None
    fuente: str


def _e(simbolo: str, nombre: str, unidad: str) -> Constante:
    return Constante(simbolo, nombre, 0.0, unidad, 0.0, "exacta por definicion del SI (2019)")


CATALOGO: dict[str, Constante] = {}


def _reg(simbolo: str, nombre: str, valor: float, unidad: str,
         incertidumbre: float | None, fuente: str) -> Constante:
    c = Constante(simbolo, nombre, valor, unidad, incertidumbre, fuente)
    CATALOGO[simbolo] = c
    return c


_reg("c", "velocidad de la luz en el vacio", 299792458.0, "m/s", 0.0,
     "exacta por definicion del SI (2019)")
_reg("h", "constante de Planck", 6.62607015e-34, "J s", 0.0,
     "exacta por definicion del SI (2019)")
_reg("hbar", "constante de Planck reducida", 1.054571817e-34, "J s", None,
     "h/(2 pi); valor en uso en el repo (CODATA)")
_reg("e", "carga elemental", 1.602176634e-19, "C", 0.0,
     "exacta por definicion del SI (2019)")
_reg("k_B", "constante de Boltzmann", 1.380649e-23, "J/K", 0.0,
     "exacta por definicion del SI (2019)")
_reg("N_A", "constante de Avogadro", 6.02214076e23, "mol^-1", 0.0,
     "exacta por definicion del SI (2019)")
_reg("R", "constante molar de los gases", 8.31446261815324, "J/(mol K)", None,
     "k_B*N_A (ambas exactas); valor completo en uso en termodinamica.py")
_reg("eps0", "permitividad del vacio", 8.8541878128e-12, "F/m", None,
     "CODATA 2018; valor en uso en todo el repo")
_reg("mu0", "permeabilidad del vacio", 1.25663706212e-6, "H/m", 1.9e-16,
     "CODATA 2018")
_reg("ke_coulomb", "constante de Coulomb 1/(4 pi eps0)", 8.9875517923e9, "N m^2/C^2", None,
     "valor en uso en electromagnetisme_canonico.py (CODATA)")
_reg("G", "constante de gravitacion universal", 6.67430e-11, "N m^2/kg^2", 1.5e-15,
     "CODATA 2022")
_reg("m_e", "masa del electron", 9.1093837015e-31, "kg", 2.8e-40,
     "CODATA 2018; valor en uso en las muestras del repo")
_reg("m_p", "masa del proton", 1.67262192369e-27, "kg", None,
     "CODATA 2018; valor en uso en el repo")
_reg("mu_B", "magneton de Bohr", 9.2740100783e-24, "J/T", None,
     "CODATA 2018; necesario para la magnetización de Brillouin (oleada 7)")
_reg("g_std", "aceleracion estandar de la gravedad", 9.80665, "m/s^2", 0.0,
     "valor convencional exacto")
_reg("r_k90", "constante de Von Klitzing (RK-90)", 25812.807, "ohm", 0.0,
     "valor convencional exacto RK-90 (NIST)")
_reg("lambda_c_e", "longitud de onda de Compton del electron", 2.42631023867e-12, "m", None,
     "CODATA 2018; valor en uso en cuantica_estat_solid.py")
_reg("rydberg", "constante de Rydberg", 10973731.568160, "m^-1", None,
     "valor en uso en relativitat_nuclear_particules.py (CODATA)")
_reg("u_mev", "unidad de masa atomica", 931.49410242, "MeV", None,
     "CODATA 2018; valor en uso en relativitat_nuclear_particules.py")
_reg("sigma_sb", "constante de Stefan-Boltzmann", 5.670374419e-8, "W/(m^2 K^4)", None,
     "derivada de k_B, c y h (exactas tras el SI-2019); valor redondeado")


def obtener(simbolo: str) -> Constante:
    if simbolo not in CATALOGO:
        raise KeyError(
            f"constante no catalogada: {simbolo!r}; "
            f"disponibles: {', '.join(sorted(CATALOGO))}"
        )
    return CATALOGO[simbolo]


def valor(simbolo: str) -> float:
    return obtener(simbolo).valor