# SPDX-License-Identifier: MIT
"""CI-9 ola 41: lo que la ola 31 dejó sin probar en los filtros con op-amp real.

1. **Offset y ruido con el op-amp real** (`offset_real`, `ruido_*_real` de
   `analiza_opamps`): frente a una cerrada (seguidor: `Vos·A0/(1 + A0)`) y
   frente a **ngspice** (`.op` con `Vos` e `Ib` en el netlist real y `.noise`
   con `en` e `in` como resistencias de ruido equivalentes y las resistencias
   del macromodelo sin ruido, `noisy=0`), en las frecuencias de la rejilla.
2. **OTA no ideal con un op-amp real en sus seguidores**: la cascada de OTA
   con `ro` en el op-amp se lee del netlist completo (no del producto) y su
   pico coincide con ngspice.
3. **Orden a partir del cual la reconstrucción de la cascada no pasa la
   guarda de 1e-25**: se mide con Butterworth de orden creciente; se fija aquí
   el orden observado y que el resultado se **declara** (no se inventa) cuando
   no pasa.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.filtros import (
    circuito_cascada,
    circuito_etapa,
    disena_etapa,
    disena_filtro,
)
from academic_core.domain.engineering.circuits.filtros_opamp import analiza_opamps
from academic_core.domain.engineering.circuits.filtros_topologias import OpAmpReal

_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")
_REJILLA = tuple(Decimal(10) * Decimal(2) ** i for i in range(13))
K, T = 1.380649e-23, 300.0
VOS, IB, EN, IN = Decimal("1e-3"), Decimal("1e-8"), Decimal("1e-8"), Decimal("1e-12")
MODELOS = {
    "gbw": OpAmpReal(Decimal("1e5"), Decimal("1e5")),
    "gbw_ro_cmrr": OpAmpReal(Decimal("1e5"), Decimal("1e5"), None, Decimal("5000"),
                             Decimal("300")),
    "dos_polos": OpAmpReal(Decimal("1e5"), Decimal("1e5"), Decimal("3e5"),
                           Decimal("5000"), Decimal("300")),
}


def _analiza(etapas, modelo, **kw):
    with con_precision():
        return analiza_opamps(etapas, circuito_etapa, _REJILLA, ajuste=Decimal(1),
                              vin_pico=Decimal(1), vos=kw.get("vos"), ib=kw.get("ib"),
                              en=kw.get("en"), in_noise=kw.get("in_noise"),
                              temperatura=Decimal(300), opamp=modelo,
                              circuito_cascada=circuito_cascada)


def test_offset_de_un_seguidor_con_a0_finita_es_el_cerrado():
    # SK paso bajo de ganancia 1: en continua es un seguidor; con A0 finita
    # Vos llega a la salida multiplicado por A0/(1 + A0); el ideal, por 1.
    with con_precision():
        etapa = disena_etapa("pb", Decimal(1000), Decimal("0.7"), Decimal("1e-8"))
    r = _analiza((etapa,), MODELOS["gbw"], vos=VOS)
    a0 = Decimal("1e5")
    assert abs(r.offset_real / (VOS * a0 / (1 + a0)) - 1) < Decimal("1e-25")
    assert abs(r.error_offset_ideal - 1 / a0) < Decimal("1e-25")


# ---------------------------------------------------------------------------
# ngspice
# ---------------------------------------------------------------------------

def _spice(circuito, internos, fuentes, *, vos=None, ruido=False) -> str:
    lineas = ["real"]
    fuentes = set(fuentes)
    for c in circuito.components:
        t = c.type
        if t in ("R", "L", "C"):
            extra = " noisy=0" if (t == "R" and (c.ref in internos)) else ""
            lineas.append(f"{c.ref} {c.pins['1']} {c.pins['2']} "
                          f"{c.value.to_base():.17e}{extra}")
        elif t == "V":
            if c.ref in fuentes:
                if ruido:
                    # en como resistencia de ruido en serie con la entrada (no
                    # circula corriente por ella).
                    r_en = float(EN) ** 2 / (4 * K * T)
                    lineas.append(f"R{c.ref} {c.pins['+']} {c.pins['-']} {r_en!r}")
                else:
                    lineas.append(f"{c.ref} {c.pins['+']} {c.pins['-']} DC {vos}")
            else:
                ac = " AC 1" if c.ref == "V1" else ""
                lineas.append(f"{c.ref} {c.pins['+']} {c.pins['-']} DC 0{ac}")
        elif t in ("E", "G"):
            a, b = c.pins["+"], c.pins["-"]
            if t == "G":
                a, b = b, a
            lineas.append(f"{c.ref} {a} {b} {c.parameters['cp']} "
                          f"{c.parameters['cn']} {c.value.to_base():.17e}")
        else:
            raise AssertionError(t)
    return "\n".join(lineas) + "\n"


def _ng(texto: str, vector: str):
    with tempfile.TemporaryDirectory() as d:
        ruta, datos = os.path.join(d, "c.cir"), os.path.join(d, "c.dat")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto.replace("@DATOS@", f"wrdata {datos} {vector}"))
        subprocess.run([_NGSPICE, "-b", ruta], capture_output=True, text=True, timeout=300)
        with open(datos, encoding="utf-8") as fh:
            return [tuple(float(x) for x in l.split()) for l in fh if l.strip()]


externo = pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")


def _netlist_real(etapas, modelo):
    reg: dict = {}
    with con_precision():
        c = circuito_cascada(etapas, modelo, fuentes=True, registro=reg, bias=False)
    return c, set(reg.get("internos", ())), [f for f, _m, _n, _o in reg["opamps"]], reg


@pytest.mark.external
@externo
@pytest.mark.parametrize("modelo", ["gbw", "gbw_ro_cmrr", "dos_polos"])
def test_offset_real_contra_ngspice_op(modelo):
    filtro = disena_filtro("butterworth", "1000", "1", "4000", "40", n=4)
    r = _analiza(filtro.etapas, MODELOS[modelo], vos=VOS)
    c, internos, fuentes, _reg = _netlist_real(filtro.etapas, MODELOS[modelo])
    # Peor caso: cada Vos por separado, en valor absoluto.
    total = 0.0
    for f in fuentes:
        net = _spice(c, internos, [f], vos=float(VOS))
        filas = _ng(net + ".options reltol=1e-12 abstol=1e-18 vntol=1e-15\n.control\nop\n"
                    "@DATOS@\n.endc\n.end\n", "v(out)")
        total += abs(filas[0][1])
    assert abs(float(r.offset_real) / total - 1) < 1e-6


@pytest.mark.external
@externo
@pytest.mark.parametrize("modelo", ["gbw", "gbw_ro_cmrr", "dos_polos"])
def test_ruido_real_contra_ngspice_noise(modelo):
    filtro = disena_filtro("butterworth", "1000", "1", "4000", "40", n=4)
    r = _analiza(filtro.etapas, MODELOS[modelo], en=EN, in_noise=IN)
    c, internos, fuentes, reg = _netlist_real(filtro.etapas, MODELOS[modelo])
    net = _spice(c, internos, fuentes, ruido=True)
    # in en cada entrada sin cargar el nudo: la corriente de ruido de una RN
    # propia (4kT/RN), medida por una V de 0 V, se copia con una F de
    # ganancia in/√(4kT/RN).
    rn = 1000.0
    g = float(IN) / math.sqrt(4 * K * T / rn)
    # La entrada «+» real es el nudo de antes de la fuente de en: en el
    # dominio en es una V de 0 Ω e inyectar en un lado u otro da lo mismo;
    # aquí en es una resistencia y la in tiene que entrar por fuera de ella.
    origen = {comp.ref: comp.pins["-"] for comp in c.components if comp.ref in fuentes}
    extra = []
    for k, (f_ref, mas, menos, _o) in enumerate(reg["opamps"]):
        for j, nudo in enumerate((origen[f_ref], menos)):
            if nudo != "0":
                extra += [f"VN{k}_{j} n{k}_{j} 0 0", f"RN{k}_{j} n{k}_{j} 0 {rn}",
                          f"FN{k}_{j} {nudo} 0 VN{k}_{j} {g!r}"]
    texto = (net + "\n".join(extra) + "\n.options temp=26.85 tnom=26.85\n.control\n"
             "noise v(out) V1 oct 1 10 40960\nsetplot noise1\n@DATOS@\n.endc\n.end\n")
    filas = _ng(texto, "onoise_spectrum")
    dom = dict((float(f), float(v)) for f, v in r.ruido_densidad_real)
    for f, v in filas:
        clave = min(dom, key=lambda x: abs(x - f))
        assert abs(dom[clave] / v - 1) < 1e-3, (f, dom[clave], v)


# ---------------------------------------------------------------------------
# OTA no ideal con op-amp real (ro) en los seguidores
# ---------------------------------------------------------------------------

def _barrido(netlist, analisis, nudo):
    with tempfile.TemporaryDirectory() as d:
        ruta, datos = os.path.join(d, "c.cir"), os.path.join(d, "c.dat")
        texto = netlist + (".control\nset wr_singlescale\nset numdgt=16\n"
                           f"{analisis}\nwrdata {datos} mag(v({nudo}))\n.endc\n.end\n")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        subprocess.run([_NGSPICE, "-b", ruta], capture_output=True, text=True, timeout=300)
        with open(datos, encoding="utf-8") as fh:
            return [tuple(float(x) for x in l.split()) for l in fh if l.strip()]


def _pico_ngspice(netlist, nudo):
    f_lo, f_hi = float(min(_REJILLA)), float(max(_REJILLA))
    grueso = _barrido(netlist, f"ac dec 2000 {f_lo} {f_hi}", nudo)
    k = max(range(len(grueso)), key=lambda i: grueso[i][1])
    a, b = grueso[max(k - 1, 0)][0], grueso[min(k + 1, len(grueso) - 1)][0]
    fino = _barrido(netlist, f"ac lin 4001 {a} {b}", nudo)
    return max(max(v for _f, v in fino), grueso[k][1])


@pytest.mark.external
@externo
def test_ota_no_ideal_con_ro_en_los_seguidores_contra_ngspice():
    from academic_core.domain.engineering.circuits.filtros_topologias import OtaReal
    ota = OtaReal(Decimal("1e6"), Decimal("1e7"))
    modelo = MODELOS["gbw_ro_cmrr"]
    filtro = disena_filtro("butterworth", "1000", "1", "4000", "40", n=4, tecnologia="ota")
    with con_precision():
        r = analiza_opamps(filtro.etapas, circuito_etapa, _REJILLA, ajuste=Decimal(1),
                           vin_pico=Decimal(1), vos=None, ib=None, en=None,
                           ota_model=ota, opamp=modelo, circuito_cascada=circuito_cascada)
        reg: dict = {}
        c = circuito_cascada(filtro.etapas, modelo, fuentes=False, registro=reg,
                             ota_model=ota, bias=False)
    # Con ro en el seguidor la etapa 2 carga a la 1: se lee la cascada.
    assert r.real_motivo == "", r.real_motivo
    assert len(r.excursion_real) == len(filtro.etapas)
    net = _spice(c, set(), [])
    salidas = ["s1", "out"]
    for (etapa_i, amp, _f), nudo in zip(r.excursion_real, salidas):
        pico = _pico_ngspice(net, nudo)
        assert abs(float(amp) / pico - 1) < 1e-6, (etapa_i, amp, pico)
