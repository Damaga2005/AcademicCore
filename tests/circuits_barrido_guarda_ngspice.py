# SPDX-License-Identifier: MIT
"""Barrido de la guarda contra ngspice (gate CI9-44 §3): excursión real de cada
etapa frente al pico de ngspice.

Uso: PYTHONPATH=src python tests/circuits_barrido_guarda_ngspice.py <familia>[,<familia>…]
"""
import sys, time
from decimal import Decimal
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from test_circuits_ci9_ola41_filtros_real import _REJILLA, _pico_ngspice, _spice
from academic_core.domain.engineering.circuits.contrato import con_precision, EntradaInvalida
from academic_core.domain.engineering.circuits.filtros import circuito_cascada, circuito_etapa, disena_filtro
from academic_core.domain.engineering.circuits.filtros_opamp import analiza_opamps
from academic_core.domain.engineering.circuits.filtros_topologias import OpAmpReal
modelos = {"gbw_ro": OpAmpReal(Decimal("1e5"), Decimal("1e5"), None, Decimal("5000")),
           "completo": OpAmpReal(Decimal("1e5"), Decimal("1e5"), Decimal("3e5"), Decimal("5000"), Decimal("300"))}
for tipo in sys.argv[1].split(","):
    for n in range(2, 13):
        for nombre, modelo in modelos.items():
            t = time.time()
            try:
                f = disena_filtro(tipo, "1000", "1", "4000", "40", n=n)
            except EntradaInvalida as e:
                print(tipo, n, nombre, "DISEÑO", flush=True); continue
            with con_precision():
                r = analiza_opamps(f.etapas, circuito_etapa, _REJILLA, ajuste=Decimal(1), vin_pico=Decimal(1),
                                   vos=None, ib=None, en=None, opamp=modelo, circuito_cascada=circuito_cascada)
                c = circuito_cascada(f.etapas, modelo, fuentes=False, registro={}, bias=False)
            if r.real_motivo:
                print(tipo, n, nombre, "DECLARA", flush=True); continue
            net = _spice(c, set(), [])
            nudos = [f"s{i + 1}" for i in range(len(f.etapas) - 1)] + ["out"]
            peor = max(abs(float(amp) / _pico_ngspice(net, nudo) - 1) for (_e, amp, _f), nudo in zip(r.excursion_real, nudos))
            print(tipo, n, nombre, len(f.etapas), f"peor {peor:.2e}", round(time.time() - t, 1), flush=True)
