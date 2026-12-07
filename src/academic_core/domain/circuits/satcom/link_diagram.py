"""Diagramas de enlace como modelo calculable (``ae-link-diagram/1``).

Un diagrama es una cadena ordenada de bloques tipados: fuente (potencia o
PIRE), alimentadores, antena transmisora, contorno de huella, espacio libre,
atenuaciones del medio, antena receptora y receptor (T_sys, B). El mismo objeto
se evalúa (nivel de potencia tras cada bloque, C, N, C/N, C/N0) y se dibuja
(SVG): cada caja del dibujo lleva el ``id`` del bloque del modelo, de modo que
la correspondencia diagrama↔modelo es comprobable.

Reglas de orden (fallo cerrado si no se cumplen):
fuente → [alimentador | antena Tx | contorno]* → trayecto (espacio libre o
atenuación) → [antena Rx | alimentador]* → receptor (opcional, al final). Un
diagrama solo de transmisión (sin trayecto ni receptor) es válido: da la PIRE.
Una «fuente PIRE» ya incluye antena y alimentador de transmisión: tras ella no
se admite antena Tx.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.circuits.comms.metrics import to_db10
from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_pi, make_context
from academic_core.domain.circuits.satcom.antennas import gain_linear_from_aperture
from academic_core.domain.circuits.satcom.constants import wavelength_m
from academic_core.domain.circuits.satcom.metrics import k_dbw_per_k_hz

ENGINE_VERSION = "ae-link-diagram/1"

_D = Decimal
_GHZ = _D("1E9")
_MHZ = _D("1E6")
_KM = _D(1000)

KINDS = ("source_power", "source_eirp", "feeder", "tx_antenna", "contour", "free_space", "medium",
         "rx_antenna", "rx_antenna_aperture", "receiver")
_TX_SIDE = {"feeder", "tx_antenna", "contour"}
_PATH = {"free_space", "medium"}
_RX_SIDE = {"rx_antenna", "rx_antenna_aperture", "feeder"}


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = _D(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


@dataclass(frozen=True)
class Block:
    """Bloque del diagrama. ``params`` según ``kind``:

    - source_power: power_w | power_dbw          - source_eirp: eirp_dbw
    - feeder: loss_db (≥ 0)                      - tx_antenna / rx_antenna: gain_dbi
    - contour: relative_db (≤ 0)                 - free_space: distance_km, frequency_ghz
    - medium: loss_db (≥ 0, gases/lluvia/…)       - rx_antenna_aperture: area_m2, frequency_ghz[, efficiency] (sin eficiencia: el área es
      apertura efectiva, η = 1)
    - receiver: system_temperature_k, bandwidth_mhz[, threshold_cn_db]
    """

    id: str
    kind: str
    label: str
    params: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise _fail(ControlStatus.INVALID, f"tipo de bloque desconocido: {self.kind!r}")
        if not isinstance(self.id, str) or not self.id.strip():
            raise _fail(ControlStatus.INVALID, "cada bloque necesita un id")


@dataclass(frozen=True)
class Stage:
    block_id: str
    kind: str
    delta_db: Decimal          # ganancia (+) o pérdida (−) del bloque
    level_dbw: Decimal         # nivel tras el bloque (PIRE en el lado Tx, C en el Rx)


@dataclass(frozen=True)
class DiagramResult:
    stages: tuple
    eirp_dbw: Decimal | None
    carrier_dbw: Decimal
    noise_dbw: Decimal | None
    cn_db: Decimal | None
    cn0_dbhz: Decimal | None
    margin_db: Decimal | None = None


def _validate_order(blocks: tuple) -> None:
    if len(blocks) < 2:
        raise _fail(ControlStatus.INVALID, "un diagrama necesita al menos dos bloques")
    ids = [b.id for b in blocks]
    if len(set(ids)) != len(ids):
        raise _fail(ControlStatus.INVALID, "ids de bloque repetidos")
    if blocks[0].kind not in ("source_power", "source_eirp"):
        raise _fail(ControlStatus.INVALID, "el primer bloque debe ser una fuente")
    phase = "tx"
    has_path = False
    for i, b in enumerate(blocks[1:], start=1):
        if b.kind in ("source_power", "source_eirp"):
            raise _fail(ControlStatus.INVALID, "solo puede haber una fuente")
        if b.kind == "receiver":
            if i != len(blocks) - 1:
                raise _fail(ControlStatus.INVALID, "el receptor debe ser el último bloque")
            if not has_path:
                raise _fail(ControlStatus.INVALID, "receptor sin trayecto")
            continue
        if phase == "tx":
            if b.kind in _PATH:
                phase, has_path = "path", True
            elif b.kind == "tx_antenna" and blocks[0].kind == "source_eirp":
                raise _fail(ControlStatus.INVALID, "una fuente PIRE ya incluye la antena transmisora")
            elif b.kind not in _TX_SIDE:
                raise _fail(ControlStatus.INVALID, f"bloque {b.id} ({b.kind}) fuera de orden en el lado Tx")
        elif phase == "path":
            if b.kind in _PATH:
                continue
            if b.kind in ("rx_antenna", "rx_antenna_aperture"):
                phase = "rx"
            else:
                raise _fail(ControlStatus.INVALID, f"bloque {b.id} ({b.kind}) fuera de orden tras el trayecto")
        else:
            if b.kind not in _RX_SIDE or b.kind in ("rx_antenna", "rx_antenna_aperture"):
                raise _fail(ControlStatus.INVALID, f"bloque {b.id} ({b.kind}) fuera de orden en el lado Rx")
    if phase == "rx" and not has_path:
        raise _fail(ControlStatus.INVALID, "lado Rx sin trayecto")


def _delta(b: Block, ctx) -> Decimal:
    p = b.params
    if b.kind in ("feeder", "medium"):
        loss = _dec(p.get("loss_db"), f"{b.id}.loss_db")
        if loss < 0:
            raise _fail(ControlStatus.INVALID, f"{b.id}: pérdida ≥ 0")
        return -loss
    if b.kind in ("tx_antenna", "rx_antenna"):
        return _dec(p.get("gain_dbi"), f"{b.id}.gain_dbi")
    if b.kind == "contour":
        c = _dec(p.get("relative_db"), f"{b.id}.relative_db")
        if c > 0:
            raise _fail(ControlStatus.INVALID, f"{b.id}: contorno ≤ 0 dB")
        return c
    if b.kind == "free_space":
        d = _dec(p.get("distance_km"), f"{b.id}.distance_km")
        f = _dec(p.get("frequency_ghz"), f"{b.id}.frequency_ghz")
        if d <= 0 or f <= 0:
            raise _fail(ControlStatus.INVALID, f"{b.id}: distancia y frecuencia > 0")
        lam = wavelength_m(ctx.multiply(f, _GHZ))
        return -ctx.multiply(20, ctx.log10(ctx.divide(ctx.multiply(ctx.multiply(4, decimal_pi()),
                                                                   ctx.multiply(d, _KM)), lam)))
    if b.kind == "rx_antenna_aperture":
        a = _dec(p.get("area_m2"), f"{b.id}.area_m2")
        f = _dec(p.get("frequency_ghz"), f"{b.id}.frequency_ghz")
        eta = _dec(p.get("efficiency", 1), f"{b.id}.efficiency")
        if f <= 0:
            raise _fail(ControlStatus.INVALID, f"{b.id}: frecuencia > 0")
        return to_db10(gain_linear_from_aperture(a, wavelength_m(ctx.multiply(f, _GHZ)), eta))
    raise _fail(ControlStatus.INVALID, f"{b.id}: el bloque {b.kind} no aporta ganancia")


def evaluate(blocks: tuple) -> DiagramResult:
    """Nivel tras cada bloque, PIRE (antes del trayecto), C, N = kTB, C/N y C/N0."""
    blocks = tuple(blocks)
    for b in blocks:
        if not isinstance(b, Block):
            raise _fail(ControlStatus.INVALID, "el diagrama solo admite Block")
    _validate_order(blocks)
    ctx = make_context()
    src = blocks[0]
    if src.kind == "source_eirp":
        level = _dec(src.params.get("eirp_dbw"), f"{src.id}.eirp_dbw")
    elif "power_w" in src.params:
        pw = _dec(src.params["power_w"], f"{src.id}.power_w")
        if pw <= 0:
            raise _fail(ControlStatus.INVALID, f"{src.id}: potencia > 0")
        level = to_db10(pw)
    else:
        level = _dec(src.params.get("power_dbw"), f"{src.id}.power_dbw")
    stages = [Stage(src.id, src.kind, _D(0), level)]
    eirp = None
    receiver = None
    for b in blocks[1:]:
        if b.kind == "receiver":
            receiver = b
            break
        if b.kind in _PATH and eirp is None:
            eirp = level
        d = _delta(b, ctx)
        level = ctx.add(level, d)
        stages.append(Stage(b.id, b.kind, d, level))
    if eirp is None:
        eirp = level
    noise = cn = cn0 = None
    if receiver is not None:
        t = _dec(receiver.params.get("system_temperature_k"), f"{receiver.id}.system_temperature_k")
        bw = _dec(receiver.params.get("bandwidth_mhz"), f"{receiver.id}.bandwidth_mhz")
        if t <= 0 or bw <= 0:
            raise _fail(ControlStatus.INVALID, f"{receiver.id}: T y B > 0")
        n0 = ctx.add(k_dbw_per_k_hz(), to_db10(t))
        noise = ctx.add(n0, to_db10(ctx.multiply(bw, _MHZ)))
        cn = ctx.subtract(level, noise)
        cn0 = ctx.subtract(level, n0)
        if "threshold_cn_db" in receiver.params:
            margin = ctx.subtract(cn, _dec(receiver.params["threshold_cn_db"], f"{receiver.id}.threshold_cn_db"))
            return DiagramResult(tuple(stages), eirp, level, noise, cn, cn0, margin)
    return DiagramResult(tuple(stages), eirp, level, noise, cn, cn0)


def _fmt(v: Decimal) -> str:
    return format(v.quantize(_D("0.01")), "f")


def to_svg(blocks: tuple, result: DiagramResult | None = None) -> str:
    """Dibujo SVG: una caja por bloque, en orden, con ``data-block-id`` = id del modelo y,
    si se da ``result``, el nivel tras el bloque. Sin dependencias externas."""
    blocks = tuple(blocks)
    _validate_order(blocks)
    levels = {s.block_id: s.level_dbw for s in result.stages} if result else {}
    w, h, gap = 150, 70, 40
    width = len(blocks) * (w + gap) + gap
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{h + 80}" '
             f'data-engine="{ENGINE_VERSION}">']
    for i, b in enumerate(blocks):
        x = gap + i * (w + gap)
        label = (b.label.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                 .replace('"', "&quot;"))
        parts.append(f'<g data-block-id="{b.id}" data-kind="{b.kind}">'
                     f'<rect x="{x}" y="20" width="{w}" height="{h}" rx="8" fill="#fff" stroke="#333"/>'
                     f'<text x="{x + w // 2}" y="50" text-anchor="middle" font-size="13">{label}</text>')
        if b.id in levels:
            parts.append(f'<text x="{x + w // 2}" y="72" text-anchor="middle" font-size="11">'
                         f'{_fmt(levels[b.id])} dBW</text>')
        parts.append('</g>')
        if i + 1 < len(blocks):
            parts.append(f'<line x1="{x + w}" y1="{20 + h // 2}" x2="{x + w + gap}" y2="{20 + h // 2}" '
                         f'stroke="#333" marker-end="url(#a)"/>')
    if result is not None and result.cn_db is not None:
        parts.append(f'<text x="{gap}" y="{h + 60}" font-size="13">C/N = {_fmt(result.cn_db)} dB · '
                     f'C/N0 = {_fmt(result.cn0_dbhz)} dBHz</text>')
    parts.append('<defs><marker id="a" markerWidth="8" markerHeight="8" refX="8" refY="4" orient="auto">'
                 '<path d="M0,0 L8,4 L0,8 z"/></marker></defs></svg>')
    return "".join(parts)
