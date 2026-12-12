# SPDX-License-Identifier: MIT
"""QoS por prioridad estática en DTN (capa 73, AE-NET-001).

Oráculo manual: ventana única de 10 s a tasa 1, bundles de 6 unidades.
En FIFO el primero consume [0,6] y el segundo no cabe (acabaría en 12);
con prioridad 10 el segundo entra primero ([0,6]) y el de prioridad 1
queda fuera. Los valores esperados se derivan a mano de la ventana.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    dtn_route_bundles,
    dtn_route_bundles_prioritized,
)

C1 = (("c1", "A", "B", D(0), D(10), D(1)),)


def _by_id(result):
    return {d.bundle_id: d for d in result.deliveries}


def test_prioridad_salta_al_primero():
    bundles = (("LOW", "A", "B", D(6), D(0), None, 1),
               ("HIGH", "A", "B", D(6), D(0), None, 10))
    fifo = _by_id(dtn_route_bundles(
        contacts=C1, bundles=tuple(b[:6] for b in bundles)))
    assert fifo["LOW"].delivered and fifo["LOW"].arrival_s == D(6)
    assert not fifo["HIGH"].delivered
    r = dtn_route_bundles_prioritized(contacts=C1, bundles=bundles)
    by = _by_id(r)
    assert [d.bundle_id for d in r.deliveries] == ["LOW", "HIGH"]
    assert by["HIGH"].delivered and by["HIGH"].arrival_s == D(6)
    assert by["HIGH"].hops == ("c1",)
    assert not by["LOW"].delivered and r.undelivered == ("LOW",)


def test_desempate_por_plazo():
    bundles = (("LONG", "A", "B", D(6), D(0), None, 5),
               ("SHORT", "A", "B", D(6), D(0), D(6), 5))
    by = _by_id(dtn_route_bundles_prioritized(contacts=C1, bundles=bundles))
    assert by["SHORT"].delivered and by["SHORT"].arrival_s == D(6)
    assert not by["LONG"].delivered


def test_prioridad_no_resucita_expirado():
    bundles = (("LATE", "A", "B", D(20), D(0), D(5), 99),
               ("OK", "A", "B", D(5), D(0), None, 1))
    by = _by_id(dtn_route_bundles_prioritized(contacts=C1, bundles=bundles))
    assert not by["LATE"].delivered
    assert by["OK"].delivered and by["OK"].arrival_s == D(5)


def test_prioridad_multihop():
    # c2 debe durar hasta 12: el segundo salto store-and-forward ocupa
    # [6,12] (llegada a B en 6, transmisión completa en C en 12).
    contacts = (("c1", "A", "B", D(0), D(10), D(1)),
                ("c2", "B", "C", D(0), D(20), D(1)))
    bundles = (("LOW", "A", "C", D(6), D(0), None, 1),
               ("HIGH", "A", "C", D(6), D(0), None, 10))
    by = _by_id(dtn_route_bundles_prioritized(contacts=contacts,
                                               bundles=bundles))
    assert by["HIGH"].delivered and by["HIGH"].arrival_s == D(12)
    assert by["HIGH"].hops == ("c1", "c2")
    assert not by["LOW"].delivered


def test_dominio_prioridad():
    base = ("B", "A", "B", D(1), D(0), None)
    for bad in (-1, True, 1.5):
        with pytest.raises(ControlError):
            dtn_route_bundles_prioritized(
                contacts=C1, bundles=(base + (bad,),))
    with pytest.raises(ControlError):
        dtn_route_bundles_prioritized(contacts=C1, bundles=(base,))