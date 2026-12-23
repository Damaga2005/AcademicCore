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
               "(web.mit.edu/course/3/3.11/www/modules/props.pdf; "
               "mit-3-11-props.pdf, sha256 en AEROSPACE_VALIDACION_OFICIAL.md), valores a temperatura ambiente")

# Valores tal cual los imprime la tabla MIT (E, sigma_Y; rho en Mg/m3 = g/cm3;
# alfa en 10^-6/K). Solo se embeben los que el motor necesita y cuya fila
# quedó verificada contra los valores conocidos (E/rho/nu/sigma_Y).
_EMBEDDED = {
    'Alumina (Al2O3)': MaterialSpec(
        'Alumina (Al2O3)', Decimal('390000000000'), Decimal('0.26'),
        Decimal('3900'), Decimal('0.0000081'), _MIT_SOURCE, Decimal('4800000000')),
    'Aluminum alloy (7075-T6)': MaterialSpec(
        'Aluminum alloy (7075-T6)', Decimal('70000000000'), Decimal('0.34'),
        Decimal('2700'), Decimal('0.000033'), _MIT_SOURCE, Decimal('500000000')),
    'Beryllium alloy': MaterialSpec(
        'Beryllium alloy', Decimal('245000000000'), Decimal('0.12'),
        Decimal('2900'), Decimal('0.000014'), _MIT_SOURCE, Decimal('360000000')),
    'Bone (compact)': MaterialSpec(
        'Bone (compact)', Decimal('14000000000'), Decimal('0.43'),
        Decimal('2000'), Decimal('0.00002'), _MIT_SOURCE, Decimal('100000000')),
    'Brass (70Cu30Zn, annealed)': MaterialSpec(
        'Brass (70Cu30Zn, annealed)', Decimal('130000000000'), Decimal('0.33'),
        Decimal('8400'), Decimal('0.00002'), _MIT_SOURCE, Decimal('75000000')),
    'Cermets (Co/WC)': MaterialSpec(
        'Cermets (Co/WC)', Decimal('470000000000'), Decimal('0.30'),
        Decimal('11500'), Decimal('0.0000058'), _MIT_SOURCE, Decimal('650000000')),
    'Concrete': MaterialSpec(
        'Concrete', Decimal('48000000000'), Decimal('0.20'),
        Decimal('2500'), Decimal('0.000011'), _MIT_SOURCE, Decimal('25000000')),
    'Copper alloys': MaterialSpec(
        'Copper alloys', Decimal('135000000000'), Decimal('0.35'),
        Decimal('8300'), Decimal('0.000018'), _MIT_SOURCE, Decimal('510000000')),
    'Epoxy thermoset': MaterialSpec(
        'Epoxy thermoset', Decimal('3500000000'), Decimal('0.25'),
        Decimal('1200'), Decimal('0.00006'), _MIT_SOURCE, Decimal('45000000')),
    'GFRP Laminate (glass)': MaterialSpec(
        'GFRP Laminate (glass)', Decimal('26000000000'), Decimal('0.28'),
        Decimal('1800'), Decimal('0.000019'), _MIT_SOURCE, Decimal('125000000')),
    'Glass (soda)': MaterialSpec(
        'Glass (soda)', Decimal('65000000000'), Decimal('0.23'),
        Decimal('2500'), Decimal('0.0000088'), _MIT_SOURCE, Decimal('3500000000')),
    'Granite': MaterialSpec(
        'Granite', Decimal('66000000000'), Decimal('0.25'),
        Decimal('2600'), Decimal('0.0000065'), _MIT_SOURCE, Decimal('2500000000')),
    'Ice (H2O)': MaterialSpec(
        'Ice (H2O)', Decimal('9100000000'), Decimal('0.28'),
        Decimal('920'), Decimal('0.000055'), _MIT_SOURCE, Decimal('85000000')),
    'Lead alloys': MaterialSpec(
        'Lead alloys', Decimal('16000000000'), Decimal('0.45'),
        Decimal('11100'), Decimal('0.000029'), _MIT_SOURCE, Decimal('33000000')),
    'Nickel alloys': MaterialSpec(
        'Nickel alloys', Decimal('180000000000'), Decimal('0.31'),
        Decimal('8500'), Decimal('0.000013'), _MIT_SOURCE, Decimal('900000000')),
    'Polyamide (nylon)': MaterialSpec(
        'Polyamide (nylon)', Decimal('3000000000'), Decimal('0.42'),
        Decimal('1100'), Decimal('0.000103'), _MIT_SOURCE, Decimal('40000000')),
    'Polycarbonate': MaterialSpec(
        'Polycarbonate', Decimal('2700000000'), Decimal('0.42'),
        Decimal('1200'), Decimal('0.00007'), _MIT_SOURCE, Decimal('70000000')),
    'Polyester thermoset': MaterialSpec(
        'Polyester thermoset', Decimal('3500000000'), Decimal('0.25'),
        Decimal('1300'), Decimal('0.00015'), _MIT_SOURCE, Decimal('50000000')),
    'Polyethylene (HDPE)': MaterialSpec(
        'Polyethylene (HDPE)', Decimal('700000000'), Decimal('0.42'),
        Decimal('950'), Decimal('0.000225'), _MIT_SOURCE, Decimal('25000000')),
    'Polypropylene': MaterialSpec(
        'Polypropylene', Decimal('900000000'), Decimal('0.42'),
        Decimal('890'), Decimal('0.000085'), _MIT_SOURCE, Decimal('35000000')),
    'Polyvinyl chloride (rigid PVC)': MaterialSpec(
        'Polyvinyl chloride (rigid PVC)', Decimal('1500000000'), Decimal('0.42'),
        Decimal('1400'), Decimal('0.000075'), _MIT_SOURCE, Decimal('53000000')),
    'Silicon': MaterialSpec(
        'Silicon', Decimal('110000000000'), Decimal('0.24'),
        Decimal('2300'), Decimal('0.000006'), _MIT_SOURCE, Decimal('3200000000')),
    'Silicon Carbide (SiC)': MaterialSpec(
        'Silicon Carbide (SiC)', Decimal('450000000000'), Decimal('0.15'),
        Decimal('2800'), Decimal('0.0000042'), _MIT_SOURCE, Decimal('9800000000')),
    'Steel, high strength 4340': MaterialSpec(
        'Steel, high strength 4340', Decimal('210000000000'), Decimal('0.29'),
        Decimal('7800'), Decimal('0.000014'), _MIT_SOURCE, Decimal('1240000000')),
    'Steel, mild 1020': MaterialSpec(
        'Steel, mild 1020', Decimal('210000000000'), Decimal('0.29'),
        Decimal('7800'), Decimal('0.000014'), _MIT_SOURCE, Decimal('200000000')),
    'Steel, stainless austenitic 304': MaterialSpec(
        'Steel, stainless austenitic 304', Decimal('210000000000'), Decimal('0.28'),
        Decimal('7800'), Decimal('0.000017'), _MIT_SOURCE, Decimal('240000000')),
    'Titanium alloy (6Al4V)': MaterialSpec(
        'Titanium alloy (6Al4V)', Decimal('100000000000'), Decimal('0.36'),
        Decimal('4500'), Decimal('0.0000094'), _MIT_SOURCE, Decimal('910000000')),
    'Tungsten Carbide (WC)': MaterialSpec(
        'Tungsten Carbide (WC)', Decimal('550000000000'), Decimal('0.21'),
        Decimal('15500'), Decimal('0.0000058'), _MIT_SOURCE, Decimal('6800000000')),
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
