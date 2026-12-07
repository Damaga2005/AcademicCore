"""Diagramas de enlace como modelo calculable (``ae-link-diagram/1``).

Un diagrama es una cadena ordenada de bloques tipados: fuente (potencia o
PIRE), alimentadores, antena transmisora, contorno de huella, espacio libre,
atenuaciones del medio, antena receptora y receptor (T_sys, B). El mismo objeto
se evalúa (nivel de potencia tras cada bloque, C, N, C/N, C/N0) y se dibuja
(SVG): cada caja del dibujo lleva el ``id`` del bloque del modelo, de modo que
la correspondencia diagrama↔modelo es comprobable.

Reglas de orden (fallo cerrado si no se cumplen):
fuente → [alimentador | antena Tx | contorno]* → trayecto (espacio libre o
atenuación) → antena Rx → [alimentador | amplificador]* → receptor (opcional, al
final). Un diagrama solo de transmisión (sin trayecto ni receptor) es válido: da
la PIRE. Una «fuente PIRE» ya incluye antena y alimentador de transmisión: tras
ella no se admite antena Tx. Un diagrama solo de ruido empieza por
``antenna_noise`` (temperatura de antena) → [alimentador | amplificador]* →
receptor (obligatorio).

Ruido de la cadena receptora (Friis, referido a los bornes de la antena):
T_e = Σ T_e,i / Π_{j<i} G_j, con alimentador de pérdida L a temperatura física
T_f (290 K por defecto): G = 1/L, T_e = (L − 1)·T_f; amplificador: G y T_e (o
T_e = T0(F − 1), T0 = 290 K); receptor: T_e,r. T_sys(antena) = T_a + T_e y
T_sys en la entrada del receptor = T_sys(antena)·Π G (el mismo punto en que se
mide C), de modo que C/N no depende del punto de referencia. Si el receptor da
``system_temperature_k`` se usa tal cual (modo anterior).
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

ENGINE_VERSION = "ae-link-diagram/3"

_D = Decimal
_GHZ = _D("1E9")
_MHZ = _D("1E6")
_KM = _D(1000)

KINDS = ("source_power", "source_eirp", "feeder", "tx_antenna", "contour", "free_space", "medium",
         "rx_antenna", "rx_antenna_aperture", "amplifier", "antenna_noise", "source_flux", "transponder",
         "receiver")
_TX_SIDE = {"feeder", "tx_antenna", "contour"}
_PATH = {"free_space", "medium"}
_RX_SIDE = {"rx_antenna", "rx_antenna_aperture", "feeder", "amplifier"}
_T0 = _D(290)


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
    - receiver: system_temperature_k | receiver_temperature_k | receiver_noise_figure_db,
      bandwidth_mhz (obligatorio si hay portadora)[, threshold_cn_db]
    - amplifier: gain_db y noise_temperature_k | noise_figure_db (solo en el lado Rx)
    - feeder (lado Rx): loss_db[, physical_temperature_k = 290]
    - rx_antenna / rx_antenna_aperture: [noise_temperature_k] (T_a, para T_sys por la cadena)
    - antenna_noise: temperature_k (inicio de un diagrama solo de ruido)
    - source_flux: flux_dbw_m2, frequency_ghz (densidad de flujo en el receptor: el diagrama empieza
      ya tras el trayecto; nivel = Φ + 10·log10(λ²/4π), potencia de una antena isótropa)
    - receiver con gt_dbk (G/T del terminal, antena incluida): C/N0 = P_iso + G/T − k; no admite antena
      Rx previa; bandwidth_mhz opcional
    - transponder: saturated_eirp_dbw, sfd_dbw_m2, output_backoff_per_input_db[, input_backoff_db]
      (solo en ``evaluate_bent_pipe``; con IBO dada, Φ = SFD − IBO)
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
    system_temperature_k: Decimal | None = None          # en la entrada del receptor
    system_temperature_antenna_k: Decimal | None = None  # referida a los bornes de la antena
    chain_noise_temperature_k: Decimal | None = None     # T_e de la cadena (sin T_a), en la antena
    chain_noise_factor: Decimal | None = None            # 1 + T_e/T0
    flux_dbw_m2: Decimal | None = None                   # densidad de flujo tras el trayecto


def _validate_order(blocks: tuple) -> None:
    if len(blocks) < 2:
        raise _fail(ControlStatus.INVALID, "un diagrama necesita al menos dos bloques")
    ids = [b.id for b in blocks]
    if len(set(ids)) != len(ids):
        raise _fail(ControlStatus.INVALID, "ids de bloque repetidos")
    if blocks[0].kind == "antenna_noise":
        for i, b in enumerate(blocks[1:], start=1):
            if b.kind == "receiver":
                if i != len(blocks) - 1:
                    raise _fail(ControlStatus.INVALID, "el receptor debe ser el último bloque")
            elif b.kind not in ("feeder", "amplifier"):
                raise _fail(ControlStatus.INVALID, f"bloque {b.id} ({b.kind}) no cabe en un diagrama de ruido")
        if blocks[-1].kind != "receiver":
            raise _fail(ControlStatus.INVALID, "un diagrama de ruido termina en el receptor")
        return
    if blocks[0].kind not in ("source_power", "source_eirp", "source_flux"):
        raise _fail(ControlStatus.INVALID, "el primer bloque debe ser una fuente")
    phase = "path" if blocks[0].kind == "source_flux" else "tx"
    has_path = blocks[0].kind == "source_flux"
    for i, b in enumerate(blocks[1:], start=1):
        if b.kind in ("source_power", "source_eirp", "source_flux"):
            raise _fail(ControlStatus.INVALID, "solo puede haber una fuente")
        if b.kind == "transponder":
            raise _fail(ControlStatus.INVALID, "el transpondedor solo se usa en evaluate_bent_pipe")
        if b.kind == "receiver":
            if i != len(blocks) - 1:
                raise _fail(ControlStatus.INVALID, "el receptor debe ser el último bloque")
            if not has_path:
                raise _fail(ControlStatus.INVALID, "receptor sin trayecto")
            continue
        if b.kind == "antenna_noise":
            raise _fail(ControlStatus.INVALID, "antenna_noise solo puede iniciar un diagrama de ruido")
        if b.kind == "amplifier" and phase != "rx":
            raise _fail(ControlStatus.INVALID, f"amplificador {b.id} solo tras la antena receptora")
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
        return ctx.minus(loss)
    if b.kind == "amplifier":
        return _dec(p.get("gain_db"), f"{b.id}.gain_db")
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
        return ctx.minus(ctx.multiply(20, ctx.log10(ctx.divide(ctx.multiply(ctx.multiply(4, decimal_pi()),
                                                                            ctx.multiply(d, _KM)), lam))))
    if b.kind == "rx_antenna_aperture":
        a = _dec(p.get("area_m2"), f"{b.id}.area_m2")
        f = _dec(p.get("frequency_ghz"), f"{b.id}.frequency_ghz")
        eta = _dec(p.get("efficiency", 1), f"{b.id}.efficiency")
        if f <= 0:
            raise _fail(ControlStatus.INVALID, f"{b.id}: frecuencia > 0")
        return to_db10(gain_linear_from_aperture(a, wavelength_m(ctx.multiply(f, _GHZ)), eta))
    raise _fail(ControlStatus.INVALID, f"{b.id}: el bloque {b.kind} no aporta ganancia")


def _iso_db(freq_ghz: Decimal, ctx) -> Decimal:
    """10·log10(λ²/4π): área efectiva de una antena isótropa (dB·m²)."""
    lam = wavelength_m(ctx.multiply(freq_ghz, _GHZ))
    return to_db10(ctx.divide(ctx.multiply(lam, lam), ctx.multiply(4, decimal_pi())))


def _noise_temperature(p: dict, bid: str, t_key: str, nf_key: str) -> Decimal:
    if (t_key in p) == (nf_key in p):
        raise _fail(ControlStatus.INVALID, f"{bid}: dé {t_key} o {nf_key} (uno)")
    if t_key in p:
        t = _dec(p[t_key], f"{bid}.{t_key}")
        if t < 0:
            raise _fail(ControlStatus.INVALID, f"{bid}: temperatura de ruido ≥ 0 K")
        return t
    nf = _dec(p[nf_key], f"{bid}.{nf_key}")
    if nf < 0:
        raise _fail(ControlStatus.INVALID, f"{bid}: figura de ruido ≥ 0 dB")
    ctx = make_context()
    return ctx.multiply(_T0, ctx.subtract(ctx.power(10, ctx.divide(nf, 10)), 1))


def _chain_noise(rx_blocks: tuple, receiver: Block, ctx):
    """Friis desde los bornes de la antena: (T_e de la cadena, ganancia lineal hasta el receptor)."""
    te = _D(0)
    g = _D(1)
    for b in rx_blocks:
        if b.kind == "feeder":
            loss = ctx.power(10, ctx.divide(_dec(b.params.get("loss_db"), f"{b.id}.loss_db"), 10))
            tf = _dec(b.params.get("physical_temperature_k", _T0), f"{b.id}.physical_temperature_k")
            if tf < 0:
                raise _fail(ControlStatus.INVALID, f"{b.id}: temperatura física ≥ 0 K")
            te_i, g_i = ctx.multiply(ctx.subtract(loss, 1), tf), ctx.divide(1, loss)
        else:   # amplifier
            te_i = _noise_temperature(b.params, b.id, "noise_temperature_k", "noise_figure_db")
            g_i = ctx.power(10, ctx.divide(_dec(b.params.get("gain_db"), f"{b.id}.gain_db"), 10))
        te = ctx.add(te, ctx.divide(te_i, g))
        g = ctx.multiply(g, g_i)
    te_r = _noise_temperature(receiver.params, receiver.id, "receiver_temperature_k", "receiver_noise_figure_db")
    te = ctx.add(te, ctx.divide(te_r, g))
    return te, g


def evaluate(blocks: tuple) -> DiagramResult:
    """Nivel tras cada bloque, PIRE (antes del trayecto), C, N = kTB, C/N, C/N0 y, si el receptor
    no da T_sys, el ruido de la cadena receptora por Friis."""
    blocks = tuple(blocks)
    for b in blocks:
        if not isinstance(b, Block):
            raise _fail(ControlStatus.INVALID, "el diagrama solo admite Block")
    _validate_order(blocks)
    ctx = make_context()
    src = blocks[0]
    noise_only = src.kind == "antenna_noise"
    ta = None
    if noise_only:
        ta = _dec(src.params.get("temperature_k"), f"{src.id}.temperature_k")
        if ta < 0:
            raise _fail(ControlStatus.INVALID, f"{src.id}: temperatura de antena ≥ 0 K")
        level = None
        stages = [Stage(src.id, src.kind, _D(0), _D(0))]
    elif src.kind == "source_flux":
        f_src = _dec(src.params.get("frequency_ghz"), f"{src.id}.frequency_ghz")
        if f_src <= 0:
            raise _fail(ControlStatus.INVALID, f"{src.id}: frecuencia > 0")
        level = ctx.add(_dec(src.params.get("flux_dbw_m2"), f"{src.id}.flux_dbw_m2"), _iso_db(f_src, ctx))
    elif src.kind == "source_eirp":
        level = _dec(src.params.get("eirp_dbw"), f"{src.id}.eirp_dbw")
    elif "power_w" in src.params:
        pw = _dec(src.params["power_w"], f"{src.id}.power_w")
        if pw <= 0:
            raise _fail(ControlStatus.INVALID, f"{src.id}: potencia > 0")
        level = to_db10(pw)
    else:
        level = _dec(src.params.get("power_dbw"), f"{src.id}.power_dbw")
    if not noise_only:
        stages = [Stage(src.id, src.kind, _D(0), level)]
    eirp = None
    receiver = None
    rx_chain = []
    after_rx_antenna = noise_only
    path_freq = f_src if src.kind == "source_flux" else None
    p_iso = level if src.kind == "source_flux" else None
    for b in blocks[1:]:
        if b.kind == "receiver":
            receiver = b
            break
        if b.kind in ("rx_antenna", "rx_antenna_aperture"):
            after_rx_antenna = True
            if "noise_temperature_k" in b.params:
                ta = _dec(b.params["noise_temperature_k"], f"{b.id}.noise_temperature_k")
                if ta < 0:
                    raise _fail(ControlStatus.INVALID, f"{b.id}: temperatura de antena ≥ 0 K")
        elif after_rx_antenna:
            rx_chain.append(b)
        if noise_only:
            stages.append(Stage(b.id, b.kind, _delta(b, ctx), _D(0)))
            continue
        if b.kind in _PATH and eirp is None:
            eirp = level
        d = _delta(b, ctx)
        level = ctx.add(level, d)
        stages.append(Stage(b.id, b.kind, d, level))
        if b.kind == "free_space":
            path_freq = _dec(b.params.get("frequency_ghz"), f"{b.id}.frequency_ghz")
        if b.kind in _PATH:
            p_iso = level
    if eirp is None and not noise_only and src.kind != "source_flux":
        eirp = level
    flux = None
    if p_iso is not None and path_freq is not None:
        flux = ctx.subtract(p_iso, _iso_db(path_freq, ctx))
    if receiver is None:
        return DiagramResult(tuple(stages), eirp, level, None, None, None)
    p = receiver.params
    tsys_ant = te_chain = factor = None
    if "gt_dbk" in p:
        if after_rx_antenna or rx_chain:
            raise _fail(ControlStatus.INVALID, f"{receiver.id}: con G/T no se admite antena ni cadena Rx previa")
        if any(k in p for k in ("system_temperature_k", "receiver_temperature_k", "receiver_noise_figure_db")):
            raise _fail(ControlStatus.INVALID, f"{receiver.id}: G/T o temperaturas, no ambas")
        gt = _dec(p["gt_dbk"], f"{receiver.id}.gt_dbk")
        cn0 = ctx.subtract(ctx.add(level, gt), k_dbw_per_k_hz())
        noise = cn = margin = None
        if "bandwidth_mhz" in p:
            bw = _dec(p["bandwidth_mhz"], f"{receiver.id}.bandwidth_mhz")
            if bw <= 0:
                raise _fail(ControlStatus.INVALID, f"{receiver.id}: B > 0")
            cn = ctx.subtract(cn0, to_db10(ctx.multiply(bw, _MHZ)))
            if "threshold_cn_db" in p:
                margin = ctx.subtract(cn, _dec(p["threshold_cn_db"], f"{receiver.id}.threshold_cn_db"))
        return DiagramResult(tuple(stages), eirp, level, noise, cn, cn0, margin, flux_dbw_m2=flux)
    if "system_temperature_k" in p:
        if any(k in p for k in ("receiver_temperature_k", "receiver_noise_figure_db")):
            raise _fail(ControlStatus.INVALID, f"{receiver.id}: T_sys dada o cadena, no ambas")
        if rx_chain and any(b.kind == "amplifier" for b in rx_chain):
            raise _fail(ControlStatus.INVALID, f"{receiver.id}: con amplificadores dé la T del receptor, no T_sys")
        t = _dec(p.get("system_temperature_k"), f"{receiver.id}.system_temperature_k")
        if t <= 0:
            raise _fail(ControlStatus.INVALID, f"{receiver.id}: T > 0")
    else:
        if ta is None:
            raise _fail(ControlStatus.INVALID, f"{receiver.id}: falta la temperatura de antena (noise_temperature_k)")
        te_chain, g = _chain_noise(tuple(rx_chain), receiver, ctx)
        tsys_ant = ctx.add(ta, te_chain)
        t = ctx.multiply(tsys_ant, g)
        factor = ctx.add(1, ctx.divide(te_chain, _T0))
        if t <= 0:
            raise _fail(ControlStatus.INVALID, f"{receiver.id}: T_sys > 0")
    if noise_only:
        return DiagramResult(tuple(stages), None, None, None, None, None, None, t, tsys_ant, te_chain, factor)
    bw = _dec(p.get("bandwidth_mhz"), f"{receiver.id}.bandwidth_mhz")
    if bw <= 0:
        raise _fail(ControlStatus.INVALID, f"{receiver.id}: B > 0")
    n0 = ctx.add(k_dbw_per_k_hz(), to_db10(t))
    noise = ctx.add(n0, to_db10(ctx.multiply(bw, _MHZ)))
    cn = ctx.subtract(level, noise)
    cn0 = ctx.subtract(level, n0)
    margin = None
    if "threshold_cn_db" in p:
        margin = ctx.subtract(cn, _dec(p["threshold_cn_db"], f"{receiver.id}.threshold_cn_db"))
    return DiagramResult(tuple(stages), eirp, level, noise, cn, cn0, margin, t, tsys_ant, te_chain, factor, flux)


def _fmt(v: Decimal) -> str:
    return format(v.quantize(_D("0.01")), "f")


def _draw(blocks: tuple, levels: dict, footer: str | None) -> str:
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
    if footer:
        parts.append(f'<text x="{gap}" y="{h + 60}" font-size="13">{footer}</text>')
    parts.append('<defs><marker id="a" markerWidth="8" markerHeight="8" refX="8" refY="4" orient="auto">'
                 '<path d="M0,0 L8,4 L0,8 z"/></marker></defs></svg>')
    return "".join(parts)


def to_svg(blocks: tuple, result: DiagramResult | None = None) -> str:
    """Dibujo SVG: una caja por bloque, en orden, con ``data-block-id`` = id del modelo y,
    si se da ``result``, el nivel tras el bloque. Sin dependencias externas."""
    blocks = tuple(blocks)
    _validate_order(blocks)
    levels = {}
    if result is not None and result.carrier_dbw is not None:
        levels = {s.block_id: s.level_dbw for s in result.stages}
    footer = None
    if result is not None and result.cn_db is not None:
        footer = f"C/N = {_fmt(result.cn_db)} dB · C/N0 = {_fmt(result.cn0_dbhz)} dBHz"
    elif result is not None and result.cn0_dbhz is not None:
        footer = f"C/N0 = {_fmt(result.cn0_dbhz)} dBHz"
    elif result is not None and result.system_temperature_k is not None:
        footer = f"T_sys = {_fmt(result.system_temperature_k)} K"
    return _draw(blocks, levels, footer)


@dataclass(frozen=True)
class BentPipeResult:
    uplink: DiagramResult
    downlink: DiagramResult
    input_backoff_db: Decimal
    output_backoff_db: Decimal
    downlink_eirp_dbw: Decimal
    total_cn0_dbhz: Decimal


def evaluate_bent_pipe(uplink: tuple, transponder: Block, downlink: tuple) -> BentPipeResult:
    """Transpondedor transparente (bent pipe) con punto de trabajo por reducción de entrada.

    Subida: un diagrama que termina en el receptor del satélite y del que sale la densidad de flujo
    Φ en el satélite (``source_flux`` o fuente + espacio libre). IBO = SFD − Φ (≥ 0; con Φ > SFD el
    transpondedor está sobreexcitado: UNSUPPORTED). OBO = (OBO/IBO)·IBO. PIRE de bajada =
    PIRE_sat − OBO. Bajada: bloques desde el trayecto hasta el receptor de la estación (sin fuente:
    la pone el transpondedor). (C/N0)_total = −10·log10(10^(−u/10) + 10^(−d/10)); sin
    intermodulación ni interferencia."""
    if not isinstance(transponder, Block) or transponder.kind != "transponder":
        raise _fail(ControlStatus.INVALID, "se esperaba un Block de tipo transponder")
    ctx = make_context()
    p = transponder.params
    sfd = _dec(p.get("sfd_dbw_m2"), f"{transponder.id}.sfd_dbw_m2")
    uplink = tuple(uplink)
    if "input_backoff_db" in p:
        # Punto de trabajo dado por la IBO: la subida empieza en source_flux sin flujo y Φ = SFD − IBO.
        ibo_given = _dec(p["input_backoff_db"], f"{transponder.id}.input_backoff_db")
        if ibo_given < 0:
            raise _fail(ControlStatus.UNSUPPORTED, "IBO < 0 (sobreexcitado): no se modela")
        if not uplink or not isinstance(uplink[0], Block) or uplink[0].kind != "source_flux" \
                or "flux_dbw_m2" in uplink[0].params:
            raise _fail(ControlStatus.INVALID, "con IBO dada, la subida empieza en source_flux sin flux_dbw_m2")
        first = uplink[0]
        uplink = (Block(first.id, "source_flux", first.label,
                        {**first.params, "flux_dbw_m2": ctx.subtract(sfd, ibo_given)}),) + uplink[1:]
    up = evaluate(uplink)
    if up.cn0_dbhz is None or up.flux_dbw_m2 is None:
        raise _fail(ControlStatus.INVALID, "la subida debe terminar en un receptor y dar la densidad de flujo")
    eirp_sat = _dec(p.get("saturated_eirp_dbw"), f"{transponder.id}.saturated_eirp_dbw")
    ratio = _dec(p.get("output_backoff_per_input_db"), f"{transponder.id}.output_backoff_per_input_db")
    if ratio < 0:
        raise _fail(ControlStatus.INVALID, f"{transponder.id}: OBO/IBO ≥ 0")
    ibo = ctx.subtract(sfd, up.flux_dbw_m2)
    if ibo < 0:
        raise _fail(ControlStatus.UNSUPPORTED, "flujo por encima de la saturación (IBO < 0): no se modela")
    obo = ctx.multiply(ratio, ibo)
    eirp_d = ctx.subtract(eirp_sat, obo)
    down_blocks = (Block(transponder.id, "source_eirp", transponder.label, {"eirp_dbw": eirp_d}),) + tuple(downlink)
    down = evaluate(down_blocks)
    if down.cn0_dbhz is None:
        raise _fail(ControlStatus.INVALID, "la bajada debe terminar en un receptor")
    total = ctx.minus(to_db10(ctx.add(ctx.power(10, ctx.divide(ctx.minus(up.cn0_dbhz), 10)),
                                      ctx.power(10, ctx.divide(ctx.minus(down.cn0_dbhz), 10)))))
    return BentPipeResult(up, down, ibo, obo, eirp_d, total)


def bent_pipe_svg(uplink: tuple, transponder: Block, downlink: tuple, result: BentPipeResult) -> str:
    """Un solo dibujo: subida → transpondedor → bajada, con el id de cada bloque del modelo."""
    blocks = tuple(uplink) + (transponder,) + tuple(downlink)
    ids = [b.id for b in blocks]
    if len(set(ids)) != len(ids):
        raise _fail(ControlStatus.INVALID, "ids de bloque repetidos")
    levels = {s.block_id: s.level_dbw for s in result.uplink.stages}
    levels.update({s.block_id: s.level_dbw for s in result.downlink.stages})
    footer = (f"(C/N0)u = {_fmt(result.uplink.cn0_dbhz)} · (C/N0)d = {_fmt(result.downlink.cn0_dbhz)} · "
              f"total = {_fmt(result.total_cn0_dbhz)} dBHz")
    return _draw(blocks, levels, footer)
