# SPDX-License-Identifier: MIT
"""AE-1: la pantalla «Balance de enlace» de la maqueta (``docs/ux/maqueta/proto.html``) frente al motor satcom.

La maqueta calcula en JavaScript G/T = Grx − Lrx − 10·log Tsys y C/N0 = PIRE − L − otras + G/T − k; antes de
corregir AE-1 el motor no restaba Lrx y, con el ejemplo por defecto (bajada con Lrx = 0,5 dB), G/T, C/N0 y Eb/N0
diferían 0,5 dB y el C/N0 total del transpondedor 0,29 dB (PENDIENTES_MOTOR_REDISENO_UI.md, AE-1).

La prueba ejecuta la página en Chromium, lee de su propio estado los datos por defecto (``AE.dn``, ``AE.up``) y los
resultados de ``aeLeg`` y del C/N0 total, construye con esos datos un ``LinkLeg`` del motor y compara.
Tolerancia 1e-5 dB: la maqueta usa float y k = −228,599167 dB redondeada a 6 decimales (≤ 5e-7 dB); el motor es
Decimal con k exacta. No es validación de regla 11 (la maqueta no es fuente oficial): es la comprobación de que
la pantalla y el motor ya no discrepan.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.satcom import link as SL
from academic_core.domain.circuits.satcom.antennas import Antenna
from academic_core.domain.circuits.satcom.link_problems import combine_ratios_db
from academic_core.domain.circuits.satcom.losses import LossEntry

PROTO = Path(__file__).resolve().parents[1] / "docs" / "ux" / "maqueta" / "proto.html"
TOL = 1e-5


_SCRIPT = r"""
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto(process.argv[1]);
  const d = await p.evaluate(() => {
    const ru = aeLeg(AE.up), rd = aeLeg(AE.dn);
    const tot = -aeL10(10 ** (-ru.cn0 / 10) + 10 ** (-rd.cn0 / 10));
    const pick = r => ({gt: r.gt, cn0: r.cn0, eb: r.eb, C: r.C});
    return {dn: AE.dn, up: AE.up, rdn: pick(rd), rup: pick(ru), tot: tot}; });
  console.log(JSON.stringify(d)); await b.close(); })();
"""


@pytest.fixture(scope="module")
def maqueta():
    """Ejecuta la maqueta en Chromium (Playwright de Node) y devuelve su estado y resultados."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node no disponible: la maqueta no se puede ejecutar")
    run = subprocess.run([node, "-e", _SCRIPT, PROTO.as_uri()], capture_output=True, text=True, timeout=120)
    if run.returncode != 0:
        if "Cannot find module 'playwright'" in run.stderr:
            pytest.skip("Playwright de Node no disponible")
        raise AssertionError(f"la maqueta no se pudo ejecutar: {run.stderr[-2000:]}")
    return json.loads(run.stdout)


def _antenna(mode, gain, diameter, eff):
    if mode == "g":
        return Antenna(gain_dbi=D(repr(float(gain))))
    return Antenna(diameter_m=D(repr(float(diameter))), efficiency=D(repr(float(eff))))


def _leg(L: dict, direction: str) -> SL.LinkLeg:
    assert L["tm"] == "t", "la prueba cubre Tsys dada (modo 't' por defecto)"
    d = lambda k: D(repr(float(L[k])))  # noqa: E731 — valores tal como los guarda la página
    losses = tuple(LossEntry(kind, d(k)) for k, kind in
                   (("la", "atmospheric"), ("lr", "rain"), ("lp", "polarization"), ("lpt", "pointing")))
    return SL.LinkLeg(
        direction=direction, ptx_w=d("ptx"), tx_antenna=_antenna(L["gtxm"], L["gtx"], L["dtx"], L["etx"]),
        ltx_db=d("ltx"), freq_hz=d("f") * D(10) ** 9, distance_m=d("d") * 1000, losses=losses,
        rx_antenna=_antenna(L["grxm"], L["grx"], L["drx"], L["erx"]), lrx_db=d("lrx"), tsys_k=d("ts"),
        bandwidth_hz=d("B") * D(10) ** 6, rb_bps=d("Rb") * D(10) ** 6)


@pytest.mark.parametrize("which,direction", [("dn", "downlink"), ("up", "uplink")])
def test_maqueta_leg_matches_engine(maqueta, which, direction):
    leg = _leg(maqueta[which], direction)
    shown = maqueta["r" + which]
    assert float(SL.g_over_t_dbk(leg).value) == pytest.approx(shown["gt"], abs=TOL)
    assert float(SL.cn0_dbhz(leg).value) == pytest.approx(shown["cn0"], abs=TOL)
    assert float(SL.ebno_db(leg).value) == pytest.approx(shown["eb"], abs=TOL)
    assert float(SL.received_power_dbw(leg).value) == pytest.approx(shown["C"], abs=TOL)


def test_default_downlink_exercises_lrx(maqueta):
    assert float(maqueta["dn"]["lrx"]) == 0.5  # el ejemplo por defecto de AE-1 sigue teniendo Lrx ≠ 0


def test_maqueta_transponder_total_matches_engine(maqueta):
    up, dn = _leg(maqueta["up"], "uplink"), _leg(maqueta["dn"], "downlink")
    total = combine_ratios_db(SL.cn0_dbhz(up).value, SL.cn0_dbhz(dn).value)
    assert float(total) == pytest.approx(maqueta["tot"], abs=TOL)
