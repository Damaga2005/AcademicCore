# SPDX-License-Identifier: MIT
"""Barrido de la guarda de la reconstrucción de cascadas (gate CI9-41 §2).

Uso: PYTHONPATH=src python tests/circuits_barrido_guarda.py <familia>[,<familia>…] [n_desde]
"""
import time, sys
from decimal import Decimal
from academic_core.domain.engineering.circuits.contrato import con_precision, EntradaInvalida
from academic_core.domain.engineering.circuits.filtros import circuito_cascada, circuito_etapa, disena_filtro
from academic_core.domain.engineering.circuits.filtros_opamp import analiza_opamps
from academic_core.domain.engineering.circuits.filtros_topologias import OpAmpReal
REJ = tuple(Decimal(10) * Decimal(2) ** i for i in range(13))
modelos = {"gbw_ro": OpAmpReal(Decimal("1e5"), Decimal("1e5"), None, Decimal("5000")),
           "completo": OpAmpReal(Decimal("1e5"), Decimal("1e5"), Decimal("3e5"), Decimal("5000"), Decimal("300"))}
tipos = sys.argv[1].split(",")
for tipo in tipos:
    for n in range(int(sys.argv[2]) if len(sys.argv) > 2 else 2, 13):
        for nombre, modelo in modelos.items():
            t=time.time()
            try:
                f = disena_filtro(tipo, "1000", "1", "4000", "40", n=n)
            except EntradaInvalida as e:
                print(tipo, n, nombre, "DISEÑO", str(e)[:80], flush=True); continue
            with con_precision():
                r = analiza_opamps(f.etapas, circuito_etapa, REJ, ajuste=Decimal(1), vin_pico=Decimal(1), vos=None, ib=None, en=None, opamp=modelo, circuito_cascada=circuito_cascada)
            print(tipo, n, nombre, len(f.etapas), len(r.excursion_real), "OK" if not r.real_motivo else "DECLARA: " + r.real_motivo[:200], round(time.time()-t,1), flush=True)
