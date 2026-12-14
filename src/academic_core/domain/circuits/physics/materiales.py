# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: catalogo canonico de materiales semiconductores (PHY-INT-002).

Fuente unica versionada de materiales compartida por PhysicsLab y
CircuitsLab (oleada 1 del spec, §9.37 paso 2 y §9.45.2 P0.2). Recoge la
tabla de libro ya en uso en
``domain/circuits/circuits/fisica_semiconductores.py`` (Sze, 3rd ed.),
que la consume derivando su tabla Decimal desde aqui; no anade
materiales sin procedencia en el repo. El GaN se incorporo en la seccion
9.181 con un conjunto completo de una unica fuente (Ioffe NSM, wurtzita).

Cada material lleva composicion, fase, Eg(300 K), parametros de
Varshni, Nc/Nv/ni a 300 K, permitividad relativa, incertidumbre de Eg
y fuente/modelo. Las aleaciones por composicion x no estan soportadas:
sin extremos de aleacion en el catalogo, `eg_ev(..., x=...)` rechaza.
"""

from __future__ import annotations

from dataclasses import dataclass

VERSION = "1.0"
_FUENTE_SZE = (
    "Sze, Physics of Semiconductor Devices, 3rd ed., appendix "
    "(tabla heredada de domain/circuits/circuits/fisica_semiconductores.py)"
)
_FUENTE_GAN = (
    "Ioffe NSM Archive, GaN wurtzita (bandstr.html/basic.html, acceso 2026-12-14): "
    "Eg(0)=3.47 eV y Varshni alfa=7.7e-4 eV/K beta=600 K, Nc=2.3e18 cm-3 y "
    "Nv=4.6e19 cm-3 a 300 K y eps estatico 8.9 (Bougrov et al. 2001); "
    "Eg(300)=3.39 eV tabulado (Chow & Ghezzo 1996); ni(300) NO tabulado en la "
    "fuente: calculado con su formula ni=(NcNv)^1/2 exp(-Eg/2kT) usando el Eg "
    "de Varshni a 300 K"
)


@dataclass(frozen=True)
class MaterialCatalogo:
    id: str
    nombre: str
    composicion: tuple[tuple[str, float], ...]
    fase: str
    eg_300_ev: float
    varshni: tuple[float, float, float]  # (Eg0 eV, alfa eV/K, beta K)
    nc_cm3_300: float
    nv_cm3_300: float
    ni_cm3_300: float
    eps_r: float
    incertidumbre_eg_ev: float | None
    fuente: str
    modelo: str = "Eg(T) Varshni; Nc/Nv/ni constantes de libro a 300 K"


CATALOGO_MATERIALES: dict[str, MaterialCatalogo] = {
    "Si": MaterialCatalogo(
        "Si", "Silicio", (("Si", 1.0),), "cristalino (diamante)",
        1.12, (1.17, 4.73e-4, 636.0), 2.8e19, 1.04e19, 1.5e10, 11.7, None, _FUENTE_SZE,
    ),
    "Ge": MaterialCatalogo(
        "Ge", "Germanio", (("Ge", 1.0),), "cristalino (diamante)",
        0.66, (0.7437, 4.774e-4, 235.0), 1.04e19, 6.0e18, 2.4e13, 16.0, None, _FUENTE_SZE,
    ),
    "GaAs": MaterialCatalogo(
        "GaAs", "Arseniuro de galio", (("Ga", 0.5), ("As", 0.5)), "cristalino (zincblenda)",
        1.424, (1.519, 5.405e-4, 204.0), 4.7e17, 7.0e18, 1.8e6, 12.9, None, _FUENTE_SZE,
    ),
    "GaN": MaterialCatalogo(
        "GaN", "Nitruro de galio", (("Ga", 0.5), ("N", 0.5)), "cristalino (wurtzita)",
        3.39, (3.47, 7.7e-4, 600.0), 2.3e18, 4.6e19, 3.2530983679407847e-10, 8.9, None, _FUENTE_GAN,
        modelo="Eg(T) Varshni; Nc/Nv tabulados a 300 K; ni(300) desde la formula ni=(NcNv)^1/2 exp(-Eg/2kT) de la misma fuente",
    ),
}


def obtener_material(material_id: str) -> MaterialCatalogo:
    if material_id not in CATALOGO_MATERIALES:
        raise KeyError(
            f"material no catalogado: {material_id!r}; "
            f"disponibles: {', '.join(sorted(CATALOGO_MATERIALES))}"
        )
    return CATALOGO_MATERIALES[material_id]


def eg_ev(material_id: str, temperatura_k: float = 300.0, x: float | None = None) -> float:
    """Eg(T) en eV por Varshni. `x` (composicion) se rechaza: sin extremos en el catalogo."""
    if x is not None:
        raise ValueError(
            "composicion x no soportada: el catalogo v1 no incluye extremos de aleacion"
        )
    if temperatura_k <= 0:
        raise ValueError("la temperatura debe ser positiva (K)")
    mat = obtener_material(material_id)
    eg0, alfa, beta = mat.varshni
    t = float(temperatura_k)
    return eg0 - alfa * t * t / (t + beta)