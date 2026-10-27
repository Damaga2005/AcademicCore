# SPDX-License-Identifier: MIT
"""Cierre de CI-9: el criterio de «squegging» contra **ngspice 42** (``external``).

El netlist se escribe aquí desde el esquema de libro (no con los
constructores del dominio): Colpitts de emisor común, colector a `VCC` por
`R`, `L` del colector a la base por `CB`, `RB` a masa, emisor con fuente de
corriente y `CE`. ngspice no promedia nada: BJT exponencial (Gummel-Poon
reducido) y transitorio completo. Se mide la amplitud de `v(b)` ciclo a ciclo.

1. **Modo lento** (montaje de la ola 37, `CE` = 100 nF): la envolvente vuelve
   al régimen con la tasa del polo lento del dominio.
2. **Umbral**: `I` = 1 mA, `RB` = 1 kΩ, `CB` = 100 nF. El dominio da
   `CE_crít` ≈ 0,475 µF. ngspice: con 0,4 µF la amplitud se asienta en la
   del dominio; con 0,6 µF la oscilación muere y renace a ráfagas (el umbral
   de ngspice queda dentro de ±25 % del del dominio).
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.osciladores import disena_colpitts

np = pytest.importorskip("numpy")
_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado"),
]

_T = 300.15
_TEMP_C = _T - 273.15
L, C1, C2, RC = 10e-6, 1e-9, 4e-9, 1000.0


def _amplitudes(i, ce, cb, rb, ciclos, vcc=15):
    f0 = 1 / (2 * math.pi * math.sqrt(L * C1 * C2 / (C1 + C2)))
    texto = f"""colpitts
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 {vcc}
R1 vcc c {RC}
C1 c 0 {C1}
C2 b 0 {C2}
L1 c m {L}
CB m b {cb}
RB b 0 {rb}
Q1 c b e qn
IE e vee {i}
VEE vee 0 -5
CE e 0 {ce}
IK 0 b pulse(0 1e-4 0 1n 1n 20n 1)
.options temp={_TEMP_C} tnom={_TEMP_C} reltol=1e-6 abstol=1e-15 vntol=1e-9
.tran {1 / f0 / 200} {ciclos / f0} 0 {1 / f0 / 200}
.control
run
wrdata @DATOS@ v(b)
.endc
.end
"""
    with tempfile.TemporaryDirectory() as d:
        ruta, datos = os.path.join(d, "o.cir"), os.path.join(d, "o.dat")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto.replace("@DATOS@", datos))
        subprocess.run([_NGSPICE, "-b", "-o", os.path.join(d, "o.log"), ruta],
                       capture_output=True, text=True, timeout=1800)
        m = np.loadtxt(datos, ndmin=2)
    t, vb = m[:, 0], m[:, 1]
    periodo = 1 / f0
    k = np.floor(t / periodo).astype(int)
    n = k.max()
    a = np.array([(vb[k == j].max() - vb[k == j].min()) / 2 for j in range(n)])
    return periodo, a


def _dominio(i, ce, cb, rb):
    with con_precision():
        osc = disena_colpitts(str(L), str(C1), str(C2))
        return R.estabilidad_amplitud(osc, str(RC), i, ce, cb=cb, r_base=rb, beta="1e5",
                                      temperatura=str(_T))


def test_modo_lento_contra_la_envolvente_de_ngspice():
    e = _dominio("3e-4", "100e-9", "1e-6", "1e7")
    assert e.estable is True
    lento = sorted((p.re for p in e.polos), reverse=True)
    # El primero (≈ −0,1 1/s) es la base por RB·(CB + C2): no se ve en 1 ms.
    tasa_dominio = float(lento[1])
    periodo, a = _amplitudes(3e-4, 100e-9, 1e-6, 1e7, 1500, vcc=10)
    a_inf = a[-20:].mean()
    ciclos = np.arange(100, 300)
    y = np.log(a[ciclos] - a_inf)
    tasa = np.polyfit(ciclos * periodo, y, 1)[0]
    print(f"tasa ngspice {tasa:.5g} 1/s; dominio {tasa_dominio:.5g} 1/s")
    assert abs(tasa / tasa_dominio - 1) < 0.03


def test_umbral_de_squegging_contra_ngspice():
    estable = _dominio("1e-3", "4e-7", "100e-9", "1000")
    squeg = _dominio("1e-3", "6e-7", "100e-9", "1000")
    assert estable.estable is True and squeg.estable is False
    assert 4e-7 < float(estable.ce_critica) < 6e-7
    with con_precision():
        osc = disena_colpitts(str(L), str(C1), str(C2))
        amp = R.amplitud_estabilizada(osc, str(RC), "1e-3", r_base="1000", beta="1e5",
                                      temperatura=str(_T))
    _p, a = _amplitudes(1e-3, 4e-7, 100e-9, 1000, 9000)
    cola = a[int(len(a) * 0.7):]
    assert (cola.max() - cola.min()) / cola.mean() < 1e-3
    assert abs(cola.mean() / float(amp.v_base) - 1) < 0.01
    _p, a = _amplitudes(1e-3, 6e-7, 100e-9, 1000, 9000)
    tras = a[int(len(a) * 0.2):]
    # Ráfagas: la oscilación se apaga (< 1 % del régimen) y vuelve a crecer
    # por encima del régimen.
    assert tras.min() < 0.01 * float(amp.v_base)
    assert tras.max() > float(amp.v_base)
