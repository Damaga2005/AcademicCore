"""Planificación de contactos y DTN: greedy, óptimos exactos con deadlines, rutas DTN con QoS.

Capa 223: módulo extraído de spacecraft_systems.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

import itertools
import sys
from decimal import Decimal
from dataclasses import dataclass
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.control.errors import ControlStatus
from .spacecraft_common import _dec, _fail, _nonneg, _pos


@dataclass(frozen=True)
class ContactSegment:
    task_id: str
    window_id: str
    station: str
    satellite: str
    start_s: Decimal
    end_s: Decimal
    bits_transferred: Decimal

@dataclass(frozen=True)
class ContactScheduleResult:
    segments: tuple
    completion_times: tuple
    unscheduled: tuple
    total_bits_transferred: Decimal

def contact_schedule(*, windows: tuple, tasks: tuple) -> ContactScheduleResult:
    """Planificación greedy de contactos en orden de prioridad dado: cada
    tarea (id, satélite, volumen_bits, t_listo) se descarga por ventanas
    cronológicas sin solapar estación ni satélite (un solo enlace por
    recurso). Las ventanas vienen como datos (geometría en `ground`)."""
    parsed = []
    seen_w = set()
    for wid, station, sat, t0, t1, rate in windows:
        for label, txt in (("ventana", wid), ("estación", station), ("satélite", sat)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if wid in seen_w:
            raise _fail(ControlStatus.INVALID, f"ventana duplicada: {wid}")
        seen_w.add(wid)
        start_v = _dec(t0, "inicio de ventana")
        end_v = _dec(t1, "fin de ventana")
        if end_v <= start_v:
            raise _fail(ControlStatus.INVALID, "ventana con fin <= inicio")
        parsed.append((wid, station, sat, start_v, end_v, _pos(rate, "tasa de ventana")))
    parsed.sort(key=lambda w: (w[3], w[1], w[2], w[0]))
    ctx = make_context()
    station_free = {}
    sat_free = {}
    segments = []
    completions = []
    unscheduled = []
    seen_t = set()
    for tid, sat, volume, ready in tasks:
        if not isinstance(tid, str) or not tid.strip() or tid in seen_t:
            raise _fail(ControlStatus.INVALID, f"tarea duplicada o sin id: {tid!r}")
        seen_t.add(tid)
        remaining = _nonneg(volume, "volumen de tarea")
        ready_v = _nonneg(ready, "instante listo de la tarea")
        total_task = remaining
        finish = Decimal(0) if remaining == 0 else None
        for wid, station, wsat, t0, t1, rate in parsed:
            if remaining <= 0:
                break
            if wsat != sat:
                continue
            start = max(t0, ready_v, station_free.get(station, Decimal(0)),
                        sat_free.get(sat, Decimal(0)))
            if start >= t1:
                continue
            cap = ctx.multiply(ctx.subtract(t1, start), rate)
            xfer = min(remaining, cap)
            end = ctx.add(start, ctx.divide(xfer, rate))
            segments.append(ContactSegment(tid, wid, station, sat, start, end, xfer))
            station_free[station] = end
            sat_free[sat] = end
            remaining = ctx.subtract(remaining, xfer)
            if remaining == 0:
                finish = end
        completions.append((tid, finish))
        if remaining > 0:
            unscheduled.append((tid, remaining))
        _ = total_task
    return ContactScheduleResult(tuple(segments), tuple(completions),
                                 tuple(unscheduled),
                                 sum((s.bits_transferred for s in segments), Decimal(0)))

@dataclass(frozen=True)
class ContactOptimalScheduleResult:
    schedule: object
    order: tuple
    permutations_evaluated: int

def contact_schedule_optimal(*, windows: tuple,
                             tasks: tuple) -> ContactOptimalScheduleResult:
    """Planificación exacta de contactos por permutaciones (AE-GND-001,
    capa 82): busca sobre todas las órdenes de prioridad de las tareas
    (≤ 8, si no UNSUPPORTED declarado) aplicando la misma regla de
    relleno por ventanas de `contact_schedule` (serialización estación/
    satélite idéntica) y elige la lexicográficamente mejor en
    (tareas completadas, bits totales), con desempate por la tupla de
    ids más pequeña. Óptimo exacto dentro de ese espacio de órdenes;
    objetivos con deadlines o > 8 tareas: no."""
    base = contact_schedule(windows=windows, tasks=tasks)
    _ = base
    if len(tasks) > 8:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "óptimo exacto acotado a <= 8 tareas")
    by_id = {}
    for task in tasks:
        by_id[task[0]] = task
    best = None
    evaluated = 0
    for perm in itertools.permutations(by_id.keys()):
        evaluated += 1
        sched = contact_schedule(
            windows=windows, tasks=tuple(by_id[tid] for tid in perm))
        completed = sum(1 for _tid, fin in sched.completion_times
                        if fin is not None)
        key = (completed, sched.total_bits_transferred)
        if best is None or key > best[0] or (key == best[0] and perm < best[1]):
            best = (key, perm, sched)
    return ContactOptimalScheduleResult(best[2], best[1], evaluated)

@dataclass(frozen=True)
class ContactDeadlineOptimalResult:
    schedule: object
    order: tuple
    nodes_explored: int

def contact_schedule_deadlines_optimal(*, windows: tuple, tasks: tuple,
                                       node_budget: int = 800000
                                       ) -> ContactDeadlineOptimalResult:
    """Planificación exacta con deadlines por tarea (AE-GND-001,
    capa 83): cada tarea (id, satélite, bits, listo, deadline) solo
    puede transferirse en segmentos que acaban ≤ deadline (None = sin
    deadline); el relleno por tarea en una ordenación dada es el mismo
    de `contact_schedule` con ese tope. Búsqueda branch-and-bound sobre
    el orden de atención (≤ 1240 tareas; `node_budget` acota los nodos:
    si se excede, UNSUPPORTED —nunca se devuelve un subóptimo como
    óptimo—) con objetivo lexicográfico (completadas antes de deadline,
    bits totales) y desempate por tupla de ids."""
    ctx = make_context()
    parsed_w = []
    seen_w = set()
    for wid, station, sat, t0, t1, rate in windows:
        for label, txt in (("ventana", wid), ("estación", station),
                           ("satélite", sat)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if wid in seen_w:
            raise _fail(ControlStatus.INVALID, f"ventana duplicada: {wid}")
        seen_w.add(wid)
        start_v = _dec(t0, "inicio de ventana")
        end_v = _dec(t1, "fin de ventana")
        if end_v <= start_v:
            raise _fail(ControlStatus.INVALID, "ventana con fin <= inicio")
        parsed_w.append((wid, station, sat, start_v, end_v,
                         _pos(rate, "tasa de ventana")))
    parsed_w.sort(key=lambda w: (w[3], w[1], w[2], w[0]))
    parsed_t = []
    seen_t = set()
    for tid, sat, volume, ready, deadline in tasks:
        if not isinstance(tid, str) or not tid.strip() or tid in seen_t:
            raise _fail(ControlStatus.INVALID, f"tarea duplicada o sin id: {tid!r}")
        seen_t.add(tid)
        if not isinstance(sat, str) or not sat.strip():
            raise _fail(ControlStatus.INVALID, "satélite: texto no vacío")
        vol = _nonneg(volume, "volumen de tarea")
        rdy = _nonneg(ready, "instante listo de la tarea")
        dl = None if deadline is None else _dec(deadline, "deadline")
        if dl is not None and dl < rdy:
            raise _fail(ControlStatus.INVALID, "deadline < instante listo")
        parsed_t.append((tid, sat, vol, rdy, dl))
    if len(parsed_t) > 1240:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "óptimo exacto acotado a <= 1240 tareas")
    if isinstance(node_budget, bool) or not isinstance(node_budget, int) \
            or node_budget < 1:
        raise _fail(ControlStatus.INVALID, "node_budget: entero >= 1")
    # La búsqueda recursa por tarea pendiente: con cientos de
    # tareas el límite por defecto (1000) puede quedarse corto
    # bajo marcos profundos (p. ej. pytest); se eleva solo si hace
    # falta, con margen sobre el número de tareas.
    _needed_depth = len(parsed_t) + 2000
    if sys.getrecursionlimit() < _needed_depth:
        sys.setrecursionlimit(_needed_depth)
    by_id = {t[0]: t for t in parsed_t}
    input_ids = [t[0] for t in parsed_t]

    def fill(task, station_free, sat_free, segments):
        tid, sat, vol, rdy, dl = task
        remaining = vol
        finish = Decimal(0) if vol == 0 else None
        for wid, station, wsat, t0, t1, rate in parsed_w:
            if remaining <= 0:
                break
            if wsat != sat:
                continue
            start = max(t0, rdy, station_free.get(station, Decimal(0)),
                        sat_free.get(sat, Decimal(0)))
            limit = t1 if dl is None else min(t1, dl)
            if start >= limit:
                continue
            cap = ctx.multiply(ctx.subtract(limit, start), rate)
            xfer = min(remaining, cap)
            end = ctx.add(start, ctx.divide(xfer, rate))
            segments.append(ContactSegment(tid, wid, station, sat,
                                           start, end, xfer))
            station_free[station] = end
            sat_free[sat] = end
            remaining = ctx.subtract(remaining, xfer)
            if remaining == 0:
                finish = end
        return finish, remaining

    def build_result(segments, finishes, leftovers, total):
        return ContactScheduleResult(
            tuple(segments),
            tuple((tid, finishes.get(tid)) for tid in input_ids),
            tuple((tid, leftovers[tid]) for tid in input_ids
                  if leftovers[tid] > 0),
            total)

    def evaluate(order):
        station_free, sat_free, segments = {}, {}, []
        finishes, leftovers = {}, {}
        total = Decimal(0)
        for tid in order:
            fin, left = fill(by_id[tid], station_free, sat_free, segments)
            finishes[tid] = fin
            leftovers[tid] = left
            total = ctx.add(total, ctx.subtract(by_id[tid][2], left))
        completed = sum(1 for v in finishes.values() if v is not None)
        return (completed, total), build_result(segments, finishes,
                                                leftovers, total)

    best_key, best_sched = evaluate(tuple(input_ids))
    best_order = tuple(input_ids)
    by_deadline = tuple(t[0] for t in sorted(
        parsed_t, key=lambda t: (t[4] is None,
                                 t[4] if t[4] is not None else t[3], t[0])))
    by_volume = tuple(t[0] for t in sorted(
        parsed_t, key=lambda t: (t[2], t[4] is None,
                                 t[4] if t[4] is not None else t[3], t[0])))
    for heuristic in (by_deadline, by_volume):
        key_h, sched_h = evaluate(heuristic)
        if key_h > best_key or (key_h == best_key and heuristic < best_order):
            best_key, best_sched, best_order = key_h, sched_h, heuristic
    vol_of = {t[0]: t[2] for t in parsed_t}
    sorted_ids = tuple(sorted(input_ids))
    n_tasks = len(sorted_ids)
    bit_of = [1 << i for i in range(n_tasks)]
    idx_of = {tid: i for i, tid in enumerate(sorted_ids)}
    sig_of = [None] * n_tasks
    task_by_idx = [None] * n_tasks
    vol_by_idx = [None] * n_tasks
    for i, tid in enumerate(sorted_ids):
        t_rec = by_id[tid]
        task_by_idx[i] = t_rec
        vol_by_idx[i] = t_rec[2]
        sig_of[i] = (t_rec[1], t_rec[2], t_rec[3], t_rec[4])
    all_by_vol = tuple((bit_of[idx_of[tid]], vol_of[tid])
                       for tid in sorted(sorted_ids, key=lambda t: vol_of[t]))
    all_mask = (1 << n_tasks) - 1
    total_all_vol = sum((vol_of[tid] for tid in sorted_ids), Decimal(0))
    zero_d = Decimal(0)
    nodes = [0]
    memo = {}

    def _leq(d0, d1):
        for k, v0 in d0.items():
            if v0 > d1.get(k, zero_d):
                return False
        for k, v1 in d1.items():
            if k not in d0 and zero_d > v1:
                return False
        return True

    def dfs(prefix, rem_mask, rem_vol_sum, station_free, sat_free, segments,
            finishes, leftovers, total, completed):
        nodes[0] += 1
        if nodes[0] > node_budget:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "presupuesto de nodos B&B excedido")
        nonlocal best_key, best_sched, best_order
        cap_ub = zero_d
        for _cid, _stu, _sau, _t0u, _t1u, _rateu in parsed_w:
            _startu = max(_t0u, station_free.get(_stu, zero_d),
                          sat_free.get(_sau, zero_d))
            if _t1u > _startu:
                cap_ub = ctx.add(cap_ub, ctx.multiply(_rateu,
                                                      ctx.subtract(_t1u, _startu)))
        cum_vol = zero_d
        extra_comp = 0
        for _bbit, _v in all_by_vol:
            if rem_mask & _bbit:
                cum_vol = ctx.add(cum_vol, _v)
                if cum_vol <= cap_ub:
                    extra_comp += 1
                else:
                    break
        comp_ub = completed + extra_comp
        bits_ub = total + (rem_vol_sum if rem_vol_sum < cap_ub else cap_ub)
        if comp_ub < best_key[0] or (comp_ub == best_key[0]
                                     and bits_ub < best_key[1]):
            return
        if comp_ub == best_key[0] and bits_ub == best_key[1] \
                and prefix > best_order[:len(prefix)]:
            return  # empate solo podría ganar con orden lexicográfico menor
        entries = memo.get(rem_mask)
        if entries:
            for sf0, pf0, comp0, bits0, pref0 in entries:
                if comp0 >= completed and bits0 >= total and pref0 <= prefix \
                        and _leq(sf0, station_free) and _leq(pf0, sat_free):
                    return  # estado dominado: no puede mejorar el óptimo
            memo[rem_mask] = [
                e for e in entries
                if not (completed >= e[2] and total >= e[3] and prefix <= e[4]
                        and _leq(station_free, e[0]) and _leq(sat_free, e[1]))
            ] + [(dict(station_free), dict(sat_free), completed, total, prefix)]
        else:
            memo[rem_mask] = [(dict(station_free), dict(sat_free), completed, total, prefix)]
        if not rem_mask:
            key = (completed, total)
            if key > best_key or (key == best_key and prefix < best_order):
                best_key = key
                best_order = prefix
                best_sched = build_result(list(segments), dict(finishes),
                                          dict(leftovers), total)
            return
        seen_sigs = set()
        m = rem_mask
        while m:
            lsb = m & -m
            m ^= lsb
            i = lsb.bit_length() - 1
            sig = sig_of[i]
            if sig in seen_sigs:
                continue  # simetría exacta: misma (sat, vol, rel, dl) con tid lexicográficamente menor ya explorado
            seen_sigs.add(sig)
            tid = sorted_ids[i]
            sf = dict(station_free)
            pf = dict(sat_free)
            segs = list(segments)
            fin, left = fill(task_by_idx[i], sf, pf, segs)
            fin2 = dict(finishes)
            left2 = dict(leftovers)
            fin2[tid] = fin
            left2[tid] = left
            vt = vol_by_idx[i]
            dfs(prefix + (tid,), rem_mask ^ lsb, ctx.subtract(rem_vol_sum, vt),
                sf, pf, segs, fin2, left2,
                ctx.add(total, ctx.subtract(vt, left)),
                completed + (1 if fin is not None else 0))

    dfs((), all_mask, total_all_vol, {}, {}, [], {}, {}, zero_d, 0)
    return ContactDeadlineOptimalResult(best_sched, best_order, nodes[0])

@dataclass(frozen=True)
class DtnDelivery:
    bundle_id: str
    delivered: bool
    arrival_s: Decimal | None
    hops: tuple

@dataclass(frozen=True)
class DtnResult:
    deliveries: tuple
    contact_busy_until: tuple
    undelivered: tuple

def dtn_route_bundles(*, contacts: tuple, bundles: tuple,
                      max_hops: int = 8) -> DtnResult:
    """Ruteo DTN store-and-forward greedy: por bundle en orden dado, camino de
    llegada más temprana (Dijkstra temporal con esperas) sobre contactos
    dirigidos datos, serializando cada contacto por su tiempo de ocupación.
    Cada salto transmite el bundle completo (store-and-forward); los bundles
    que no llegan antes de su TTL no se transmiten."""
    import heapq as _heapq

    if isinstance(max_hops, bool) or not isinstance(max_hops, int) or max_hops < 1:
        raise _fail(ControlStatus.INVALID, "max_hops: entero >= 1")
    ctx = make_context()
    by_id = {}
    adjacency = {}
    for cid, frm, to, t0, t1, rate in contacts:
        for label, txt in (("contacto", cid), ("nodo origen", frm), ("nodo destino", to)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if cid in by_id:
            raise _fail(ControlStatus.INVALID, f"contacto duplicado: {cid}")
        start_v = _dec(t0, "inicio de contacto")
        end_v = _dec(t1, "fin de contacto")
        if end_v <= start_v:
            raise _fail(ControlStatus.INVALID, "contacto con fin <= inicio")
        rec = (cid, frm, to, start_v, end_v, _pos(rate, "tasa de contacto"))
        by_id[cid] = rec
        adjacency.setdefault(frm, []).append(rec)
    for lst in adjacency.values():
        lst.sort(key=lambda r: (r[3], r[0]))
    contact_free = {cid: Decimal(0) for cid in by_id}
    deliveries = []
    undelivered = []
    seen_b = set()
    for bid, src, dst, size, ready, ttl in bundles:
        for label, txt in (("bundle", bid), ("origen", src), ("destino", dst)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if bid in seen_b:
            raise _fail(ControlStatus.INVALID, f"bundle duplicado: {bid}")
        seen_b.add(bid)
        sz = _pos(size, "tamaño del bundle")
        rd = _nonneg(ready, "instante listo del bundle")
        deadline = None if ttl is None else ctx.add(rd, _pos(ttl, "TTL"))
        if src == dst:
            deliveries.append(DtnDelivery(bid, True, rd, ()))
            continue
        dur = ctx.divide(sz, Decimal(1))  # se divide por contacto (tasa propia)
        _ = dur
        dist = {src: (rd, ())}
        heap = [(rd, 0, 0, src, ())]
        counter = 1
        best = None
        while heap:
            arr, hops, _, node, path = _heapq.heappop(heap)
            cur = dist.get(node)
            if cur is None or arr != cur[0] or path != cur[1]:
                continue
            if node == dst:
                best = (arr, path)
                break
            if hops >= max_hops:
                continue
            for cid, frm, to, t0, t1, rate in adjacency.get(node, ()):
                start = max(arr, t0, contact_free[cid])
                end = ctx.add(start, ctx.divide(sz, rate))
                if end > t1 or (deadline is not None and end > deadline):
                    continue
                prev = dist.get(to)
                if prev is None or end < prev[0]:
                    dist[to] = (end, path + ((cid, start, end),))
                    _heapq.heappush(heap, (end, hops + 1, counter, to,
                                           path + ((cid, start, end),)))
                    counter += 1
        if best is None:
            deliveries.append(DtnDelivery(bid, False, None, ()))
            undelivered.append(bid)
        else:
            arr, path = best
            for cid, _s, e in path:
                contact_free[cid] = e
            deliveries.append(DtnDelivery(
                bid, True, arr, tuple(cid for cid, _s, _e in path)))
    busy = tuple((cid, contact_free[cid]) for cid in sorted(contact_free)
                 if contact_free[cid] > 0)
    return DtnResult(tuple(deliveries), busy, tuple(undelivered))

def dtn_route_bundles_prioritized(*, contacts: tuple, bundles: tuple,
                                  max_hops: int = 8) -> DtnResult:
    """DTN store-and-forward con QoS por prioridad estática (capa 73).

    Los bundles traen un séptimo campo `priority` (entero >= 0; mayor =
    más urgente) y se planifican en ese orden —los bundles se conocen
    todos al planificar (offline)— en vez de en el orden dado, que es lo
    que hace `dtn_route_bundles`. Desempate dentro de la misma prioridad:
    plazo más temprano primero (ready+TTL; sin TTL = infinito), luego
    instante listo y luego id. Cada contacto sigue serializándose sin
    preempción y cada salto transmite el bundle completo, como en la
    base; un bundle prioritario que no cabe antes de su TTL no reserva
    nada y no bloquea a los demás. La salida (`deliveries`/`undelivered`)
    se devuelve en el orden de entrada. QoS dinámico/preemptivo y clases
    con garantía de tasa: no (declarado)."""
    ctx = make_context()
    parsed = []
    seen_b = set()
    for raw in bundles:
        try:
            bid, src, dst, size, ready, ttl, priority = raw
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID,
                        "bundle: tupla (id, origen, destino, tamaño, "
                        "listo, ttl, prioridad)")
        for label, txt in (("bundle", bid), ("origen", src),
                           ("destino", dst)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if bid in seen_b:
            raise _fail(ControlStatus.INVALID, f"bundle duplicado: {bid}")
        seen_b.add(bid)
        if isinstance(priority, bool) or not isinstance(priority, int) \
                or priority < 0:
            raise _fail(ControlStatus.INVALID,
                        "prioridad: entero >= 0")
        rd = _nonneg(ready, "instante listo del bundle")
        deadline = None if ttl is None else ctx.add(rd, _pos(ttl, "TTL"))
        parsed.append(((-priority, deadline is None,
                        deadline if deadline is not None else rd, rd, bid),
                       (bid, src, dst, size, ready, ttl)))
    ordered = tuple(item for _key, item in sorted(parsed, key=lambda p: p[0]))
    result = dtn_route_bundles(contacts=contacts, bundles=ordered,
                                max_hops=max_hops)
    by_id = {d.bundle_id: d for d in result.deliveries}
    input_ids = [item[0] for _key, item in parsed]
    deliveries = tuple(by_id[bid] for bid in input_ids)
    undelivered = tuple(bid for bid in input_ids
                         if bid in set(result.undelivered))
    return DtnResult(deliveries, result.contact_busy_until, undelivered)

@dataclass(frozen=True)
class DtnPreemptiveResult:
    segments: tuple
    deliveries: tuple
    undelivered: tuple
    contact_busy_until: tuple

def dtn_preemptive_schedule(*, contacts: tuple, bundles: tuple) -> DtnPreemptiveResult:
    """QoS dinámico preemptivo por eventos (AE-NET-001, capa 97): los
    bundles (id, origen, destino, tamaño, listo, ttl, prioridad) llegan
    a su instante `listo` y transmiten por contactos dirigidos datos
    (id, estación, satélite, t0, t1, tasa) con serialización por
    estación y satélite. Un bundle de prioridad estrictamente mayor
    que se vuelve listo (o queda pendiente) preempta la transmisión en
    curso de su mismo contacto: el segmento en curso se cierra en ese
    instante (fragmento) y se reanuda después (mismo u otro contacto
    directo origen→destino, de ahí el modelo: un solo salto directo
    por bundle; el ruteo multi-salto sigue en las capas 57/73). Al
    expirar el TTL el segmento en curso se trunca y el resto queda sin
    entregar. Sin clases con garantía de tasa (declarado)."""
    ctx = make_context()
    parsed_c = []
    seen_c = set()
    for cid, station, sat, t0, t1, rate in contacts:
        for label, txt in (("contacto", cid), ("estación", station),
                           ("satélite", sat)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if cid in seen_c:
            raise _fail(ControlStatus.INVALID, f"contacto duplicado: {cid}")
        seen_c.add(cid)
        start_v = _dec(t0, "inicio de contacto")
        end_v = _dec(t1, "fin de contacto")
        if end_v <= start_v:
            raise _fail(ControlStatus.INVALID, "contacto con fin <= inicio")
        parsed_c.append((cid, station, sat, start_v, end_v,
                         _pos(rate, "tasa de contacto")))
    parsed_c.sort(key=lambda c: (c[3], c[1], c[2], c[0]))
    bundles_state = {}
    input_order = []
    for bid, src, dst, size, ready, ttl, priority in bundles:
        for label, txt in (("bundle", bid), ("origen", src), ("destino", dst)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if bid in bundles_state:
            raise _fail(ControlStatus.INVALID, f"bundle duplicado: {bid}")
        if isinstance(priority, bool) or not isinstance(priority, int) \
                or priority < 0:
            raise _fail(ControlStatus.INVALID, "prioridad: entero >= 0")
        rd = _nonneg(ready, "instante listo del bundle")
        sz = _nonneg(size, "tamaño del bundle")
        deadline = None if ttl is None else ctx.add(rd, _pos(ttl, "TTL"))
        bundles_state[bid] = {
            "src": src, "dst": dst, "size": sz, "ready": rd,
            "deadline": deadline, "priority": priority,
            "remaining": sz, "done": False, "finish": None,
            "expired": False, "segments": []}
        input_order.append(bid)
    if src_dst_zero := [b for b in input_order
                        if bundles_state[b]["size"] == 0]:
        for bid in src_dst_zero:
            bundles_state[bid]["done"] = True
            bundles_state[bid]["finish"] = bundles_state[bid]["ready"]
    segments = []
    active = {}  # cid -> [bid, seg_start, rate, station, sat, t1]
    busy_until = {}

    def _close_segment(cid, t):
        bid, seg_start, rate, station, sat, _t1 = active.pop(cid)
        bits = ctx.multiply(rate, ctx.subtract(t, seg_start))
        if bits > 0:
            segments.append(ContactSegment(bid, cid, station, sat,
                                           seg_start, t, bits))
            bundles_state[bid]["segments"].append(cid)
            bundles_state[bid]["remaining"] = ctx.subtract(
                bundles_state[bid]["remaining"], bits)
            busy_until[cid] = t
        return bid


    def _best_pending(contact):
        _cid, station, sat, t0, t1, rate = contact
        cands = []
        for bid in input_order:
            st = bundles_state[bid]
            if st["done"] or st["expired"] or st["remaining"] <= 0:
                continue
            if st["ready"] > now[0] or st["src"] != station:
                continue
            if any(a[0] == bid for a in active.values()):
                continue
            if st["dst"] != sat:
                continue
            cands.append(bid)
        if not cands:
            return None
        return min(cands, key=lambda b: (-bundles_state[b]["priority"],
                                         bundles_state[b]["deadline"]
                                         is None,
                                         bundles_state[b]["deadline"]
                                         or bundles_state[b]["ready"],
                                         bundles_state[b]["ready"], b))

    now = [Decimal(0)]

    event_times = sorted(
        {c[3] for c in parsed_c}
        | {bundles_state[b]["ready"] for b in input_order}
        | {bundles_state[b]["deadline"] for b in input_order
           if bundles_state[b]["deadline"] is not None})
    idx = 0
    guard = 0
    while idx < len(event_times) or active:
        guard += 1
        if guard > 1000000:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "simulación preemptiva sin convergencia de eventos")
        if idx < len(event_times):
            now[0] = event_times[idx]
            idx += 1
        t = now[0]
        # 1) Cerrar segmentos que acaban en t (fin de contacto, deadline
        #    o transmisión completa calculada en el paso 5 anterior).
        for cid in list(active.keys()):
            bid, seg_start, rate, station, sat, t1 = active[cid]
            st = bundles_state[bid]
            seg_end = min(t1, st["deadline"] if st["deadline"] is not None
                          else t1)
            complete_at = ctx.add(seg_start,
                                  ctx.divide(st["remaining"], rate))
            if complete_at <= seg_end:
                seg_end = complete_at
            if seg_end <= t:
                _close_segment(cid, seg_end)
                if st["remaining"] == 0 and not st["done"]:
                    st["done"] = True
                    st["finish"] = seg_end
        # 2) Expirar bundles con deadline en t (los ya cerrados arriba
        #    con remaining>0 quedan expirados; los completos no).
        for bid in input_order:
            st = bundles_state[bid]
            if st["deadline"] is not None and st["deadline"] <= t \
                    and not st["done"] and not st["expired"] \
                    and st["remaining"] > 0:
                st["expired"] = True
        # 3) Preempción: bundle pendiente de mayor prioridad estricta
        #    en un contacto activo lo preempta.
        for cid in list(active.keys()):
            contact = next(c for c in parsed_c if c[0] == cid)
            cand = _best_pending(contact)
            if cand is not None and bundles_state[cand]["priority"] \
                    > bundles_state[active[cid][0]]["priority"]:
                _close_segment(cid, t)
        # 4) Asignar contactos libres en orden.
        for contact in parsed_c:
            cid, station, sat, t0, t1, rate = contact
            if cid in active or t < t0 or t >= t1:
                continue
            if any(a[3] == station or a[4] == sat for a in active.values()):
                continue
            cand = _best_pending(contact)
            if cand is not None:
                active[cid] = [cand, t, rate, station, sat, t1]
        # 5) Siguientes eventos estrictamente futuros.
        future = [et for et in event_times if et > t]
        for cid, (bid, seg_start, rate, station, sat, t1) in active.items():
            st = bundles_state[bid]
            complete_at = ctx.add(seg_start,
                                  ctx.divide(st["remaining"], rate))
            ends = [t1, complete_at]
            if st["deadline"] is not None:
                ends.append(st["deadline"])
            future.extend(e for e in ends if e > t)
        if not future:
            break
        event_times = sorted(set(event_times[idx:]) | set(future))
        idx = 0
    deliveries = []
    undelivered = []
    for bid in input_order:
        st = bundles_state[bid]
        if st["done"]:
            hops = []
            for cid in st["segments"]:
                if cid not in hops:
                    hops.append(cid)
            deliveries.append(DtnDelivery(bid, True, st["finish"],
                                          tuple(hops)))
        else:
            deliveries.append(DtnDelivery(bid, False, None, ()))
            undelivered.append(bid)
    busy = tuple((cid, busy_until[cid]) for cid in sorted(busy_until))
    return DtnPreemptiveResult(tuple(segments), tuple(deliveries),
                               tuple(undelivered), busy)

@dataclass(frozen=True)
class GuaranteedClassService:
    class_name: str
    served_bits: Decimal
    busy_s: Decimal
    achieved_rate_bps: Decimal
    guaranteed_rate_bps: Decimal

@dataclass(frozen=True)
class GuaranteedRateResult:
    completions: tuple
    class_stats: tuple
    makespan_s: Decimal
    overcommitted: bool

def dtn_guaranteed_rate_schedule(*, contacts: tuple, bundles: tuple,
                                 guaranteed_rates: tuple
                                 ) -> GuaranteedRateResult:
    """QoS con tasas garantizadas GPS fluido (AE-NET-001, capa 98):
    un solo cuello de botella directo (ventanas (id,t0,t1,tasa) no
    solapadas que serializan el enlace); cada clase tiene una tasa
    garantizada en bps como peso y, mientras varias clases están
    pendientes, el servicio se reparte proporcional a los pesos
    (generalized processor sharing fluido, trabajo-conservante: si la
    suma de pesos activos ≤ tasa, cada clase recibe al menos su
    garantizada; si la suma supera la tasa de la ventana hay
    sobrecompromiso y se marca `overcommitted`). Bundles
    (id, clase, bits, listo) con FIFO dentro de la clase; fuera de
    ventana el servidor está ocioso. Devuelve completions por bundle,
    servicio/tasa lograda por clase y makespan."""
    ctx = make_context()
    weights = {}
    for entry in guaranteed_rates:
        try:
            cname, rate_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID,
                        "tasa garantizada: tupla (clase, bps)")
        if not isinstance(cname, str) or not cname.strip() \
                or cname in weights:
            raise _fail(ControlStatus.INVALID, f"clase duplicada o sin nombre: {entry!r}")
        weights[cname] = _pos(rate_raw, f"tasa garantizada de {cname}")
    if not weights:
        raise _fail(ControlStatus.INVALID, "hace falta al menos una clase")
    parsed_c = []
    seen_c = set()
    for cid, t0, t1, rate in contacts:
        if not isinstance(cid, str) or not cid.strip() or cid in seen_c:
            raise _fail(ControlStatus.INVALID, f"contacto duplicado o sin id: {cid!r}")
        seen_c.add(cid)
        start_v = _dec(t0, "inicio de ventana")
        end_v = _dec(t1, "fin de ventana")
        if end_v <= start_v:
            raise _fail(ControlStatus.INVALID, "ventana con fin <= inicio")
        parsed_c.append((cid, start_v, end_v, _pos(rate, "tasa de ventana")))
    parsed_c.sort(key=lambda c: (c[1], c[0]))
    for prev, cur in zip(parsed_c, parsed_c[1:]):
        if cur[1] < prev[2]:
            raise _fail(ControlStatus.INVALID,
                        "ventanas solapadas en el cuello de botella único")
    state = {}
    input_order = []
    for bid, cls, bits, ready in bundles:
        if not isinstance(bid, str) or not bid.strip() or bid in state:
            raise _fail(ControlStatus.INVALID, f"bundle duplicado o sin id: {bid!r}")
        if cls not in weights:
            raise _fail(ControlStatus.INVALID, f"clase sin tasa garantizada: {cls!r}")
        state[bid] = {
            "cls": cls, "remaining": _nonneg(bits, "bits del bundle"),
            "ready": _nonneg(ready, "instante listo del bundle"),
            "finish": None}
        input_order.append(bid)
    for bid in input_order:
        if state[bid]["remaining"] == 0:
            state[bid]["finish"] = state[bid]["ready"]
    pending = {cls: [] for cls in weights}
    served = {cls: Decimal(0) for cls in weights}
    busy = {cls: Decimal(0) for cls in weights}
    t = min([c[1] for c in parsed_c]
            + [state[b]["ready"] for b in input_order] or [Decimal(0)])
    arrival_idx = sorted(input_order, key=lambda b: state[b]["ready"])
    arr_pos = 0
    overcommitted = False
    guard = 0
    while True:
        guard += 1
        if guard > 1000000:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "simulación GPS sin convergencia de eventos")
        while arr_pos < len(arrival_idx) \
                and state[arrival_idx[arr_pos]]["ready"] <= t:
            pending[state[arrival_idx[arr_pos]]["cls"]].append(
                arrival_idx[arr_pos])
            arr_pos += 1
        for cls in list(pending):
            pending[cls] = [b for b in pending[cls]
                            if state[b]["remaining"] > 0]
        window = next((c for c in parsed_c if c[1] <= t < c[2]), None)
        active = [cls for cls, q in pending.items() if q]
        if window is None or not active:
            future = [c[1] for c in parsed_c if c[1] > t]
            if arr_pos < len(arrival_idx):
                future.append(state[arrival_idx[arr_pos]]["ready"])
            if not future:
                break
            t = min(future)
            continue
        _cid, t0, t1, rate = window
        total_w = sum((weights[cls] for cls in active), Decimal(0))
        if total_w > rate:
            overcommitted = True
        alloc = {cls: ctx.divide(ctx.multiply(rate, weights[cls]), total_w)
                 for cls in active}
        # siguiente evento: fin de ventana, próxima llegada o fin del
        # bundle cabeza de cada clase activa
        candidates = [t1]
        if arr_pos < len(arrival_idx):
            candidates.append(state[arrival_idx[arr_pos]]["ready"])
        for cls in active:
            head = pending[cls][0]
            candidates.append(ctx.add(
                t, ctx.divide(state[head]["remaining"], alloc[cls])))
        nxt = min(c for c in candidates if c > t)
        dt = ctx.subtract(nxt, t)
        for cls in active:
            bits = ctx.multiply(alloc[cls], dt)
            served[cls] = ctx.add(served[cls], bits)
            busy[cls] = ctx.add(busy[cls], dt)
            remaining_bits = bits
            while remaining_bits > 0 and pending[cls]:
                head = pending[cls][0]
                take = min(state[head]["remaining"], remaining_bits)
                state[head]["remaining"] = ctx.subtract(
                    state[head]["remaining"], take)
                remaining_bits = ctx.subtract(remaining_bits, take)
                if state[head]["remaining"] == 0:
                    state[head]["finish"] = nxt
                    pending[cls].pop(0)
        t = nxt
        if all(state[b]["finish"] is not None for b in input_order):
            break
    completions = tuple((bid, state[bid]["finish"]) for bid in input_order)
    finishes = [state[b]["finish"] for b in input_order
                if state[b]["finish"] is not None]
    makespan = max(finishes) if finishes else Decimal(0)
    stats = []
    for cls in sorted(weights):
        achieved = ctx.divide(served[cls], busy[cls]) if busy[cls] > 0 \
            else Decimal(0)
        stats.append(GuaranteedClassService(cls, served[cls], busy[cls],
                                            achieved, weights[cls]))
    return GuaranteedRateResult(completions, tuple(stats), makespan,
                                overcommitted)


@dataclass(frozen=True)
class DtnGuaranteeFeasibility:
    """Factibilidad de garantía simultánea (AE-NET-001, capa 286): en el
    modelo fluido de un cuello de botella, garantizar todas las tasas a
    la vez exige Σg_i <= tasa de cada ventana; si no, ninguna disciplina
    puede cumplir todas (déficit = Σg - tasa de la peor ventana)."""

    feasible: bool
    total_guaranteed_bps: Decimal
    worst_window_id: str | None
    worst_deficit_bps: Decimal
    windows: tuple


def dtn_guarantee_feasibility(*, contacts: tuple, guaranteed_rates: tuple) -> DtnGuaranteeFeasibility:
    """Comprueba la condición necesaria y suficiente (fluido, un cuello)
    para garantizar simultáneamente todas las tasas: Σ garantizado <=
    tasa en cada ventana. Sin contactos: no factible (sin capacidad)."""
    ctx = make_context()
    total_g = Decimal(0)
    seen_g = set()
    for entry in guaranteed_rates:
        try:
            cname, rate_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "tasa garantizada: tupla (clase, bps)")
        if not isinstance(cname, str) or not cname.strip() or cname in seen_g:
            raise _fail(ControlStatus.INVALID, f"clase duplicada o sin nombre: {entry!r}")
        seen_g.add(cname)
        total_g = ctx.add(total_g, _pos(rate_raw, f"tasa garantizada de {cname}"))
    if not seen_g:
        raise _fail(ControlStatus.INVALID, "hace falta al menos una clase")
    parsed_c = []
    seen_c = set()
    for cid, t0, t1, rate in contacts:
        if not isinstance(cid, str) or not cid.strip() or cid in seen_c:
            raise _fail(ControlStatus.INVALID, f"contacto duplicado o sin id: {cid!r}")
        seen_c.add(cid)
        start_v = _dec(t0, "inicio de ventana")
        end_v = _dec(t1, "fin de ventana")
        if end_v <= start_v:
            raise _fail(ControlStatus.INVALID, "ventana con fin <= inicio")
        parsed_c.append((cid, start_v, end_v, _pos(rate, "tasa de ventana")))
    parsed_c.sort(key=lambda c: (c[1], c[0]))
    for prev, cur in zip(parsed_c, parsed_c[1:]):
        if cur[1] < prev[2]:
            raise _fail(ControlStatus.INVALID, "ventanas solapadas en el cuello de botella único")
    windows = []
    worst_id = None
    worst_deficit = Decimal(0)
    for cid, _t0, _t1, rate in parsed_c:
        deficit = ctx.subtract(total_g, rate)
        if deficit < 0:
            deficit = Decimal(0)
        windows.append((cid, rate, deficit))
        if deficit > worst_deficit:
            worst_deficit = deficit
            worst_id = cid
    if not parsed_c:
        return DtnGuaranteeFeasibility(False, total_g, None, total_g, ())
    return DtnGuaranteeFeasibility(worst_id is None, total_g, worst_id,
                                   worst_deficit, tuple(windows))
