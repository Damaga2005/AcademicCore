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
    if isinstance(value, bool) or not isinstance(value, Decimal) or not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label}: se espera Decimal finito")
    return value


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