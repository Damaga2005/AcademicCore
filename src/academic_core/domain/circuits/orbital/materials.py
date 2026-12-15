"""Interfaz de materiales con fuente citada obligatoria (sin datos inventados).

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import decimal_sqrt, make_context
from dataclasses import dataclass
from decimal import Decimal
from .orbit_common import _dec, _fail, _pos


@dataclass(frozen=True)
class MaterialSpec:
    designation: str
    youngs_modulus_pa: Decimal
    poisson_ratio: Decimal
    density_kg_m3: Decimal
    thermal_expansion_per_k: Decimal | None
    source: str
    yield_strength_pa: Decimal | None = None

@dataclass(frozen=True)
class MaterialDerivedResult:
    spec: MaterialSpec
    specific_stiffness_m2_s2: Decimal
    bar_wave_speed_m_s: Decimal
    thermal_stress_pa: Decimal | None
    yield_strain: Decimal | None
    delta_t_to_yield_k: Decimal | None

def validate_material(spec: MaterialSpec) -> MaterialSpec:
    """Valida un material aportado por el llamante (AE-STR-002, capa 93):
    designación y fuente citadas no vacías, E y ρ > 0, Poisson en
    (−1, 0,5) (estabilidad termodinámica isótropa), α finito de
    cualquier signo y límite elástico > 0 si se da. Los valores son
    datos del llamante con su procedencia; el motor no embebe ninguna
    tabla de materiales."""
    if not isinstance(spec, MaterialSpec):
        raise _fail(ControlStatus.INVALID, "se esperaba MaterialSpec")
    for label, txt in (("designación", spec.designation),
                       ("fuente", spec.source)):
        if not isinstance(txt, str) or not txt.strip():
            raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
    young = _pos(spec.youngs_modulus_pa, "módulo de Young")
    nu = _dec(spec.poisson_ratio, "coeficiente de Poisson")
    rho = _pos(spec.density_kg_m3, "densidad")
    if not (Decimal(-1) < nu < Decimal("0.5")):
        raise _fail(ControlStatus.INVALID, "Poisson en (−1, 0.5)")
    alpha = None if spec.thermal_expansion_per_k is None else _dec(
        spec.thermal_expansion_per_k, "expansión térmica")
    yield_pa = None if spec.yield_strength_pa is None else _pos(
        spec.yield_strength_pa, "límite elástico")
    return MaterialSpec(spec.designation.strip(), young, nu, rho, alpha,
                        spec.source.strip(), yield_pa)

def material_derived_properties(spec: MaterialSpec,
                                delta_t_k: object = 0) -> MaterialDerivedResult:
    """Propiedades derivadas de un material validado: rigidez específica
    E/ρ, velocidad de onda en barra √(E/ρ), tensión térmica E·α·ΔT si
    hay α, deformación en fluencia σy/E y ΔT hasta fluencia
    σy/(E·α) cuando ambos datos existen (None en caso contrario)."""
    spec = validate_material(spec)
    dt = _dec(delta_t_k, "ΔT")
    ctx = make_context()
    young, rho, alpha = (spec.youngs_modulus_pa, spec.density_kg_m3,
                         spec.thermal_expansion_per_k)
    specific = ctx.divide(young, rho)
    wave = decimal_sqrt(specific)
    thermal = None if alpha is None else ctx.multiply(
        ctx.multiply(young, alpha), dt)
    yield_strain = None if spec.yield_strength_pa is None else ctx.divide(
        spec.yield_strength_pa, young)
    dt_yield = None
    if alpha is not None and spec.yield_strength_pa is not None \
            and alpha != 0:
        dt_yield = ctx.divide(spec.yield_strength_pa,
                              ctx.multiply(young, alpha.copy_abs()))
    return MaterialDerivedResult(spec, specific, wave, thermal,
                                 yield_strain, dt_yield)

def material_from_registry(registry, designation: str) -> MaterialSpec:
    """Busca un material por designación en un registro del llamante
    (mapping designación → MaterialSpec) y lo valida; designación
    desconocida: INVALID con las disponibles ordenadas."""
    if not isinstance(designation, str) or not designation.strip():
        raise _fail(ControlStatus.INVALID, "designación: texto no vacío")
    try:
        items = list(registry.items())
    except AttributeError:
        raise _fail(ControlStatus.INVALID, "registro: mapping designación->material")
    table = {}
    for key, spec in items:
        validated = validate_material(spec)
        table[validated.designation] = validated
    key = designation.strip()
    if key not in table:
        available = ", ".join(sorted(table)) or "ninguno"
        raise _fail(ControlStatus.INVALID,
                    f"material desconocido: {key!r} (disponibles: {available})")
    return table[key]

def material_from_data(*, designation: str, youngs_modulus_pa: object,
                       poisson_ratio: object, density_kg_m3: object,
                       thermal_expansion_per_k: object = None,
                       yield_strength_pa: object = None,
                       source: str, delta_t_k: object = 0
                       ) -> MaterialDerivedResult:
    """Puerta de entrada única (Workbench): construye el MaterialSpec
    desde datos tecleados con su fuente citada y devuelve las
    propiedades derivadas verificadas."""
    spec = MaterialSpec(designation, youngs_modulus_pa, poisson_ratio,
                        density_kg_m3, thermal_expansion_per_k, source,
                        yield_strength_pa)
    return material_derived_properties(spec, delta_t_k)


_MIT_SOURCE = ("MIT 3.11 Mechanical Properties table "
               "(web.mit.edu/course/3/3.11/www/modules/props.pdf, archivado en "
               "docs/labs/sources/mit-3-11-props.pdf), valores a temperatura ambiente")

# Valores tal cual los imprime la tabla MIT (E, sigma_Y; rho en Mg/m3 = g/cm3;
# alfa en 10^-6/K). Solo se embeben los que el motor necesita y cuya fila
# quedó verificada contra los valores conocidos (E/rho/nu/sigma_Y).
_EMBEDDED = {
    "Aluminum alloy (7075-T6)": MaterialSpec(
        "Aluminum alloy (7075-T6)", Decimal("70e9"), Decimal("0.34"),
        Decimal("2700"), Decimal("33e-6"), _MIT_SOURCE, Decimal("500e6")),
    "Steel, high strength 4340": MaterialSpec(
        "Steel, high strength 4340", Decimal("210e9"), Decimal("0.29"),
        Decimal("7800"), Decimal("14e-6"), _MIT_SOURCE, Decimal("1240e6")),
    "Steel, mild 1020": MaterialSpec(
        "Steel, mild 1020", Decimal("210e9"), Decimal("0.29"),
        Decimal("7800"), Decimal("14e-6"), _MIT_SOURCE, Decimal("200e6")),
    "Steel, stainless austenitic 304": MaterialSpec(
        "Steel, stainless austenitic 304", Decimal("210e9"), Decimal("0.28"),
        Decimal("7800"), Decimal("17e-6"), _MIT_SOURCE, Decimal("240e6")),
    "Titanium alloy (6Al4V)": MaterialSpec(
        "Titanium alloy (6Al4V)", Decimal("100e9"), Decimal("0.36"),
        Decimal("4500"), Decimal("9.4e-6"), _MIT_SOURCE, Decimal("910e6")),
}


def embedded_materials() -> tuple:
    """Materiales embebidos con procedencia archivada (AE-STR-002, capa 284):
    copia validada de cada MaterialSpec de la biblioteca, por nombre."""
    return tuple(validate_material(_EMBEDDED[name]) for name in sorted(_EMBEDDED))


def embedded_material(name: str) -> MaterialSpec:
    """Material embebido por designación exacta; desconocido: INVALID.
    Los valores son los de la tabla fuente citada en cada spec."""
    if name not in _EMBEDDED:
        raise _fail(ControlStatus.INVALID, f"material no embebido: {name!r}")
    return validate_material(_EMBEDDED[name])
