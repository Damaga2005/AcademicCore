# SPDX-License-Identifier: MIT
"""Modelo común de misión y contratos de sistema (Oleada 0, §9.28; AE-SYS-001…004).

Contratos cerrados de la Oleada 0 del spec maestro:

* entidades versionadas (``MissionModel``, ``Requirement``,
  ``SubsystemBudget``, ``ProvenanceEntry``) en Decimal/SI, sin floats;
* marco declarado contra el conjunto cerrado ``elements.FRAMES``
  (ECI | ORBITAL): la etiqueta impide mezclar marcos en silencio; las
  transformaciones viven en ``ground`` / ``earth_attitude``;
* tiempo como fecha juliana gregoriana (mismo dominio que
  ``calendar_dates.calendar_from_julian_date``: JD >= 2299160.5);
* cuerpo central contra el registro canónico ``bodies.ALL_BODIES``;
* trazabilidad requisito–evidencia fail-closed (§9.31): un requisito no
  puede declararse implementado sin evidencia, y la procedencia exige
  SHA256 hex de 64 si se declara;
* rollup integrado de presupuestos (masa, potencia, datos, térmico, Δv y
  margen de enlace como dato del presupuesto de enlace): los excesos no
  lanzan; se reportan en ``issues`` y cierran ``ready`` en falso.

Esto es el modelo/contrato de la Oleada 0; el Mission Workbench de UI es
AE-UI-001 (Oleada 1) y no se declara aquí.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.orbital.bodies import ALL_BODIES
from academic_core.domain.circuits.orbital.elements import FRAMES

SYSTEM_MODEL_VERSION = "ae-system-model/1"

REQUIREMENT_STATUSES = ("implemented", "oracle", "basic", "partial", "absent")
_IMPLEMENTED = ("implemented", "oracle", "basic")
_PROVENANCE_KINDS = ("spec", "code", "standard", "dataset", "constant", "validation")
_MIN_JD = Decimal("2299160.5")
_REQ_ID = re.compile(r"AE-(SYS|ORB|LCH|PRO|GNC|STR|EPS|THM|ENV|TEL|OPT|GNSS|NET|GND|OPS|REL|SIM|VV|UI|REP)-\d{3}")
_MISSION_ID = re.compile(r"[a-z][a-z0-9_-]*")
_SHA256 = re.compile(r"[0-9a-f]{64}")


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise ControlError(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = Decimal(value)
    if not v.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


def _nonneg(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v < 0:
        raise ControlError(ControlStatus.INVALID, f"{label}: debe ser >= 0")
    return v


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ControlError(ControlStatus.INVALID, f"{label}: texto no vacío")
    return value.strip()


@dataclass(frozen=True)
class Requirement:
    """Requisito AE-* con estado y evidencia (§9.31: sin evidencia no hay IMPLEMENTADO)."""

    req_id: str
    status: str
    evidence: tuple = ()
    layer: str | None = None

    def __post_init__(self):
        rid = _text(self.req_id, "req_id")
        if not _REQ_ID.fullmatch(rid):
            raise ControlError(ControlStatus.INVALID, f"req_id fuera del registro §9.30: {rid!r}")
        if self.status not in REQUIREMENT_STATUSES:
            raise ControlError(ControlStatus.INVALID,
                               f"estado de requisito desconocido: {self.status!r}")
        ev = tuple(_text(e, "evidencia") for e in self.evidence)
        if self.status in _IMPLEMENTED and not ev:
            raise ControlError(ControlStatus.INVALID,
                               f"{rid}: declarado {self.status} sin evidencia (§9.31)")
        object.__setattr__(self, "evidence", ev)
        if self.layer is not None:
            _text(self.layer, "layer")


@dataclass(frozen=True)
class ProvenanceEntry:
    """Procedencia versionada de un dataset, modelo, norma o artefacto (AE-SYS-004)."""

    source_id: str
    kind: str
    reference: str
    version: str | None = None
    sha256: str | None = None
    notes: str = ""

    def __post_init__(self):
        _text(self.source_id, "source_id")
        if self.kind not in _PROVENANCE_KINDS:
            raise ControlError(ControlStatus.INVALID, f"kind de procedencia desconocido: {self.kind!r}")
        _text(self.reference, "reference")
        if self.version is not None:
            _text(self.version, "version")
        if self.sha256 is not None and not _SHA256.fullmatch(self.sha256):
            raise ControlError(ControlStatus.INVALID, "sha256 debe ser hex minúscula de 64")


@dataclass(frozen=True)
class SubsystemBudget:
    """Presupuesto elemental de un subsistema (SI, Decimal, todo >= 0)."""

    name: str
    dry_mass_kg: Decimal
    wet_mass_kg: Decimal
    power_demand_w: Decimal
    delta_v_capability_m_s: Decimal = Decimal(0)
    delta_v_required_m_s: Decimal = Decimal(0)
    data_volume_mbit: Decimal = Decimal(0)
    thermal_rejection_w: Decimal = Decimal(0)

    def __post_init__(self):
        _text(self.name, "name")
        _nonneg(self.dry_mass_kg, "masa seca")
        _nonneg(self.wet_mass_kg, "masa húmeda")
        _nonneg(self.power_demand_w, "potencia")
        _nonneg(self.delta_v_capability_m_s, "Δv capacidad")
        _nonneg(self.delta_v_required_m_s, "Δv requerida")
        _nonneg(self.data_volume_mbit, "volumen de datos")
        _nonneg(self.thermal_rejection_w, "rechazo térmico")
        if self.wet_mass_kg < self.dry_mass_kg:
            raise ControlError(ControlStatus.INVALID, "masa húmeda < masa seca")


@dataclass(frozen=True)
class MissionModel:
    """Modelo común de misión (AE-SYS-001): cuerpo/marco/tiempo declarados,
    requisitos trazados, procedencia registrada y presupuestos por subsistema."""

    mission_id: str
    name: str
    central_body: str
    frame: str
    epoch_jd: Decimal
    requirements: tuple = ()
    provenance: tuple = ()
    subsystems: tuple = ()
    mass_capacity_kg: Decimal | None = None
    power_capacity_w: Decimal | None = None
    link_margin_db: Decimal | None = None

    def __post_init__(self):
        mid = _text(self.mission_id, "mission_id")
        if not _MISSION_ID.fullmatch(mid):
            raise ControlError(ControlStatus.INVALID, f"mission_id no válido: {mid!r}")
        _text(self.name, "name")
        body = _text(self.central_body, "cuerpo central")
        if body not in ALL_BODIES:
            raise ControlError(ControlStatus.INVALID,
                               f"cuerpo central fuera del registro canónico: {body!r}")
        if self.frame not in FRAMES:
            raise ControlError(ControlStatus.INVALID,
                               f"frame fuera del conjunto cerrado {list(FRAMES)}: {self.frame!r}")
        jd = _dec(self.epoch_jd, "epoch JD")
        if jd < _MIN_JD:
            raise ControlError(ControlStatus.INVALID,
                               "epoch JD anterior al calendario gregoriano (2299160.5)")
        req_ids = [r.req_id for r in self.requirements]
        if len(set(req_ids)) != len(req_ids):
            raise ControlError(ControlStatus.INVALID, "requisitos duplicados en el modelo")
        src_ids = [p.source_id for p in self.provenance]
        if len(set(src_ids)) != len(src_ids):
            raise ControlError(ControlStatus.INVALID, "procedencia duplicada en el modelo")
        sub_names = [s.name for s in self.subsystems]
        if not sub_names:
            raise ControlError(ControlStatus.INVALID, "el modelo exige al menos un subsistema")
        if len(set(sub_names)) != len(sub_names):
            raise ControlError(ControlStatus.INVALID, "subsistemas duplicados en el modelo")
        if self.mass_capacity_kg is not None:
            _pos(self.mass_capacity_kg, "capacidad de masa")
        if self.power_capacity_w is not None:
            _pos(self.power_capacity_w, "capacidad de potencia")
        if self.link_margin_db is not None:
            _dec(self.link_margin_db, "margen de enlace")


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label}: debe ser > 0")
    return v


@dataclass(frozen=True)
class MissionRollup:
    """Rollup integrado de presupuestos (AE-SYS-003). ``ready`` es fail-closed:
    cualquier exceso o requisito no implementado lo pone en falso."""

    mission_id: str
    schema: str
    total_dry_mass_kg: Decimal
    total_wet_mass_kg: Decimal
    total_power_w: Decimal
    total_delta_v_capability_m_s: Decimal
    total_delta_v_required_m_s: Decimal
    total_data_volume_mbit: Decimal
    total_thermal_rejection_w: Decimal
    mass_margin_kg: Decimal | None
    power_margin_w: Decimal | None
    delta_v_margin_m_s: Decimal
    link_margin_db: Decimal | None
    requirement_counts: tuple
    issues: tuple
    ready: bool


def mission_rollup(model: MissionModel) -> MissionRollup:
    ctx = make_context()

    def total(attr):
        acc = Decimal(0)
        for sub in model.subsystems:
            acc = ctx.add(acc, getattr(sub, attr))
        return acc

    wet = total("wet_mass_kg")
    power = total("power_demand_w")
    dv_cap = total("delta_v_capability_m_s")
    dv_req = total("delta_v_required_m_s")
    mass_margin = (ctx.subtract(model.mass_capacity_kg, wet)
                   if model.mass_capacity_kg is not None else None)
    power_margin = (ctx.subtract(model.power_capacity_w, power)
                    if model.power_capacity_w is not None else None)
    dv_margin = ctx.subtract(dv_cap, dv_req)
    issues = []
    if mass_margin is not None and mass_margin < 0:
        issues.append("masa húmeda total por encima de la capacidad declarada")
    if power_margin is not None and power_margin < 0:
        issues.append("potencia demandada por encima de la capacidad declarada")
    if dv_margin < 0:
        issues.append("Δv requerida por encima de la capacidad declarada")
    if model.link_margin_db is None:
        issues.append("sin margen de enlace declarado (presupuesto de enlace externo)")
    elif model.link_margin_db < 0:
        issues.append("margen de enlace negativo")
    incomplete = [r.req_id for r in model.requirements if r.status not in _IMPLEMENTED]
    if incomplete:
        issues.append("requisitos no implementados: " + ", ".join(incomplete))
    counts = tuple((s, sum(1 for r in model.requirements if r.status == s))
                   for s in REQUIREMENT_STATUSES)
    return MissionRollup(
        model.mission_id, SYSTEM_MODEL_VERSION,
        total("dry_mass_kg"), wet, power, dv_cap, dv_req,
        total("data_volume_mbit"), total("thermal_rejection_w"),
        mass_margin, power_margin, dv_margin, model.link_margin_db,
        counts, tuple(issues), not issues)


def mission_model_to_dict(model: MissionModel) -> dict:
    """Serialización determinista (Decimal como texto) para la matriz JSON."""
    return {
        "schema": SYSTEM_MODEL_VERSION,
        "mission_id": model.mission_id,
        "name": model.name,
        "central_body": model.central_body,
        "frame": model.frame,
        "epoch_jd": str(model.epoch_jd),
        "mass_capacity_kg": None if model.mass_capacity_kg is None else str(model.mass_capacity_kg),
        "power_capacity_w": None if model.power_capacity_w is None else str(model.power_capacity_w),
        "link_margin_db": None if model.link_margin_db is None else str(model.link_margin_db),
        "requirements": [
            {"req_id": r.req_id, "status": r.status,
             "evidence": list(r.evidence), "layer": r.layer}
            for r in model.requirements],
        "provenance": [
            {"source_id": p.source_id, "kind": p.kind, "reference": p.reference,
             "version": p.version, "sha256": p.sha256, "notes": p.notes}
            for p in model.provenance],
        "subsystems": [
            {"name": s.name, "dry_mass_kg": str(s.dry_mass_kg),
             "wet_mass_kg": str(s.wet_mass_kg), "power_demand_w": str(s.power_demand_w),
             "delta_v_capability_m_s": str(s.delta_v_capability_m_s),
             "delta_v_required_m_s": str(s.delta_v_required_m_s),
             "data_volume_mbit": str(s.data_volume_mbit),
             "thermal_rejection_w": str(s.thermal_rejection_w)}
            for s in model.subsystems],
    }

def _model_from_budgets(*, mission_id, central_body, frame, epoch_jd,
                        subsystem_names, dry_mass_kg, wet_mass_kg, power_demand_w,
                        delta_v_capability_m_s, delta_v_required_m_s,
                        mass_capacity_kg=None, power_capacity_w=None,
                        link_margin_db=None) -> MissionModel:
    names = tuple(_text(n, "nombre de subsistema") for n in subsystem_names)
    columns = (dry_mass_kg, wet_mass_kg, power_demand_w,
               delta_v_capability_m_s, delta_v_required_m_s)
    lengths = {len(names)} | {len(c) for c in columns}
    if len(lengths) != 1:
        raise ControlError(ControlStatus.INVALID,
                           "una fila por subsistema en cada columna de presupuesto")
    subsystems = tuple(
        SubsystemBudget(names[i], _nonneg(columns[0][i], "masa seca"),
                        _nonneg(columns[1][i], "masa húmeda"),
                        _nonneg(columns[2][i], "potencia"),
                        _nonneg(columns[3][i], "Δv capacidad"),
                        _nonneg(columns[4][i], "Δv requerida"))
        for i in range(len(names)))
    return MissionModel(mission_id, mission_id, central_body, frame, epoch_jd,
                        subsystems=subsystems, mass_capacity_kg=mass_capacity_kg,
                        power_capacity_w=power_capacity_w, link_margin_db=link_margin_db)


def mission_rollup_from_budgets(*, mission_id, central_body, frame, epoch_jd,
                                subsystem_names, dry_mass_kg, wet_mass_kg,
                                power_demand_w, delta_v_capability_m_s,
                                delta_v_required_m_s, mass_capacity_kg=None,
                                power_capacity_w=None,
                                link_margin_db=None) -> MissionRollup:
    """Rollup operable desde filas de presupuesto (para el Workbench de UI)."""
    return mission_rollup(_model_from_budgets(
        mission_id=mission_id, central_body=central_body, frame=frame,
        epoch_jd=epoch_jd, subsystem_names=subsystem_names,
        dry_mass_kg=dry_mass_kg, wet_mass_kg=wet_mass_kg,
        power_demand_w=power_demand_w,
        delta_v_capability_m_s=delta_v_capability_m_s,
        delta_v_required_m_s=delta_v_required_m_s,
        mass_capacity_kg=mass_capacity_kg, power_capacity_w=power_capacity_w,
        link_margin_db=link_margin_db))


def mission_report_markdown(model: MissionModel) -> str:
    """Informe reproducible de misión (AE-REP-001 básico): presupuestos
    integrados, requisitos con evidencia, procedencia e incidencias.
    Determinista para un modelo dado (sin marcas de tiempo)."""
    roll = mission_rollup(model)
    lines = [
        f"# Informe de misión — {model.name} ({model.mission_id})",
        "",
        f"Esquema: {SYSTEM_MODEL_VERSION} | Cuerpo central: {model.central_body} | "
        f"Marco: {model.frame} | Epoch JD: {model.epoch_jd}",
        "",
        "## Presupuestos integrados",
        "",
        f"- Masa seca total: {roll.total_dry_mass_kg} kg",
        f"- Masa húmeda total: {roll.total_wet_mass_kg} kg",
        f"- Potencia demandada total: {roll.total_power_w} W",
        f"- Δv capacidad total: {roll.total_delta_v_capability_m_s} m/s",
        f"- Δv requerida total: {roll.total_delta_v_required_m_s} m/s",
        f"- Margen de Δv: {roll.delta_v_margin_m_s} m/s",
        f"- Volumen de datos total: {roll.total_data_volume_mbit} Mbit",
        f"- Rechazo térmico total: {roll.total_thermal_rejection_w} W",
        f"- Estado del rollup: {'LISTO' if roll.ready else 'CON INCIDENCIAS'}",
        "",
        "## Subsistemas",
        "",
    ]
    for sub in model.subsystems:
        lines.append(
            f"- {sub.name}: seca {sub.dry_mass_kg} kg, húmeda {sub.wet_mass_kg} kg, "
            f"potencia {sub.power_demand_w} W, Δv {sub.delta_v_required_m_s}/"
            f"{sub.delta_v_capability_m_s} m/s")
    lines += ["", "## Requisitos y evidencia", ""]
    if model.requirements:
        for req in model.requirements:
            ev = ", ".join(req.evidence) if req.evidence else "sin evidencia"
            lines.append(f"- {req.req_id} [{req.status}] {ev}")
    else:
        lines.append("- sin requisitos declarados en el modelo")
    lines += ["", "## Procedencia", ""]
    if model.provenance:
        for prov in model.provenance:
            sha = prov.sha256 if prov.sha256 else "sin SHA256"
            lines.append(f"- {prov.source_id} ({prov.kind}): {prov.reference} [{sha}]")
    else:
        lines.append("- sin procedencia declarada en el modelo")
    lines += ["", "## Incidencias", ""]
    if roll.issues:
        lines.extend(f"- {issue}" for issue in roll.issues)
    else:
        lines.append("- ninguna")
    return "\n".join(lines) + "\n"




def _fine_decimal(value, label):
    if isinstance(value, bool):
        raise ControlError(ControlStatus.INVALID, f"{label}: valor no válido")
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except Exception:
        raise ControlError(ControlStatus.INVALID, f"{label}: valor no válido")


def mission_rollup_from_fine_budgets(*, mission_id, central_body, frame,
                                     epoch_jd, subsystem_names, dry_mass_kg,
                                     wet_mass_kg, delta_v_required_m_s,
                                     eps_inputs=(), thermal_inputs=(),
                                     propulsion_inputs=(), attitude_inputs=(),
                                     mass_capacity_kg=None,
                                     power_capacity_w=None,
                                     link_margin_db=None, link_leg=None,
                                     required_ebno_db=None) -> MissionRollup:
    """Rollup con presupuestos finos por subsistema (AE-SYS-003, capa 85):
    cada campo fino se calcula con su kernel sectorial en vez de
    teclearse a mano — potencia desde `eps_orbit_power_profile` (media
    ponderada sol/eclipse de las cargas del perfil, que además valida
    SOC factible), rechazo térmico desde `thermal_node_network_
    steady_state` (suma de potencias externas, balance estacionario) y
    Δv capacidad desde `tsiolkovsky`—. Las tuplas de entradas van
    alineadas con `subsystem_names` (vacías = sin fino; `None` en una
    fila = ese campo queda a 0). La entrada de actitud (capa 283) es
    (par de perturbación, tiempo de acumulación, inercia de rueda,
    potencia de rueda): valida el dimensionado con
    `reaction_wheel_sizing` y suma la potencia de la rueda (dato) a la
    demanda del subsistema. El margen de enlace puede calcularse
    con `forward_budget(link_leg)` menos `required_ebno_db` (ambos o
    ninguno; si se pasa el leg no se acepta también `link_margin_db`)."""
    from dataclasses import replace as _replace

    names = tuple(subsystem_names)
    ctx = make_context()

    def _aligned(entries, label):
        entries = tuple(entries)
        if len(entries) not in (0, len(names)):
            raise ControlError(ControlStatus.INVALID,
                               f"{label}: una entrada por subsistema o ninguna")
        return entries

    eps_entries = _aligned(eps_inputs, "eps_inputs")
    th_entries = _aligned(thermal_inputs, "thermal_inputs")
    prop_entries = _aligned(propulsion_inputs, "propulsion_inputs")
    att_entries = _aligned(attitude_inputs, "attitude_inputs")
    margin = link_margin_db
    if (link_leg is None) != (required_ebno_db is None):
        raise ControlError(ControlStatus.INVALID,
                           "link_leg y required_ebno_db van juntos o ninguno")
    if link_leg is not None:
        if link_margin_db is not None:
            raise ControlError(ControlStatus.INVALID,
                               "pasa link_leg o link_margin_db, no ambos")
        from academic_core.domain.circuits.satcom.synthesis import \
            forward_budget
        budget = forward_budget(link_leg)
        margin = ctx.subtract(budget.ebno_db,
                              _fine_decimal(required_ebno_db, "Eb/N0 requerida"))
    zeros = tuple(Decimal(0) for _ in names)
    model = _model_from_budgets(
        mission_id=mission_id, central_body=central_body, frame=frame,
        epoch_jd=epoch_jd, subsystem_names=names, dry_mass_kg=dry_mass_kg,
        wet_mass_kg=wet_mass_kg, power_demand_w=zeros,
        delta_v_capability_m_s=zeros,
        delta_v_required_m_s=delta_v_required_m_s,
        mass_capacity_kg=mass_capacity_kg, power_capacity_w=power_capacity_w,
        link_margin_db=margin)
    subs = list(model.subsystems)
    if eps_entries:
        from academic_core.domain.circuits.orbital.spacecraft_systems import \
            eps_orbit_power_profile
        keys = ("orbital_period_s", "eclipse_duration_s",
                "solar_array_power_w", "load_sun_w", "load_eclipse_w",
                "battery_capacity_ah", "bus_voltage_v",
                "depth_of_discharge_limit", "charge_efficiency",
                "discharge_efficiency", "num_orbits", "initial_soc")
        for idx, entry in enumerate(eps_entries):
            if entry is None:
                continue
            try:
                vals = tuple(entry)
            except TypeError:
                raise ControlError(ControlStatus.INVALID,
                                   f"eps de {names[idx]}: tupla de 12")
            if len(vals) != 12:
                raise ControlError(ControlStatus.INVALID,
                                   f"eps de {names[idx]}: tupla de 12")
            kw = {}
            for key, v in zip(keys, vals):
                if key == "num_orbits":
                    iv = _fine_decimal(v, key)
                    if iv != iv.to_integral_value():
                        raise ControlError(ControlStatus.INVALID,
                                           "num_orbits: entero")
                    kw[key] = int(iv)
                else:
                    kw[key] = _fine_decimal(v, key)
            eps_orbit_power_profile(**kw)
            period, eclipse = kw["orbital_period_s"], kw["eclipse_duration_s"]
            avg = ctx.divide(ctx.add(
                ctx.multiply(kw["load_sun_w"], ctx.subtract(period, eclipse)),
                ctx.multiply(kw["load_eclipse_w"], eclipse)), period)
            subs[idx] = _replace(subs[idx], power_demand_w=avg)
    if th_entries:
        from academic_core.domain.circuits.orbital.spacecraft_systems import \
            thermal_node_network_steady_state
        for idx, entry in enumerate(th_entries):
            if entry is None:
                continue
            try:
                n_raw, links, boundaries, external = entry
            except (TypeError, ValueError):
                raise ControlError(ControlStatus.INVALID,
                                   f"térmica de {names[idx]}: tupla de 4")
            n_val = _fine_decimal(n_raw, "num_nodes")
            if n_val != n_val.to_integral_value():
                raise ControlError(ControlStatus.INVALID, "num_nodes: entero")
            external_dec = tuple(_fine_decimal(v, "potencia externa")
                                 for v in external)
            thermal_node_network_steady_state(
                num_nodes=int(n_val), links=links, boundaries=boundaries,
                external_power_w=external_dec)
            rejection = sum(external_dec, Decimal(0))
            subs[idx] = _replace(subs[idx], thermal_rejection_w=rejection)
    if prop_entries:
        from academic_core.domain.circuits.orbital.rocket import tsiolkovsky
        for idx, entry in enumerate(prop_entries):
            if entry is None:
                continue
            try:
                m0_raw, mf_raw, ve_raw = entry
            except (TypeError, ValueError):
                raise ControlError(ControlStatus.INVALID,
                                   f"propulsión de {names[idx]}: tupla de 3")
            burn = tsiolkovsky(_fine_decimal(m0_raw, "masa inicial"),
                               _fine_decimal(mf_raw, "masa final"),
                               _fine_decimal(ve_raw, "velocidad de escape"))
            subs[idx] = _replace(subs[idx],
                                 delta_v_capability_m_s=burn.delta_v_m_s)
    if att_entries:
        from academic_core.domain.circuits.orbital.attitude_dynamics import \
            reaction_wheel_sizing
        for idx, entry in enumerate(att_entries):
            if entry is None:
                continue
            try:
                tau_raw, t_raw, inertia_raw, wpower_raw = entry
            except (TypeError, ValueError):
                raise ControlError(ControlStatus.INVALID,
                                   f"actitud de {names[idx]}: tupla de 4")
            reaction_wheel_sizing(
                disturbance_torque_n_m=_fine_decimal(tau_raw, "par de perturbación"),
                accumulation_time_s=_fine_decimal(t_raw, "tiempo de acumulación"),
                wheel_inertia_kg_m2=_fine_decimal(inertia_raw, "inercia de rueda"))
            wp = _fine_decimal(wpower_raw, "potencia de rueda")
            if wp < 0:
                raise ControlError(ControlStatus.INVALID,
                                   "potencia de rueda: >= 0")
            subs[idx] = _replace(subs[idx],
                                 power_demand_w=ctx.add(subs[idx].power_demand_w, wp))
    model = _replace(model, subsystems=tuple(subs))
    return mission_rollup(model)


@dataclass(frozen=True)
class FleetRollup:
    """Agregado multi-misión (AE-SYS-003, capa 283): totales de la flota,
    márgenes mìnimos entre misiones (None si ninguna declara capacidad),
    `ready` solo si todas las misiones están listas e incidencias
    prefijadas por misión."""

    mission_ids: tuple
    count: int
    total_dry_mass_kg: Decimal
    total_wet_mass_kg: Decimal
    total_power_w: Decimal
    total_delta_v_capability_m_s: Decimal
    total_delta_v_required_m_s: Decimal
    total_data_volume_mbit: Decimal
    total_thermal_rejection_w: Decimal
    mass_margin_kg: Decimal | None
    power_margin_w: Decimal | None
    delta_v_margin_m_s: Decimal
    link_margin_db: Decimal | None
    ready: bool
    per_mission: tuple
    issues: tuple


def mission_fleet_rollup(models) -> FleetRollup:
    """Rollup de una flota de modelos (AE-SYS-003, capa 283). Flota vacía
    o elementos que no son MissionModel: INVALID."""
    models = tuple(models)
    if not models:
        raise ControlError(ControlStatus.INVALID, "flota: hace falta al menos una misión")
    rolls = []
    for m in models:
        if not isinstance(m, MissionModel):
            raise ControlError(ControlStatus.INVALID, "flota: MissionModel esperado")
        rolls.append(mission_rollup(m))
    ctx = make_context()

    def _total(attr):
        acc = Decimal(0)
        for r in rolls:
            acc = ctx.add(acc, getattr(r, attr))
        return acc

    def _min_margin(attr):
        vals = [getattr(r, attr) for r in rolls if getattr(r, attr) is not None]
        return min(vals) if vals else None

    issues = []
    for r in rolls:
        issues.extend(f"{r.mission_id}: {i}" for i in r.issues)
    return FleetRollup(
        mission_ids=tuple(r.mission_id for r in rolls),
        count=len(rolls),
        total_dry_mass_kg=_total("total_dry_mass_kg"),
        total_wet_mass_kg=_total("total_wet_mass_kg"),
        total_power_w=_total("total_power_w"),
        total_delta_v_capability_m_s=_total("total_delta_v_capability_m_s"),
        total_delta_v_required_m_s=_total("total_delta_v_required_m_s"),
        total_data_volume_mbit=_total("total_data_volume_mbit"),
        total_thermal_rejection_w=_total("total_thermal_rejection_w"),
        mass_margin_kg=_min_margin("mass_margin_kg"),
        power_margin_w=_min_margin("power_margin_w"),
        delta_v_margin_m_s=min(r.delta_v_margin_m_s for r in rolls),
        link_margin_db=_min_margin("link_margin_db"),
        ready=all(r.ready for r in rolls),
        per_mission=tuple((r.mission_id, r.ready, r.delta_v_margin_m_s) for r in rolls),
        issues=tuple(issues))





def mission_model_from_dict(data) -> MissionModel:
    """Inversa de `mission_model_to_dict` (AE-SYS-001/003, capa 286): reconstruye
    el modelo validando esquema y claves; los Decimal via texto se reconvierten
    con `_fine_decimal`. Dict ajeno o esquema distinto: INVALID."""
    if not isinstance(data, dict):
        raise ControlError(ControlStatus.INVALID, "modelo: dict de mission_model_to_dict esperado")
    if data.get("schema", SYSTEM_MODEL_VERSION) != SYSTEM_MODEL_VERSION:
        raise ControlError(ControlStatus.INVALID, "modelo: esquema no soportado")
    try:
        def _opt(v):
            return None if v is None else _fine_decimal(v, "valor de modelo")

        requirements = tuple(
            Requirement(r["req_id"], r["status"], tuple(r["evidence"]), r["layer"])
            for r in data.get("requirements", []))
        provenance = tuple(
            ProvenanceEntry(source_id=pv["source_id"], kind=pv["kind"],
                            reference=pv["reference"], version=pv.get("version"),
                            sha256=pv.get("sha256"), notes=pv.get("notes"))
            for pv in data.get("provenance", []))
        subsystems = tuple(
            SubsystemBudget(
                s["name"], _fine_decimal(s["dry_mass_kg"], "masa seca"),
                _fine_decimal(s["wet_mass_kg"], "masa húmeda"),
                _fine_decimal(s["power_demand_w"], "potencia"),
                _fine_decimal(s["delta_v_capability_m_s"], "Δv capacidad"),
                _fine_decimal(s["delta_v_required_m_s"], "Δv requerida"),
                _fine_decimal(s["data_volume_mbit"], "datos"),
                _fine_decimal(s["thermal_rejection_w"], "rechazo térmico"))
            for s in data["subsystems"])
        return MissionModel(
            data["mission_id"], data["name"], data["central_body"], data["frame"],
            _fine_decimal(data["epoch_jd"], "epoch JD"),
            subsystems=subsystems, requirements=requirements, provenance=provenance,
            mass_capacity_kg=_opt(data.get("mass_capacity_kg")),
            power_capacity_w=_opt(data.get("power_capacity_w")),
            link_margin_db=_opt(data.get("link_margin_db")))
    except ControlError:
        raise
    except (KeyError, TypeError, AttributeError) as exc:
        raise ControlError(ControlStatus.INVALID,
                           f"modelo: dict de mission_model_to_dict esperado ({exc})")


def mission_fleet_rollup_from_dicts(models) -> FleetRollup:
    """Rollup de flota desde dicts de `mission_model_to_dict` (Workbench,
    AE-SYS-003 capa 286): cada dict se reconstruye con
    `mission_model_from_dict` y se agrega con `mission_fleet_rollup`."""
    if not isinstance(models, (list, tuple)):
        raise ControlError(ControlStatus.INVALID, "flota: lista de dicts de modelo")
    return mission_fleet_rollup(tuple(mission_model_from_dict(m) for m in models))


def mission_report_from_ops_simulation(model: MissionModel, *, ops_params) -> str:
    """Informe completo alimentado con la telemetría de la propia
    simulación de operaciones (AE-REP-001, capa 286): ejecuta
    `mission_operations_simulation(**ops_params)` y anexa el resultado
    al informe del modelo. La telemetría es la del simulador del
    motor con esos parámetros (ningún dato de vuelo inventado);
    ops_params debe ser un dict con los parámetros de la ops-sim."""
    if not isinstance(model, MissionModel):
        raise ControlError(ControlStatus.INVALID, "modelo: MissionModel esperado")
    if not isinstance(ops_params, dict):
        raise ControlError(ControlStatus.INVALID, "ops_params: dict de parámetros de la ops-sim")
    from academic_core.domain.circuits.orbital.mission_operations import (
        mission_operations_simulation,
    )

    ops_result = mission_operations_simulation(**ops_params)
    return mission_full_report_markdown(model, ops_result=ops_result)
def mission_full_report_markdown(model: MissionModel, *, ops_result=None,
                                 link_result=None,
                                 ascent_sequence=None) -> str:
    """Informe completo de misión (AE-REP-001, capa 87): extiende el
    informe por modelo con márgenes de masa/potencia/enlace, detalle
    completo por subsistema (datos y térmica incluidos), conteo de
    requisitos por estado y anexos opcionales de sectores ya calculados
    (operaciones, enlace, secuencia de ascenso), validados por campos.
    Determinista para unas entradas dadas (sin marcas de tiempo)."""
    roll = mission_rollup(model)

    def _require(obj, fields, label):
        if obj is not None and any(not hasattr(obj, f) for f in fields):
            raise ControlError(ControlStatus.INVALID,
                               f"anexo {label}: faltan campos {fields}")

    _require(ops_result, ("min_soc", "final_soc", "temp_min_k", "temp_max_k",
                          "final_mode", "total_downlinked_bits",
                          "mode_transitions", "fault_events"), "operaciones")
    _require(link_result, ("direction", "eirp_dbw", "fspl_db", "received_dbw",
                           "g_over_t_dbk", "cn0_dbhz", "cn_db", "ebno_db"),
             "enlace")
    _require(ascent_sequence, ("events", "total_ideal_dv_m_s",
                               "final_mass_kg"), "ascenso")

    def _margin(value, label):
        return f"- Margen de {label}: {value}" if value is not None \
            else f"- Margen de {label}: sin capacidad declarada"

    lines = [
        f"# Informe completo de misión — {model.name} ({model.mission_id})",
        "",
        f"Esquema: {SYSTEM_MODEL_VERSION} | Cuerpo central: "
        f"{model.central_body} | Marco: {model.frame} | "
        f"Epoch JD: {model.epoch_jd}",
        "",
        "## Resumen de estado",
        "",
        f"- Estado del rollup: {'LISTO' if roll.ready else 'CON INCIDENCIAS'}",
        "- Requisitos por estado: "
        + ", ".join(f"{status}={count}"
                    for status, count in roll.requirement_counts),
        "",
        "## Presupuestos integrados",
        "",
        f"- Masa seca total: {roll.total_dry_mass_kg} kg",
        f"- Masa húmeda total: {roll.total_wet_mass_kg} kg",
        _margin(roll.mass_margin_kg, "masa"),
        f"- Potencia demandada total: {roll.total_power_w} W",
        _margin(roll.power_margin_w, "potencia"),
        f"- Δv capacidad total: {roll.total_delta_v_capability_m_s} m/s",
        f"- Δv requerida total: {roll.total_delta_v_required_m_s} m/s",
        f"- Margen de Δv: {roll.delta_v_margin_m_s} m/s",
        f"- Volumen de datos total: {roll.total_data_volume_mbit} Mbit",
        f"- Rechazo térmico total: {roll.total_thermal_rejection_w} W",
        _margin(roll.link_margin_db, "enlace (dB)"),
        "",
        "## Subsistemas",
        "",
    ]
    for sub in model.subsystems:
        lines.append(
            f"- {sub.name}: seca {sub.dry_mass_kg} kg, "
            f"húmeda {sub.wet_mass_kg} kg, potencia {sub.power_demand_w} W, "
            f"Δv {sub.delta_v_required_m_s}/{sub.delta_v_capability_m_s} m/s, "
            f"datos {sub.data_volume_mbit} Mbit, "
            f"térmica {sub.thermal_rejection_w} W")
    lines += ["", "## Requisitos y evidencia", ""]
    if model.requirements:
        for req in model.requirements:
            ev = ", ".join(req.evidence) if req.evidence else "sin evidencia"
            lines.append(f"- {req.req_id} [{req.status}] {ev}")
    else:
        lines.append("- sin requisitos declarados en el modelo")
    lines += ["", "## Procedencia", ""]
    if model.provenance:
        for prov in model.provenance:
            sha = prov.sha256 if prov.sha256 else "sin SHA256"
            lines.append(f"- {prov.source_id} ({prov.kind}): "
                         f"{prov.reference} [{sha}]")
    else:
        lines.append("- sin procedencia declarada en el modelo")
    lines += ["", "## Incidencias", ""]
    if roll.issues:
        lines.extend(f"- {issue}" for issue in roll.issues)
    else:
        lines.append("- ninguna")
    if ops_result is not None:
        lines += ["", "## Anexo: operaciones", "",
                  f"- SOC mínimo: {ops_result.min_soc}",
                  f"- SOC final: {ops_result.final_soc}",
                  f"- Temperatura (°K): {ops_result.temp_min_k} .. "
                  f"{ops_result.temp_max_k}",
                  f"- Modo final: {ops_result.final_mode}",
                  f"- Bits descargados: {ops_result.total_downlinked_bits}",
                  f"- Transiciones de modo: {len(ops_result.mode_transitions)}",
                  f"- Eventos de fallo: {len(ops_result.fault_events)}"]
    if link_result is not None:
        lines += ["", "## Anexo: enlace", "",
                  f"- Dirección: {link_result.direction}",
                  f"- EIRP: {link_result.eirp_dbw} dBW",
                  f"- FSPL: {link_result.fspl_db} dB",
                  f"- Recibido: {link_result.received_dbw} dBW",
                  f"- G/T: {link_result.g_over_t_dbk} dB/K",
                  f"- C/N0: {link_result.cn0_dbhz} dBHz",
                  f"- C/N: {link_result.cn_db} dB",
                  f"- Eb/N0: {link_result.ebno_db} dB"]
    if ascent_sequence is not None:
        lines += ["", "## Anexo: ascenso (eventos)", "",
                  f"- Δv ideal total: {ascent_sequence.total_ideal_dv_m_s} m/s",
                  f"- Masa final: {ascent_sequence.final_mass_kg} kg",
                  f"- Eventos: {len(ascent_sequence.events)}"]
        for ev in ascent_sequence.events:
            lines.append(
                f"  - t={ev.time_s} s [{ev.kind}] etapa {ev.stage_index}: "
                f"masa {ev.mass_after_kg} kg, "
                f"Δv ideal acum. {ev.cumulative_ideal_dv_m_s} m/s")
    return "\n".join(lines) + "\n"


def mission_full_report_from_budgets(*, mission_id, central_body, frame,
                                     epoch_jd, subsystem_names, dry_mass_kg,
                                     wet_mass_kg, power_demand_w,
                                     delta_v_capability_m_s,
                                     delta_v_required_m_s,
                                     mass_capacity_kg=None,
                                     power_capacity_w=None,
                                     link_margin_db=None,
                                     ops_result=None, link_result=None,
                                     ascent_sequence=None) -> str:
    """Informe completo operable desde filas de presupuesto (Workbench)."""
    return mission_full_report_markdown(_model_from_budgets(
        mission_id=mission_id, central_body=central_body, frame=frame,
        epoch_jd=epoch_jd, subsystem_names=subsystem_names,
        dry_mass_kg=dry_mass_kg, wet_mass_kg=wet_mass_kg,
        power_demand_w=power_demand_w,
        delta_v_capability_m_s=delta_v_capability_m_s,
        delta_v_required_m_s=delta_v_required_m_s,
        mass_capacity_kg=mass_capacity_kg, power_capacity_w=power_capacity_w,
        link_margin_db=link_margin_db),
        ops_result=ops_result, link_result=link_result,
        ascent_sequence=ascent_sequence)

def mission_report_from_budgets(*, mission_id, central_body, frame, epoch_jd,
                                subsystem_names, dry_mass_kg, wet_mass_kg,
                                power_demand_w, delta_v_capability_m_s,
                                delta_v_required_m_s, mass_capacity_kg=None,
                                power_capacity_w=None,
                                link_margin_db=None) -> str:
    """Informe de misión operable desde filas de presupuesto (Workbench)."""
    return mission_report_markdown(_model_from_budgets(
        mission_id=mission_id, central_body=central_body, frame=frame,
        epoch_jd=epoch_jd, subsystem_names=subsystem_names,
        dry_mass_kg=dry_mass_kg, wet_mass_kg=wet_mass_kg,
        power_demand_w=power_demand_w,
        delta_v_capability_m_s=delta_v_capability_m_s,
        delta_v_required_m_s=delta_v_required_m_s,
        mass_capacity_kg=mass_capacity_kg, power_capacity_w=power_capacity_w,
        link_margin_db=link_margin_db))