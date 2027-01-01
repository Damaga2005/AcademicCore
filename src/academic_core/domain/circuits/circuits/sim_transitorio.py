# SPDX-License-Identifier: MIT
"""CI-6 §8.5: el transitorio de `simulacion.corre("TRAN")`.

Antes `corre("TRAN")` integraba de un tirón con TR de paso fijo `tstop/400`,
desde reposo, y comparaba TR contra TR/2 con un criterio **puramente
relativo**: una rampa PWL que arranca en 0 V fallaba en el primer paso
(0,39 mV contra 0,39 mV, 0,15 % de diferencia relativa) aunque el resultado
fuera bueno. Ahora:

* **Método** BE, TR (por defecto) o BDF2 (Gear 2); paso **fijo** (`h`, por
  defecto `tstop/400`) o **adaptativo** por LTE (`RELTOL`, `ABSTOL`).
* **Condición inicial**: `"reposo"` (por defecto, compatible con lo de
  antes), `"op"` (el punto de trabajo previo, §8.5 a) o `ic` explícitas por
  pieza (UIC, §8.5 b), que mandan sobre las otras dos.
* **Eventos**: el intervalo se **trocea** en los quiebros de las fuentes
  (flancos del pulso, puntos del PWL, `t0` del escalón, `td1`/`td2` de la
  exponencial) y en `checkpoints` puntos equiespaciados. Cada trozo arranca
  con el estado (tensión de cada C, corriente de cada L) en que acabó el
  anterior y con la fuente evaluada **en** el quiebro: el integrador nunca
  pisa una discontinuidad y el quiebro es un instante de la traza.
* **Cruces de umbral** (`cruces`): el paso en que la tensión cruza el nivel
  se repite desde su estado inicial con longitud τ y τ se biseca hasta que
  el intervalo es < `h·10⁻¹²`: el instante es el del integrador, no el de
  una interpolación lineal entre muestras.
* **Segundo camino**: la misma integración con paso mitad (fijo) o
  tolerancias /10 (adaptativo), comparada en los instantes comunes (los
  límites de cada trozo los pisan las dos) con `|a − b| ≤ 10⁻³·máx(|a|,|b|)
  + 10⁻⁶·máx(1, pico)`: la parte absoluta (VNTOL escalado al pico) es la que
  faltaba.

En un quiebro la traza guarda **una** muestra, la del límite por la
izquierda (la del final del trozo previo): un nodo que salta con la fuente
(p. ej. la propia entrada) aparece con su valor anterior en el quiebro y el
nuevo en el paso siguiente, así que un cruce interpolado sobre esa entrada
lleva hasta h/2 de error.

**Interruptor controlado por tiempo** (§8.13, 2026-11-12): una `R` con
`parameters["interruptor"] = {"ron", "roff", "periodo", "ciclo"[, "retardo"]}`
vale `ron` en `[retardo + k·periodo, retardo + k·periodo + ciclo·periodo)` y
`roff` el resto (su `value` no se usa). Sus flancos son **quiebros**: en cada
trozo la R es constante, así que el motor integra un circuito lineal a trozos
sin saber de interruptores (exacto y rápido por igual). Solo en TRAN: en
otro análisis `corre` lo rehúsa (no hay un valor «del» interruptor).

Límites: el trozo que arranca en un salto instantáneo de una fuente que fija
la tensión de un C (C en lazo con fuentes V) es inconsistente y falla
cerrado; los cruces se buscan en la traza del primer camino.
"""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.arranque_coherente import arranque
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza

from academic_core.errors import AcademicCoreError

METODOS = ("BE", "TR", "BDF2")


class SimulacionPasoMinimo(AcademicCoreError):
    """§8.14 «paso mínimo alcanzado» (`AC-SIM-005`): el paso adaptativo bajó
    del mínimo sin cumplir la tolerancia (discontinuidades, interruptores con
    Ron = 0). `arreglos`: Gear (BDF2), BE o un paso máximo menor."""

    code = "AC-SIM-005"
    category = "simulation"

    def __init__(self, message: str = "", *, arreglos=()):
        super().__init__(message)
        self.arreglos = tuple(arreglos)


class SimulacionOscilacion(AcademicCoreError):
    """§8.14 «oscilación numérica» (`AC-SIM-006`): el trapecio oscila punto a
    punto (no es L-estable: con constantes de tiempo ≪ h o eventos duros sus
    modos rápidos alternan de signo) y el segundo camino no lo confirma.
    `arreglos`: BE o Gear (BDF2), o un paso menor. Si el segundo camino sí
    pasa, la misma detección se da como aviso en `medidas["avisos"]`."""

    code = "AC-SIM-006"
    category = "simulation"

    def __init__(self, message: str = "", *, arreglos=()):
        super().__init__(message)
        self.arreglos = tuple(arreglos)


#: alternancias seguidas de la diferencia entre muestras que se toman por oscilación
RACHA_OSCILACION = 8


def oscilacion_numerica(ys: list, h_rel: Decimal = Decimal("1e-6")) -> int:
    """Racha más larga de diferencias `y[k+1] − y[k]` que **alternan de signo**
    con módulo > `h_rel·máx(1, pico)` (el zigzag punto a punto del trapecio).
    Es una heurística: una señal real cerca de Nyquist (f ≈ 1/(2h)) también
    zigzaguea, y eso es igualmente un paso que no resuelve la señal."""
    if len(ys) < 3:
        return 0
    pico = max(Decimal(1), max(abs(y) for y in ys))
    umbral = h_rel * pico
    racha = mejor = 0
    previa = None
    for a, b in zip(ys, ys[1:]):
        d = b - a
        if abs(d) <= umbral:
            racha, previa = 0, None
            continue
        if previa is not None and (d > 0) != (previa > 0):
            racha += 1
            mejor = max(mejor, racha)
        else:
            racha = 0
        previa = d
    return mejor
INICIOS = ("reposo", "op")
#: tolerancia relativa y absoluta (×máx(1, pico)) del segundo camino
REL_SEGUNDO = Decimal("1e-3")
ABS_SEGUNDO = Decimal("1e-6")
#: tope de bisecciones al localizar un cruce
MAX_BISECCIONES = 80


def _ondas(circuito: Circuit) -> dict:
    from academic_core.domain.circuits.mna.transient import _validate_wave
    out = {}
    for c in circuito.components:
        if c.type.upper() in ("V", "I"):
            spec = _validate_wave(c)
            if spec is not None:
                out[c.ref.upper()] = spec
    return out


#: tope de flancos de interruptor en un transitorio (cada uno es un trozo)
MAX_FLANCOS = 200_000


def interruptor(c: Component) -> dict | None:
    """El interruptor de una R (validado, en Decimal), o None si no lo es."""
    if c.type.upper() != "R" or "interruptor" not in (c.parameters or {}):
        return None
    d = c.parameters["interruptor"]
    if not isinstance(d, dict):
        raise EntradaInvalida(f"{c.ref}: interruptor debe ser un dict")
    falta = {"ron", "roff", "periodo", "ciclo"} - set(d)
    sobra = set(d) - {"ron", "roff", "periodo", "ciclo", "retardo"}
    if falta or sobra:
        raise EntradaInvalida(f"{c.ref}: interruptor con ron, roff, periodo, ciclo "
                              f"[, retardo] (falta {sorted(falta)}, sobra {sorted(sobra)})")
    out = {k: Decimal(str(d.get(k, 0))) for k in ("ron", "roff", "periodo", "ciclo", "retardo")}
    if not (out["ron"] > 0 and out["roff"] > 0 and out["periodo"] > 0
            and 0 <= out["ciclo"] <= 1 and out["retardo"] >= 0):
        raise EntradaInvalida(f"{c.ref}: interruptor con ron, roff, periodo > 0, "
                              "0 ≤ ciclo ≤ 1 y retardo ≥ 0")
    return out


def _flancos(sw: dict, tstop: Decimal, desde: Decimal = Decimal(0)) -> list:
    """Flancos en (desde, desde + tstop), instantes absolutos."""
    t0, per, on = sw["retardo"], sw["periodo"], sw["ciclo"] * sw["periodo"]
    fin = desde + tstop
    if t0 >= fin:
        return []
    k0 = max(0, int((desde - t0) / per) - 1)
    n = int((fin - t0) / per) + 1 - k0
    if 2 * n > MAX_FLANCOS:
        raise EntradaInvalida(f"interruptor: {2 * n} flancos en el transitorio "
                              f"(tope {MAX_FLANCOS}); acorte tstop")
    out = []
    for k in range(k0, k0 + n):
        for t in (t0 + k * per, t0 + k * per + on):
            if desde < t < fin:
                out.append(t)
    return out


def _cerrado(sw: dict, t: Decimal) -> bool:
    if t < sw["retardo"]:
        return False
    fase = (t - sw["retardo"]) % sw["periodo"]
    return fase < sw["ciclo"] * sw["periodo"]


def quiebros(circuito: Circuit, tstop: Decimal, desde: Decimal = Decimal(0)) -> list:
    """Instantes de (desde, desde + tstop) en que alguna fuente o interruptor
    cambia de trozo (absolutos; `desde` = 0 salvo en el régimen permanente)."""
    from academic_core.domain.circuits.circuits.transitorio_ondas import quiebres
    fin = desde + tstop
    out: set = set()
    for c in circuito.components:
        sw = interruptor(c)
        if sw is not None:
            out.update(_flancos(sw, tstop, desde))
    for ref, spec in _ondas(circuito).items():
        if spec["type"] in ("step", "pwl", "exp", "pulse"):
            out.update(t for t in quiebres(spec, desde, fin, ref) if desde < t < fin)
        elif spec["type"] == "noise":
            # cada muestra es un quiebro: entre dos la onda es afín
            nt = spec["nt"]
            k0 = int(desde / nt) + 1
            out.update(nt * k for k in range(k0, int(fin / nt) + 1) if desde < nt * k < fin)
        elif spec["type"] == "dsine" and desde < spec["td"] < fin:
            out.add(spec["td"])           # constante antes de td, seno después
    retardos = _retardos(circuito, tstop)
    if retardos and (len(out) + 1) * len(retardos) <= MAX_QUIEBROS_LINEAS:
        # §8.13: lo que entra en una línea sale TD después: los quiebros
        # retrasados (sumas de los TD) también lo son; así la historia de
        # Branin tiene un punto en cada quiebro y no se interpola a través de él
        # (el arranque también: ahí empieza la onda y su pendiente salta)
        base = set(out) | {desde}
        out.update(b + o for b in base for o in retardos if desde < b + o < fin)
    return sorted(out)


#: tope de quiebros retrasados por las líneas (fuera de él, sin añadirlos: la
#: historia se interpola y TR contra TR/2 decide)
MAX_QUIEBROS_LINEAS = 50_000


def _retardos(circuito: Circuit, tstop: Decimal) -> list:
    """Sumas de los TD de las líneas ideales (con repetición) menores que tstop."""
    from academic_core.domain.circuits.mna.linea import parametros
    tds = sorted({parametros(c).td for c in circuito.components if c.type.upper() == "Z"})
    if not tds or tds[0] <= 0:
        return []
    hechas, frente = set(), {Decimal(0)}
    while frente and len(hechas) <= MAX_QUIEBROS_LINEAS:
        nuevo = {o + td for o in frente for td in tds if o + td < tstop} - hechas
        hechas |= nuevo
        frente = nuevo
    return sorted(hechas) if len(hechas) <= MAX_QUIEBROS_LINEAS else []


_AFINES = ("step", "pulse", "pwl", "noise")


def _fuentes_del_trozo(circuito: Circuit, a: Decimal, b: Decimal) -> Circuit:
    """Entre dos quiebros consecutivos un escalón, un pulso o un PWL son
    **afines**: se sustituyen por el PWL de dos puntos `(a, s(a⁺))`,
    `(b, s(b⁻))`. Así el último paso del trozo usa el límite por la izquierda
    del quiebro y no el valor de después (un flanco en `b` ya no se adelanta
    al paso que acaba en `b`)."""
    from decimal import Context

    from academic_core.domain.circuits.mna.transient import _validate_wave, _wave_value
    from academic_core.domain.circuits.units import Quantity, parse_unit
    ctx = Context(prec=50)
    out = Circuit(circuito.name)
    for c in circuito.components:
        sw = interruptor(c)
        if sw is not None:                  # constante en el trozo: su estado en el medio
            r = sw["ron"] if _cerrado(sw, (a + b) / 2) else sw["roff"]
            out.add(Component(c.ref, "R", Quantity(r, parse_unit("ohm")), dict(c.pins),
                              {k: v for k, v in (c.parameters or {}).items()
                               if k != "interruptor"}, dict(c.metadata or {})))
            continue
        spec = _validate_wave(c) if c.type.upper() in ("V", "I") else None
        if spec is None or spec["type"] not in _AFINES:
            out.add(c)
            continue
        dc = c.value.to_base()
        sa = _wave_value(spec, dc, a, ctx)
        sm = _wave_value(spec, dc, (a + b) / 2, ctx)
        sb = 2 * sm - sa                    # límite por la izquierda (afín en (a, b))
        u = parse_unit("V" if c.type.upper() == "V" else "A")
        onda = {"type": "pwl", "points": ((a, Quantity(sa, u)), (b, Quantity(sb, u)))}
        out.add(Component(c.ref, c.type, c.value, dict(c.pins),
                          {**{k: v for k, v in (c.parameters or {}).items() if k != "wave"},
                           "wave": onda}, dict(c.metadata or {})))
    return out


def _fuentes_en(circuito: Circuit, t: Decimal) -> dict:
    """El valor de cada fuente V e I en el instante ``t``."""
    from decimal import Context

    from academic_core.domain.circuits.mna.transient import _validate_wave, _wave_value
    ctx = Context(prec=50)
    return {c.ref.upper(): _wave_value(_validate_wave(c), c.value.to_base(), t, ctx)
            for c in circuito.components if c.type.upper() in ("V", "I")}


def _sin_amperimetros(circuito: Circuit) -> Circuit:
    """El mismo circuito con cada fuente fija de 0 V hecha un cable: un amperímetro no abre una malla de bobinas."""
    uso = [n for c in circuito.components for n in (*c.pins.values(), *(v for k, v in (c.parameters or {}).items() if k in ("cp", "cn")))]
    # una H con la salida al aire solo mide: se va con su amperímetro. Si manda en otra pieza, su fuente se queda
    miden = {c.ref for c in circuito.components if c.type.upper() == "H" and any(uso.count(n) == 1 for n in c.pins.values())}
    mandan = {str((c.parameters or {}).get("control_ref", "")).upper() for c in circuito.components if c.type.upper() in ("F", "H") and c.ref not in miden}
    sigue: dict = {}

    def nudo(n: str) -> str:
        while n in sigue:
            n = sigue[n]
        return n
    quedan = []
    for c in circuito.components:
        if c.ref in miden:
            continue
        if c.type.upper() != "V" or c.ref.upper() in mandan or c.value.to_base() or set(c.parameters or {}) - {"ac_mag", "ac_phase", "spice_extra"}:
            quedan.append(c)
            continue
        a, b = sorted((nudo(n) for n in c.pins.values()), key=lambda n: n not in ("0", "GND"))
        if a != b:
            sigue[b] = a
    if not sigue:
        return circuito
    out = Circuit(circuito.name)
    for c in quedan:
        params = {k: nudo(v) if k in ("cp", "cn") else v for k, v in (c.parameters or {}).items()}
        out.add(replace(c, pins={p: nudo(n) for p, n in c.pins.items()}, parameters=params))
    return out


def _bobinas_en_malla(circuito: Circuit, t: Decimal) -> dict:
    """La corriente de cada bobina en el punto de trabajo cuando hay bobinas en malla, que la continua no reparte; si no, ``{}``."""
    from academic_core.domain.circuits.circuits.bobinas_en_continua import corrientes_de_bobinas, corto_en_continua, reparte
    from academic_core.domain.circuits.mna import rapido as R
    circuito = _sin_amperimetros(circuito)
    if porque := corto_en_continua(circuito, _fuentes_en(circuito, t)):
        raise EntradaInvalida(porque)
    cierran = {x.ref for x, _camino in reparte(circuito)[1]}
    if not cierran:
        return {}
    abierto = Circuit(circuito.name)
    for c in circuito.components:
        if c.ref not in cierran:
            abierto.add(c)
    try:
        sis = R.ensambla(abierto)
        x0, _ic, _vl = R.estado_inicial(sis, "dc", t0=float(t))
    except (R.SingularRapido, R.NoSoportado):
        return {}
    cables = {ref: Decimal(repr(x0[k])) for ref, k, _l in sis.bobs}
    return {ref.upper(): v for ref, v in corrientes_de_bobinas(circuito, {ref: ref for ref in cables}, cables).items()}


def _con_ic(circuito: Circuit, ics: dict, nombre: str, libres=()) -> Circuit:
    """Con la ic de `ics` en cada pieza; las de `libres` se quedan sin ninguna."""
    from academic_core.domain.circuits.units import Quantity, parse_unit
    gemelo = Circuit(nombre)
    for c in circuito.components:
        ref = c.ref.upper()
        if c.type.upper() in ("C", "L") and ref in ics:
            unidad = parse_unit("V" if c.type.upper() == "C" else "A")
            gemelo.add(Component(
                c.ref, c.type, c.value, dict(c.pins),
                {**(c.parameters or {}), "ic": Quantity(Decimal(ics[ref]), unidad)},
                dict(c.metadata or {})))
        elif ref in libres:
            gemelo.add(Component(c.ref, c.type, c.value, dict(c.pins),
                                 {k: v for k, v in (c.parameters or {}).items() if k != "ic"}, dict(c.metadata or {})))
        else:
            gemelo.add(c)
    return gemelo


def _estado_final(circuito: Circuit, res, i: int = -1) -> dict:
    """Tensión de cada C y corriente de cada L en la muestra `i`."""
    out = {}
    for c in circuito.components:
        t = c.type.upper()
        if t == "C":
            a = res.node_trajectories.get(c.pins["1"])
            b = res.node_trajectories.get(c.pins["2"])
            va = a[i] if a is not None else Decimal(0)
            vb = b[i] if b is not None else Decimal(0)
            out[c.ref.upper()] = va - vb
        elif t == "L":
            out[c.ref.upper()] = res.inductor_currents[c.ref.upper()][i]
    return out


def _config(metodo, dur, h, adaptativo, reltol, abstol, t0, continuacion=None,
            cargas_previas=None, reiniciar_orden=False):
    from academic_core.domain.circuits.mna.transient import TransientConfig
    if adaptativo:
        hmax = min(h, dur)
        hmin = min(hmax, max(dur * Decimal("1e-9"), Decimal("1e-15")))
        h0 = min(hmax, dur / 50)
        if continuacion is not None and continuacion.h_hist:
            # sigue con el último paso aceptado, no con el de arranque
            h0 = max(hmin, min(hmax, continuacion.h_hist[-1]))
        return TransientConfig(method=metodo, tstop=dur, h_init=h0,
                               h_min=hmin, h_max=hmax, reltol=reltol,
                               abstol=abstol, adaptive=True, t_origin=t0,
                               continuation=continuacion,
                               cargas_previas=cargas_previas,
                               reiniciar_orden=reiniciar_orden)
    hh = min(h, dur)
    return TransientConfig(method=metodo, tstop=dur, h_init=hh, h_min=hh, h_max=hh,
                           reltol=Decimal("1e-9"), abstol=Decimal("1e-12"),
                           adaptive=False, t_origin=t0, continuation=continuacion,
                           cargas_previas=cargas_previas,
                           reiniciar_orden=reiniciar_orden)


class _Branin:
    """§8.13 (2026-12-02): las líneas `Z` en el motor exacto (`mna.transient`),
    que no las tiene, por el método de las características (Branin): en cada
    puerto, ``v1 − Z0·i1 = E1(t) = v2(t − TD) + Z0·i2(t − TD)`` y simétrico (las
    corrientes entran en la línea por los pines 1 y 3). En un trozo de duración
    ≤ TD, E1 y E2 solo dependen de la historia de trozos anteriores: cada puerto
    se sustituye por Z0 en serie con una fuente V cuya onda es la **PWL** de esa
    historia retrasada TD (sus instantes y los extremos del trozo), y el motor
    exacto integra el trozo con sus BE/TR/BDF2 y con no lineales. Tras cada trozo
    se anota la historia de los dos puertos (tensiones de nodo; la corriente,
    por la caída en Z0). Es el mismo modelo que el motor rápido; aquí con 50
    cifras, cualquier método y dispositivos no lineales.

    La historia inicial: la `ic` de la línea (ts, v1, i1, v2, i2), o en reposo
    ceros, o con `inicio="op"` la del punto de trabajo con la línea en continua.
    Sin pérdidas o con pérdidas **sin distorsión** (R/L = G/C): Branin es exacto
    con la onda atenuada e^(−√(RG)); con distorsión no lo es y `integra` parte
    la línea en celdas (`lineas.en_celdas`)."""

    def __init__(self, circuito: Circuit, h, adaptativo: bool, inicio: str, ic: dict,
                 desde: Decimal = Decimal(0)):
        self.desde = desde
        from academic_core.domain.circuits.mna.linea import parametros
        self.lineas = {}
        for c in sorted(circuito.components, key=lambda x: x.ref.upper()):
            if c.type.upper() == "Z":
                p = parametros(c)
                if not p.sin_distorsion:
                    raise EntradaInvalida(       # `integra` ya la ha partido en celdas
                        f"{c.ref}: línea con distorsión (R/L ≠ G/C): Branin no es exacto")
                self.lineas[c.ref.upper()] = (c, p)
        self.td_min = min(p.td for _c, p in self.lineas.values())
        self.h, self.adaptativo = h, adaptativo
        if not adaptativo and h > self.td_min:
            exc = EntradaInvalida(f"paso {h} s > TD = {self.td_min} s de una línea: la "
                                  "historia de Branin no llegaría a tiempo (paso ≤ TD). "
                                  f"Qué hacer: un paso h ≤ {self.td_min} s o el paso "
                                  "adaptativo")
            exc.arreglos = ({"h": str(self.td_min)}, {"paso": "adaptativo"})
            raise exc
        usados = {c.ref.upper() for c in circuito.components}
        redes = set(circuito.nets)
        self.piezas, self.internos = {}, set()
        for ref in self.lineas:
            nombres = []
            for lado in (1, 2):
                n = 0
                while f"{ref}_branin{lado}_{n}" in redes:
                    n += 1
                red = f"{ref}_branin{lado}_{n}"
                redes.add(red)
                self.internos.add(red)
                r = _ref_libre(usados, "R")
                v = _ref_libre(usados, "V")
                nombres.append((red, r, v))
            self.piezas[ref] = nombres
        self.hist = {}
        for ref, (c, _p) in self.lineas.items():
            if ref in ic:
                self.hist[ref] = [list(col) for col in ic[ref]]
            elif inicio == "reposo":
                self.hist[ref] = [[desde]] + [[Decimal(0)] for _ in range(4)]
            else:
                self.hist[ref] = None
        if any(v is None for v in self.hist.values()):
            self._historia_op(circuito)

    def _historia_op(self, circuito: Circuit) -> None:
        """Historia constante del punto de trabajo (la línea en continua de
        `lineas.en_continua`). Sin pérdidas es el transformador 1:1 y sus
        corrientes de pierna son i1 e i2 (entrando por los pines 1 y 3). Con
        pérdidas sin distorsión (k = e^(−αℓ) < 1), con las tensiones de puerto del
        OP las dos ecuaciones de Branin en continua dan las corrientes:
        v1 − Z0·i1 = k·(v2 + Z0·i2) y v2 − Z0·i2 = k·(v1 + Z0·i1)."""
        from academic_core.domain.circuits.circuits.lineas import en_continua
        from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
        from academic_core.domain.circuits.mna.analysis import dc_equivalent
        cdc = en_continua(dc_equivalent(circuito))
        r = corre(cdc, Analisis("OP"))
        v = dict(r.puntos)
        corr = {k.upper(): x for k, x in (r.medidas.get("corrientes") or {}).items()}
        piernas = {(comp.metadata or {}).get("linea", "").upper(): comp.ref.upper()
                   for comp in cdc.components if comp.type.upper() == "T"
                   and (comp.metadata or {}).get("modelo") == "continua sin pérdidas"}
        for ref, (c, p) in self.lineas.items():
            if self.hist.get(ref) is not None:
                continue

            def u(a, b):
                return _a_decimal(v.get(c.pins[a], 0)) - _a_decimal(v.get(c.pins[b], 0))
            v1, v2 = u("1", "2"), u("3", "4")
            if ref in piernas:
                i1, i2 = (_a_decimal(corr[f"{piernas[ref]}:{k}"]) for k in (1, 2))
            else:
                k, z0 = p.atenuacion, p.z0
                det = z0 * z0 * (1 - k * k)
                b1, b2 = k * v2 - v1, k * v1 - v2
                i1 = (-z0 * b1 + k * z0 * b2) / det
                i2 = (-z0 * b2 + k * z0 * b1) / det
            self.hist[ref] = [[self.desde], [v1], [i1], [v2], [i2]]

    def cortes(self, tstop: Decimal) -> set:
        """Cortes para que cada trozo dure ≤ TD (en la rejilla de h si es fijo)."""
        paso = self.td_min if self.adaptativo else \
            (self.td_min / self.h).to_integral_value(rounding="ROUND_FLOOR") * self.h
        return {paso * k for k in range(1, int(tstop / paso) + 1) if 0 < paso * k < tstop}

    def tramo(self, tramo: Circuit, a: Decimal, b: Decimal) -> Circuit:
        from academic_core.domain.circuits.mna.rapido import _historia_en
        from academic_core.domain.circuits.units import Quantity, parse_unit
        voltio, ohm = parse_unit("V"), parse_unit("ohm")
        out = Circuit(tramo.name)
        for c in tramo.components:
            ref = c.ref.upper()
            if ref not in self.lineas:
                out.add(c)
                continue
            _c, p = self.lineas[ref]
            hist = self.hist[ref]
            ts = hist[0]
            # instantes de la PWL: los de la historia retrasados TD dentro del trozo,
            # y los extremos del trozo
            tt = sorted({a, b} | {t + p.td for t in ts if a < t + p.td < b})
            for lado, (red, r, v) in zip((1, 2), self.piezas[ref]):
                mas, menos = (c.pins["1"], c.pins["2"]) if lado == 1 else \
                    (c.pins["3"], c.pins["4"])
                puntos = []
                for t in tt:
                    v1, i1, v2, i2 = _historia_en(hist, t - p.td)
                    e = p.atenuacion * ((v2 + p.z0 * i2) if lado == 1 else (v1 + p.z0 * i1))
                    puntos.append((t, Quantity(Decimal(e), voltio)))
                out.add(Component(r, "R", Quantity(p.z0, ohm), {"1": mas, "2": red}, {},
                                  {"linea": c.ref, "branin": lado}))
                out.add(Component(v, "V", Quantity(Decimal(0), voltio), {"+": red, "-": menos},
                                  {"wave": {"type": "pwl", "points": tuple(puntos)}},
                                  {"linea": c.ref, "branin": lado}))
        return out

    def registra(self, res, a: Decimal, b: Decimal) -> None:
        nt = res.node_trajectories
        for ref, (c, p) in self.lineas.items():
            (n1, _r1, _v1), (n2, _r2, _v2) = self.piezas[ref]

            def tray(red):
                t = nt.get(red)
                return t if t is not None else [Decimal(0)] * len(res.times)
            p1, p2, s1, s2 = (tray(c.pins[k]) for k in ("1", "2", "3", "4"))
            m1, m2 = tray(n1), tray(n2)
            hist = self.hist[ref]
            ultimo = hist[0][-1]
            for k, t in enumerate(res.times):
                tt = a + t
                if tt <= ultimo:
                    continue
                for col, val in zip(hist, (tt, p1[k] - p2[k], (p1[k] - m1[k]) / p.z0,
                                           s1[k] - s2[k], (s1[k] - m2[k]) / p.z0)):
                    col.append(val)
            # basta la historia de los últimos TD (y un punto antes)
            corte = b - p.td
            j = 0
            while j + 1 < len(hist[0]) and hist[0][j + 1] <= corte:
                j += 1
            if j:
                for col in hist:
                    del col[:j]

    def historias(self) -> dict:
        return {ref: tuple(tuple(col) for col in h) for ref, h in self.hist.items()}


def _a_decimal(x) -> Decimal:
    from fractions import Fraction
    if isinstance(x, Fraction):
        return Decimal(x.numerator) / Decimal(x.denominator)
    return x if isinstance(x, Decimal) else Decimal(repr(x))


def _ref_libre(usados: set, letra: str, desde: int = 9500) -> str:
    k = desde
    while f"{letra}{k}".upper() in usados:
        k += 1
    usados.add(f"{letra}{k}".upper())
    return f"{letra}{k}"


def integra(circuito: Circuit, *, tstop: Decimal, metodo: str = "TR",
            h: Decimal | None = None, adaptativo: bool = False,
            reltol: Decimal = Decimal("1e-3"), abstol: Decimal = Decimal("1e-12"),
            inicio: str = "reposo", ic: dict | None = None,
            checkpoints: int = 10, motor: str = "exacto",
            celdas: int | None = None, desde: Decimal = Decimal(0), finura: float = 1.0) -> dict:
    """Integra por trozos. Devuelve tiempos, trayectorias de nodos, corrientes
    de L, los límites de trozo y el estado al inicio de cada paso (para los
    cruces). `motor`: "exacto" (`mna.transient`, Decimal de 50 cifras) o
    "rapido" (`mna.rapido`, coma flotante; solo BE/TR de paso fijo).

    Líneas con pérdidas y **distorsión** (R/L ≠ G/C, 2026-12-02): se parten en
    `celdas` tramos sin pérdidas con las pérdidas concentradas entre ellos
    (`lineas.en_celdas`; por defecto `lineas.celdas_auto`); `corre_tran`
    comprueba contra el doble de tramos. `finura` < 1 aprieta el paso interno de `mna.rapido_uniones` (el de
    los circuitos con carga en las uniones; a los demás no les afecta). Las redes internas no salen en el
    resultado; su estado (la historia de cada tramo) sí está en `estado_final`."""
    from academic_core.domain.circuits.mna.transient import (
        TransientStatus, solve_transient,
    )
    metodo = metodo.upper()
    if metodo not in METODOS:
        raise EntradaInvalida(f"método {metodo!r}; son {', '.join(METODOS)}")
    if inicio not in INICIOS:
        raise EntradaInvalida(f"inicio {inicio!r}; son {', '.join(INICIOS)} (o ic)")
    if tstop <= 0:
        raise EntradaInvalida("tstop debe ser > 0")
    if motor not in ("exacto", "rapido"):
        raise EntradaInvalida(f"motor {motor!r}: exacto o rapido")
    if motor == "rapido" and (adaptativo or metodo not in ("BE", "TR")):
        raise EntradaInvalida("el motor rápido integra BE o TR de paso fijo")
    h = tstop / 400 if h is None else h
    if h <= 0:
        raise EntradaInvalida("h debe ser > 0")
    from academic_core.domain.circuits.circuits.lineas import (
        celdas_auto, con_distorsion, en_celdas,
    )
    internas_celdas: set = set()
    bobinas_celdas: set = set()
    n_celdas = None
    if con_distorsion(circuito):
        n_celdas = celdas if celdas is not None else celdas_auto(circuito, h)
        circuito, internas_celdas = en_celdas(circuito, n_celdas)
        bobinas_celdas = {c.ref.upper() for c in circuito.components
                          if c.type.upper() == "L" and (c.metadata or {}).get("linea")}
    lineas_z = {c.ref.upper() for c in circuito.components if c.type.upper() == "Z"}
    # §8.13 (2026-12-02): la ic de una línea es su historia (ts, v1, i1, v2, i2),
    # la que el motor rápido pasa de un trozo a otro; la usa el régimen permanente
    ic = {k.upper(): (_historia_ic(k, v) if k.upper() in lineas_z else Decimal(str(v)))
          for k, v in (ic or {}).items()}
    dinamicos = {c.ref.upper() for c in circuito.components if c.type.upper() in ("C", "L")}
    sobra = set(ic) - dinamicos - lineas_z
    if sobra:
        raise EntradaInvalida(f"ic de piezas que no son C, L ni líneas: {sorted(sobra)}")
    if inicio == "reposo":
        ics = {r: Decimal(0) for r in dinamicos}
        ics.update(ic)
    else:
        ics = dict(ic) or _bobinas_en_malla(circuito, Decimal(desde))
    desde = Decimal(desde)
    fin = desde + tstop
    reales = set(quiebros(circuito, tstop, desde))
    cortes = set(reales)
    branin = None
    if lineas_z and motor != "rapido":
        # §8.13 (2026-12-02): la línea en el motor exacto, por Branin con fuentes PWL
        # hechas de la historia (`_Branin`); trozos de duración ≤ TD
        branin = _Branin(circuito, h, adaptativo, inicio, ic, desde)
        cortes.update(desde + t for t in branin.cortes(tstop))
    if checkpoints > 1:
        # cortes de punto de control (§8.1/§8.2). 2026-12-02: el motor exacto los
        # cruza con la historia del integrador (`TransientContinuation`), sin
        # reiniciar, y con paso fijo caen en la rejilla de h: así el resultado no
        # depende de dónde caen (antes cada corte reiniciaba BDF2 con un paso de BE
        # y TR con i_C/v_L recalculadas, y un periodo integrado solo no daba lo
        # mismo que dentro de una corrida larga). En los quiebros de las fuentes
        # se sigue reiniciando, como SPICE en sus breakpoints.
        if adaptativo:
            cortes.update(desde + tstop * k / checkpoints for k in range(1, checkpoints))
        else:
            pasos = tstop / h
            cortes.update(desde + (pasos * k / checkpoints).to_integral_value() * h
                          for k in range(1, checkpoints))
    limites = [desde] + sorted(t for t in cortes if desde < t < fin) + [fin]
    tiempos: list = []
    nudos: dict = {}
    corrientes: dict = {}
    from academic_core.domain.circuits.circuits import sim_control as SC
    punto = SC.punto
    clave = desde = continuacion = None
    if SC.hay_control():
        # §8.1/§8.2: estado tras cada trozo, para parciales y para reanudar
        from academic_core.domain.circuits.mna.analysis import circuit_digest
        clave = SC.huella("TRAN", circuit_digest(circuito), n_celdas, desde, tstop, metodo, h,
                          adaptativo,
                          reltol, abstol, inicio, sorted(ic.items()), checkpoints, motor, finura,
                          tuple(limites))
        previo = SC.recupera(clave)
        if previo is not None:
            desde = previo.k + 1
            ics = dict(previo.ics)
            continuacion = previo.continuacion
            tiempos = list(previo.tiempos[:previo.n])
            nudos = {k_: list(v[:previo.n]) for k_, v in previo.nudos.items()}
            corrientes = {k_: list(v[:previo.n]) for k_, v in previo.corrientes.items()}
            if branin is not None:
                for ref in branin.lineas:
                    branin.hist[ref] = [list(col) for col in ics[ref]]
    saltos: dict = {}
    tiene_sw = any(interruptor(c) is not None for c in circuito.components)
    tiene_afines = any(spec["type"] in _AFINES for spec in _ondas(circuito).values())
    sis_base = None
    if motor == "rapido" and not tiene_sw:
        from academic_core.domain.circuits.mna import rapido as _R_tran
        sis_base = _R_tran.ensambla(circuito)
    for k, (a, b) in enumerate(zip(limites, limites[1:])):
        if desde is not None and k < desde:
            continue
        punto("TRAN: trozo", k, len(limites) - 1)
        sigue = continuacion if (k > 0 and a not in reales) else None
        cargas_previas = None
        if sigue is None and continuacion is not None and any(
                getattr(continuacion, c, None) for c in ("dyn_q", "dyn_qd", "dyn_qm", "dyn_qj")):
            cargas_previas = {"dyn_q": getattr(continuacion, "dyn_q", {}),
                              "dyn_qd": getattr(continuacion, "dyn_qd", {}),
                              "dyn_qm": getattr(continuacion, "dyn_qm", {}),
                              "dyn_qj": getattr(continuacion, "dyn_qj", {}),
                              "dyn_qp": getattr(continuacion, "dyn_qp", {}),
                              "x": continuacion.x} or None
        trozo = _fuentes_del_trozo(circuito, a, b) if (tiene_sw or tiene_afines) else circuito
        impuesto = ics
        if ics:
            # condensadores en bucle con fuentes (o bobinas en serie): qué se impone y qué salta
            impuesto, de_golpe = arranque(trozo, ics, _fuentes_en(trozo, a))
            if k == 0:
                saltos = de_golpe
        if motor == "rapido":
            sis_tramo = None
            if sis_base is not None:
                if not tiene_afines:
                    sis_tramo = sis_base
                else:
                    sis_tramo = _reusa_sis_con_ondas(sis_base, trozo)
            res = _tramo_rapido(trozo, impuesto, metodo, h, a, b, finura,
                                k == 0 and inicio == "reposo", sis=sis_tramo)
        else:
            tramo = _con_ic(trozo, impuesto, f"{circuito.name}@{a}", set(ics) - set(impuesto))
            if branin is not None:
                tramo = branin.tramo(tramo, a, b)
            res = solve_transient(tramo, _config(metodo, b - a, h, adaptativo, reltol,
                                                 abstol, a, sigue,
                                                 cargas_previas=cargas_previas,
                                                 reiniciar_orden=False))
        if res.status == TransientStatus.TIMESTEP_TOO_SMALL:
            raise SimulacionPasoMinimo(
                f"transitorio {metodo} en el trozo [{a}, {b}] s: el paso adaptativo "
                f"llegó al mínimo sin cumplir la tolerancia "
                f"({'; '.join(res.diagnostics[-2:])}). Qué hacer: Ron/Roff finitos en "
                "los interruptores, un paso máximo (h) menor, o Gear (BDF2)/BE (§8.14)",
                arreglos=[{"metodo": "BDF2"}, {"metodo": "BE"}, {"h": str(h / 10)}])
        if res.status == TransientStatus.MAX_STEPS:
            _limite_del_motor(res, metodo, a, b)
        if res.status != TransientStatus.COMPLETED:
            if res.status == TransientStatus.DIVERGED and metodo == "TR" and \
                    not adaptativo and motor != "rapido":
                _diagnostica_trapecio(tramo, res, a, b, h, adaptativo, reltol, abstol)
            raise InvarianteRota(
                f"transitorio {metodo} en el trozo [{a}, {b}] s: {res.status.value} "
                f"({'; '.join(res.diagnostics[-2:])})")
        salta = 0 if k == 0 else 1          # el primer punto es el último del trozo previo
        if branin is not None and res.status == TransientStatus.COMPLETED:
            branin.registra(res, a, b)
        tiempos.extend(a + t for t in res.times[salta:])
        for net, tray in res.node_trajectories.items():
            if (branin is not None and net in branin.internos) or net in internas_celdas:
                continue
            nudos.setdefault(net, []).extend(tray[salta:])
        for ref, tray in res.inductor_currents.items():
            if ref in bobinas_celdas:
                continue
            corrientes.setdefault(ref, []).extend(tray[salta:])
        ics = res.estado_final if motor == "rapido" else _estado_final(circuito, res)
        if branin is not None:
            ics.update(branin.historias())
        continuacion = getattr(res, "continuation", None)
        if clave is not None:
            SC.guarda(clave, SC.EstadoTran(k, len(limites) - 1, len(tiempos), dict(ics),
                                           tiempos, nudos, corrientes, continuacion))
    if motor == "rapido":
        nudos, corrientes = _Perezoso(nudos), _Perezoso(corrientes)
    return {"tiempos": tiempos, "nudos": nudos, "corrientes": corrientes,
            "limites": limites, "metodo": metodo, "h": h, "adaptativo": adaptativo,
            "motor": motor, "estado_final": dict(ics), "celdas": n_celdas, "desde": desde, "saltos": saltos,
            "uniones": "__uniones__" in ics}


def _historia_ic(ref: str, v) -> tuple:
    """La historia de una línea dada como ic: cinco sucesiones de números de la
    misma longitud (≥ 1), con los tiempos crecientes."""
    try:
        cols = tuple(tuple(_a_decimal(x) for x in col) for col in v)
    except (TypeError, ValueError, ArithmeticError):
        raise EntradaInvalida(f"ic de {ref}: la historia de una línea es (ts, v1, i1, v2, "
                              "i2)") from None
    if len(cols) != 5 or not cols[0] or len({len(c) for c in cols}) != 1 or \
            any(b <= a for a, b in zip(cols[0], cols[0][1:])):
        raise EntradaInvalida(f"ic de {ref}: la historia de una línea es (ts, v1, i1, v2, i2) "
                              "con la misma longitud y tiempos crecientes")
    return cols


#: un resto final de a lo sumo esta fracción del paso se absorbe (como `mna.transient`)
_SLIVER = Decimal("1e-12")


def _reusa_sis_con_ondas(sis_base, trozo: Circuit):
    """Reutiliza `sis_base` (topología, G, b, C, L, dispositivos y caché LU)
    actualizando solo las ondas PWL de las fuentes del trozo."""
    from academic_core.domain.circuits.mna.rapido import SistemaRapido
    from academic_core.domain.circuits.mna.transient import _validate_wave
    ondas = []
    for c in sorted(trozo.components, key=lambda c: c.ref.upper()):
        t = c.type.upper()
        if t in ("V", "I"):
            spec = _validate_wave(c)
            if spec is not None and spec.get("type") != "dc":
                finfo = sis_base.fuentes[c.ref.upper()]
                donde = finfo[1] if t == "V" else (finfo[1], finfo[2])
                ondas.append((c.ref, t, spec, c.value.to_base(), donde))
    sis = SistemaRapido(
        trozo, sis_base.n, sis_base.nudos, sis_base.aux, sis_base.g, sis_base.b,
        sis_base.caps, sis_base.bobs, ondas, sis_base.fuentes, None,
        sis_base.lineas, sis_base.perdidas, sis_base.dispositivos)
    if sis_base._cache_tran is None:
        sis_base._cache_tran = {}
    sis._cache_tran = sis_base._cache_tran
    return sis


def _tramo_rapido(tramo: Circuit, ics: dict, metodo: str, h: Decimal, a: Decimal,
                  b: Decimal, finura: float = 1.0, reposo: bool = False,
                  sis=None):
    """Un trozo con `mna.rapido`, devuelto con la forma del resultado de
    `solve_transient` que usa `integra` (tiempos relativos al trozo, Decimal).

    Mismo estado inicial que el motor exacto (C con tensión dada = fuente de
    tensión, sin ella abierto; L con corriente dada = fuente de corriente,
    sin ella en corto). Paso fijo `min(h, b − a)`; si el trozo no es múltiplo,
    un último paso con el resto (si el resto es ≤ 10⁻¹²·h, el motor exacto lo
    absorbe alargando el último paso y aquí se desprecia: el instante final se
    etiqueta `b`)."""
    from types import SimpleNamespace

    from academic_core.domain.circuits.mna import rapido as R
    from academic_core.domain.circuits.mna.transient import TransientStatus
    if sis is None:
        sis = R.ensambla(tramo)
    tipos = {c.ref.upper(): c.type.upper() for c in tramo.components}
    vc = {r: v for r, v in ics.items() if tipos.get(r) == "C"}
    il = {r: v for r, v in ics.items() if tipos.get(r) == "L"}
    # líneas ideales (§8.13): su historia de los últimos TD pasa de un trozo al siguiente
    hist = {r: tuple(tuple(float(x) for x in col) for col in v)
            for r, v in ics.items() if tipos.get(r) == "Z"}
    # cargas GP entre trozos: estado interno que no va en vc/il (como la
    # historia de las líneas, viaja en `ics` con clave propia)
    dyn_qf = {r[len("__dyn_qf__"):]: tuple(float(x) for x in v)
              for r, v in ics.items() if r.startswith("__dyn_qf__")}
    dyn_qp = {r[len("__dyn_qp__"):]: tuple(float(x) for x in v)
              for r, v in ics.items() if r.startswith("__dyn_qp__")}
    from academic_core.domain.circuits.mna import rapido_uniones as U
    if metodo == "TR" and U.admite(sis):
        return _tramo_con_uniones(tramo, sis, ics, vc, il, hist, h, a, b, finura, reposo)
    try:
        if dyn_qf and "__x__" in ics and len(ics["__x__"]) == sis.n:
            inicio = (tuple(float(v) for v in ics["__x__"]),
                      dict(ics.get("__icap__", {})),
                      dict(ics.get("__vlv__", {})), hist, dyn_qf, dyn_qp or None)
        else:
            inicio = R.estado_inicial(sis, "estado" if ics else "dc", vc, il, float(a), hist)
            inicio = inicio + (hist, dyn_qf or None, dyn_qp or None)
        dur = b - a
        hh = min(h, dur)
        n = int(dur // hh)
        resto = dur - n * hh
        h_final = float(resto) if resto > hh * _SLIVER else None
        tr = R.transitorio(sis, float(hh), n, metodo, inicio, float(a), h_final)
    except R.SingularRapido as exc:
        raise InvarianteRota(f"transitorio rápido en [{a}, {b}] s: {exc}") from None
    tiempos = [hh * k for k in range(n + 1)] + ([dur] if h_final is not None else [])
    tiempos[-1] = dur
    # trayectorias en float: `integra` las envuelve en `_Perezoso` (Decimal al leer)
    nudos = {net: tr.nudo(net) for net in tramo.nets}
    corrientes = {ref.upper(): tr.corriente_l(ref) for ref, _k, _l in sis.bobs}
    x = tr.estados[-1]
    final = {}
    for ref, i1, i2, _c in sis.caps:
        final[ref.upper()] = Decimal(repr((x[i1] if i1 is not None else 0.0)
                                          - (x[i2] if i2 is not None else 0.0)))
    for ref, k, _l in sis.bobs:
        final[ref.upper()] = Decimal(repr(x[k]))
    final.update(tr.final[2])
    if len(tr.final) > 3 and tr.final[3]:
        for ref_q, vals_q in tr.final[3].items():
            final[f"__dyn_qf__{ref_q}"] = tuple(Decimal(repr(v)) for v in vals_q)
    if len(tr.final) > 4 and tr.final[4]:
        for ref_p, vals_p in tr.final[4].items():
            final[f"__dyn_qp__{ref_p}"] = tuple(Decimal(repr(v)) for v in vals_p)
        final["__x__"] = tuple(Decimal(repr(v)) for v in x[:sis.n])
        final["__icap__"] = dict(tr.final[0])
        final["__vlv__"] = dict(tr.final[1])
    return SimpleNamespace(status=TransientStatus.COMPLETED, times=tiempos,
                           node_trajectories=nudos, inductor_currents=corrientes,
                           diagnostics=(), estado_final=final)


def _tramo_con_uniones(tramo: Circuit, sis, ics: dict, vc: dict, il: dict, hist: dict, h: Decimal, a: Decimal,
                       b: Decimal, finura: float = 1.0, reposo: bool = False):
    """`_tramo_rapido` con carga en las uniones (`mna.rapido_uniones`): el estado de un trozo a otro son todas las
    incógnitas y las cargas, bajo la clave ``__uniones__``; nada se recalcula en un quiebro. `reposo`: también las uniones empiezan descargadas."""
    from types import SimpleNamespace

    from academic_core.domain.circuits.mna import rapido as R
    from academic_core.domain.circuits.mna import rapido_uniones as U
    from academic_core.domain.circuits.mna.transient import TransientStatus
    dur = b - a
    hh = min(h, dur)
    n = int(dur // hh)
    resto = dur - n * hh
    h_final = float(resto) if resto > hh * _SLIVER else None
    previo = ics.get("__uniones__")
    try:
        if previo is not None and len(previo[0]) == sis.n:
            inicio = (previo[0], {}, {}, hist, previo[1])
        else:
            inicio = R.estado_inicial(sis, "estado" if ics else "dc", vc, il, float(a), hist) + (hist, None)
        tr = U.integra(sis, float(hh), n, inicio, float(a), h_final, finura, reposo)
    except R.SingularRapido as exc:
        raise InvarianteRota(f"transitorio rápido en [{a}, {b}] s: {exc}") from None
    tiempos = [hh * k for k in range(n + 1)] + ([dur] if h_final is not None else [])
    tiempos[-1] = dur
    x = tr.estados[-1]
    final: dict = {ref.upper(): Decimal(repr((x[i1] if i1 is not None else 0.0) - (x[i2] if i2 is not None else 0.0)))
                   for ref, i1, i2, _c in sis.caps}
    final.update({ref.upper(): Decimal(repr(x[k])) for ref, k, _l in sis.bobs})
    final.update(tr.final[2])
    final["__uniones__"] = (tuple(x[:sis.n]), tr.final[3])
    return SimpleNamespace(status=TransientStatus.COMPLETED, times=tiempos,
                           node_trajectories={net: tr.nudo(net) for net in tramo.nets},
                           inductor_currents={ref.upper(): tr.corriente_l(ref) for ref, _k, _l in sis.bobs},
                           diagnostics=(), estado_final=final)


class _Perezoso(dict):
    """Trayectorias del motor rápido: listas de float que pasan a Decimal
    (`Decimal(repr(x))`, exacto respecto al float) la primera vez que se
    leen. Convertir los 50 nodos de 10⁴ pasos costaba más que integrarlos."""

    def _dec(self, k):
        v = dict.__getitem__(self, k)
        if v and not isinstance(v[0], Decimal):
            v = [Decimal(repr(x)) for x in v]
            dict.__setitem__(self, k, v)
        return v

    def __getitem__(self, k):
        return self._dec(k)

    def get(self, k, default=None):
        return self._dec(k) if k in self else default

    def items(self):
        return [(k, self._dec(k)) for k in self.keys()]

    def values(self):
        return [self._dec(k) for k in self.keys()]


#: la segunda corrida de un circuito con carga en las uniones no solo pide la mitad del paso: también esta
#: fracción de la tolerancia del paso interno (si no, las dos darían los mismos pasos y no se contrastarían)
FINURA_SEGUNDO = 0.2
#: por debajo de esto una traza es cero (al comparar con la tolerancia del pico)
PICO_MINIMO = Decimal("1e-12")


#: fracción del pico que tiene que cambiar una traza entre dos muestras para tratarla como un salto
SALTO = Decimal("0.2")


def compara(r1: dict, r2: dict, nudo: str, al_pico: bool = False) -> Decimal:
    """Peor diferencia (en unidades de la tolerancia) en los instantes comunes.

    `al_pico`: la tolerancia es 10⁻³ del pico de la traza en toda ella. La de siempre es relativa a cada
    instante y, donde una senoidal cruza por cero, exige 10⁻⁶ del pico: para una gráfica no hace falta.

    Con el integrador de paso propio (`uniones`) y `al_pico`, donde la segunda traza salta más de `SALTO` del pico entre
    dos muestras suyas vecinas se admite que el salto caiga hasta medio paso antes o después: el instante de una
    conmutación no se conoce mejor que lo que separa dos puntos de la gráfica, y a ese lado el valor es otro del todo."""
    d2 = dict(zip(r2["tiempos"], r2["nudos"][nudo]))
    vecinos = {}
    if al_pico and r1.get("uniones") and r2.get("uniones"):
        y2 = r2["nudos"][nudo]
        umbral = SALTO * max(abs(y) for y in y2)
        for i, t in enumerate(r2["tiempos"]):
            cerca = y2[max(0, i - 1):i + 2]
            if any(abs(p - q) > umbral for p, q in zip(cerca, cerca[1:])):
                vecinos[t] = (min(cerca), max(cerca))
    y1 = r1["nudos"][nudo]
    pico = max(abs(y) for y in y1)
    escala = max(Decimal(1), pico)
    peor = Decimal(0)
    comunes = 0
    for t, a in zip(r1["tiempos"], y1):
        b = d2.get(t)
        if b is None:
            continue
        comunes += 1
        tol = REL_SEGUNDO * max(pico, PICO_MINIMO) if al_pico else \
            REL_SEGUNDO * max(abs(a), abs(b)) + ABS_SEGUNDO * escala
        if t in vecinos:
            b = min(max(a, vecinos[t][0]), vecinos[t][1])
        peor = max(peor, abs(a - b) / tol)
    if comunes < 2:
        raise InvarianteRota("el segundo camino no comparte instantes con el primero")
    return peor


def localiza_cruce(circuito: Circuit, r: dict, nudo: str, nivel: Decimal,
                   sentido: str = "ambos") -> list:
    """Instantes en que `v(nodo)` cruza `nivel`, localizados por bisección del
    paso del integrador (§8.5: «localización exacta del instante»)."""
    from academic_core.domain.circuits.mna.transient import (
        TransientStatus, solve_transient,
    )
    if sentido not in ("sube", "baja", "ambos"):
        raise EntradaInvalida("sentido: sube, baja o ambos")
    ts, ys = r["tiempos"], r["nudos"][nudo]
    out = []
    for i in range(1, len(ts)):
        a, b = ys[i - 1] - nivel, ys[i] - nivel
        if a == 0:
            if i == 1 or (ys[i - 2] - nivel) * b < 0:
                out.append(ts[i - 1])
            continue
        if a * b >= 0:
            continue
        if (sentido == "sube" and b < a) or (sentido == "baja" and b > a):
            continue
        if r.get("uniones"):
            # la carga de las uniones en ts[i-1] no se guarda: en vez de repetir el paso, recta entre sus extremos
            out.append(ts[i - 1] + (ts[i] - ts[i - 1]) * a / (a - b))
            continue
        # estado al inicio del paso: tensiones de C y corrientes de L en ts[i-1]
        est = {}
        for c in circuito.components:
            t = c.type.upper()
            if t == "C":
                va = r["nudos"].get(c.pins["1"], [Decimal(0)] * len(ts))[i - 1]
                vb = r["nudos"].get(c.pins["2"], [Decimal(0)] * len(ts))[i - 1]
                est[c.ref.upper()] = va - vb
            elif t == "L":
                est[c.ref.upper()] = r["corrientes"][c.ref.upper()][i - 1]
        # el trozo que contiene el paso: sus fuentes afines con el límite izquierdo
        lim = r["limites"]
        k = max(j for j in range(len(lim) - 1) if lim[j] <= ts[i - 1])
        tramo = _con_ic(_fuentes_del_trozo(circuito, lim[k], lim[k + 1]), est,
                        f"{circuito.name}@cruce")
        lo, hi = Decimal(0), ts[i] - ts[i - 1]
        tol = hi * Decimal("1e-12")

        def v(tau):
            if tau == 0:
                return ys[i - 1]
            if r.get("motor") == "rapido":
                res = _tramo_rapido(_fuentes_del_trozo(circuito, lim[k], lim[k + 1]), est,
                                    r["metodo"], tau, ts[i - 1], ts[i - 1] + tau)
                return Decimal(repr(res.node_trajectories[nudo][-1]))
            res = solve_transient(tramo, _config(r["metodo"], tau, tau, False,
                                                 Decimal("1e-3"), Decimal("1e-12"),
                                                 ts[i - 1]))
            if res.status == TransientStatus.MAX_STEPS:
                _limite_del_motor(res, r["metodo"], "bisección del cruce", "")
            if res.status != TransientStatus.COMPLETED:
                raise InvarianteRota(f"cruce: el paso de bisección no se integra "
                                     f"({res.status.value})")
            return res.node_trajectories[nudo][-1]
        fa = a
        from academic_core.domain.circuits.circuits.sim_control import punto
        for _ in range(MAX_BISECCIONES):
            punto("TRAN: bisección del cruce")
            if hi - lo <= tol:
                break
            m = (lo + hi) / 2
            fm = v(m) - nivel
            if fm == 0:
                lo = hi = m
                break
            if (fm < 0) == (fa < 0):
                lo, fa = m, fm
            else:
                hi = m
        out.append(ts[i - 1] + (lo + hi) / 2)
    return out


# ------------------------------------------- régimen permanente (disparo) ----

#: periodicidad exigida al estado: |Φ(x) − x| ≤ TOL·máx(1, |x|) en cada componente
TOL_PERIODICO = Decimal("1e-9")
#: iteraciones de Newton del disparo
MAX_ITER_DISPARO = 12


def _es_multiplo(a: Decimal, b: Decimal) -> bool:
    """¿`a` es múltiplo entero de `b` (> 0), a 10⁻⁹ relativo?"""
    k = (a / b).to_integral_value()
    return k >= 1 and abs(a - k * b) <= abs(a) * Decimal("1e-9")


def comprueba_periodico(circuito: Circuit, periodo: Decimal) -> None:
    """`EntradaInvalida` si el circuito no tiene régimen permanente de periodo
    `periodo` (ver `regimen_periodico`)."""
    regimen_periodico(circuito, periodo)


def regimen_periodico(circuito: Circuit, periodo: Decimal) -> tuple:
    """(circuito del régimen, instante desde el que es periódico, notas).

    2026-12-02 (antes solo continua, `pulse`, `sine` sin retardo e
    interruptores; lo demás se rehusaba). Cada excitación, con el `periodo`:

    * **periódica desde t = 0**: continua; `sine` (este motor desplaza la fase
      con td, no la apaga) y `am` con frecuencias que caben un número entero de
      veces en el periodo; `sffm` igual con fc y fs;
    * **periódica desde un instante**: `pulse` (desde td, con su periodo
      divisor), un `pulse` sin periodo y un `step` (constantes tras el flanco),
      `pwl` con repetición r (desde r, con t_n − r divisor) o sin ella (constante
      tras su último punto), `dsine` sin amortiguar (desde td), interruptores
      (desde su retardo);
    * **constante en el límite** (t → ∞): `exp` (tiende a v1) y `dsine`
      amortiguado (tiende a vo): su régimen es el de su valor límite, y se
      sustituyen por una fuente continua con ese valor (se dice en `notas`).

    `ruido` no tiene régimen periódico (es aleatorio): se rehúsa. El instante
    devuelto es el primer múltiplo del periodo a partir del cual todo es
    periódico (el disparo integra [k·T, (k + 1)·T])."""
    from academic_core.domain.circuits.units import Quantity, parse_unit
    if periodo <= 0:
        raise EntradaInvalida("periodo > 0")
    t0 = Decimal(0)
    notas: list = []
    for c in circuito.components:
        sw = interruptor(c)
        if sw is not None:
            if not _es_multiplo(periodo, sw["periodo"]):
                raise EntradaInvalida(f"{c.ref}: el interruptor tiene periodo {sw['periodo']} s, "
                                      f"que no divide {periodo} s")
            # antes del retardo está abierto, como en su patrón salvo el último cierre
            # que «falta» antes de t = 0: coincide desde que ese cierre habría acabado
            t0 = max(t0, sw["retardo"] - sw["periodo"] + sw["ciclo"] * sw["periodo"])
    limites = {}
    for ref, spec in _ondas(circuito).items():
        tipo = spec["type"]

        def cabe(f, ref=ref, tipo=tipo):
            if not _es_multiplo(periodo * f, Decimal(1)):
                raise EntradaInvalida(f"{ref}: onda {tipo} con frecuencia {f} Hz, que no cabe "
                                      f"un número entero de veces en {periodo} s")
        if tipo == "dc":
            continue
        if tipo == "sine":
            cabe(spec["freq"])
        elif tipo == "am":
            cabe(spec["fc"])
            cabe(spec["fm"])
        elif tipo == "sffm":
            cabe(spec["fc"])
            cabe(spec["fs"])
        elif tipo == "pulse":
            if spec["period"] > 0:
                if not _es_multiplo(periodo, spec["period"]):
                    raise EntradaInvalida(f"{ref}: pulse de periodo {spec['period']} s, que no "
                                          f"divide {periodo} s")
                # antes de td vale v1, como su patrón salvo el último pulso que «falta»
                t0 = max(t0, spec["td"] - spec["period"] + spec["tr"] + spec["width"]
                         + spec["tf"])
            else:
                t0 = max(t0, spec["td"] + spec["tr"] + spec["width"] + spec["tf"])
        elif tipo == "step":
            t0 = max(t0, spec["t0"])
        elif tipo == "pwl":
            ultimo = spec["points"][-1][0]
            if spec.get("r") is None:
                t0 = max(t0, ultimo)
            else:
                if not _es_multiplo(periodo, ultimo - spec["r"]):
                    raise EntradaInvalida(f"{ref}: pwl que se repite cada {ultimo - spec['r']} "
                                          f"s, que no divide {periodo} s")
                t0 = max(t0, spec["r"])
        elif tipo == "dsine":
            if spec["theta"] == 0:
                cabe(spec["freq"])
                t0 = max(t0, spec["td"])
            else:
                limites[ref] = spec["vo"]
        elif tipo == "exp":
            limites[ref] = spec["v1"]
        else:
            raise EntradaInvalida(f"{ref}: onda {tipo} sin régimen periódico (es aleatoria); "
                                  "el régimen permanente no existe")
    out = circuito
    if limites:
        out = Circuit(f"{circuito.name}+limite")
        for c in circuito.components:
            if c.ref.upper() in limites:
                u = parse_unit("V" if c.type.upper() == "V" else "A")
                v = limites[c.ref.upper()]
                out.add(Component(c.ref, c.type, Quantity(v, u), dict(c.pins),
                                  {k: x for k, x in (c.parameters or {}).items() if k != "wave"},
                                  dict(c.metadata or {})))
                notas.append(f"{c.ref}: tiende a {v} (t → ∞); su régimen es el de ese valor")
            else:
                out.add(c)
    k = (t0 / periodo).to_integral_value(rounding="ROUND_CEILING")
    desde = k * periodo
    if desde > 0:
        notas.append(f"las excitaciones son periódicas desde {t0} s: el régimen se da en "
                     f"[{desde}, {desde + periodo}] s")
    return out, desde, notas


def _estado_de(circuito: Circuit, r: dict, refs: list) -> list:
    tipos = {c.ref.upper(): c for c in circuito.components}
    out = []
    for ref in refs:
        c = tipos[ref]
        if c.type.upper() == "L":
            out.append(Decimal(r["corrientes"][ref][-1]))
        else:
            def v(net):
                tray = r["nudos"].get(net)
                return Decimal(tray[-1]) if tray is not None else Decimal(0)
            out.append(v(c.pins["1"]) - v(c.pins["2"]))
    return out


def _resuelve(a: list, b: list) -> list:
    """Gauss con pivote parcial en Decimal (sistemas de unos pocos estados)."""
    n = len(b)
    m = [list(f) + [y] for f, y in zip(a, b)]
    for k in range(n):
        p = max(range(k, n), key=lambda i: abs(m[i][k]))
        if m[p][k] == 0:
            raise InvarianteRota("disparo: la matriz de Newton es singular (estado no "
                                 "determinado por la periodicidad)")
        m[k], m[p] = m[p], m[k]
        for i in range(k + 1, n):
            f = m[i][k] / m[k][k]
            for j in range(k, n + 1):
                m[i][j] -= f * m[k][j]
    x = [Decimal(0)] * n
    for i in reversed(range(n)):
        x[i] = (m[i][n] - sum(m[i][j] * x[j] for j in range(i + 1, n))) / m[i][i]
    return x


#: periodos desde reposo antes del primer Newton (semilla), y medios pasos
#: de amortiguación como mucho por iteración
CALIENTA_DISPARO = 3
MAX_MEDIOS_PASOS = 6


def _diagnostica_trapecio(tramo: Circuit, res, a, b, h, adaptativo, reltol, abstol) -> None:
    """2026-12-02: el Newton del trapecio de paso fijo diverge en un trozo. Con
    un diodo que se corta (convertidor en conducción discontinua) es la
    oscilación propia del trapecio, que no amortigua: la tensión de la bobina
    alterna de signo en cada paso hasta polarizar el diodo con cientos de
    voltios. Para no adivinarlo, el mismo trozo se integra con Euler hacia
    atrás (L-estable) y el mismo paso: si converge, el fallo es del método y se
    da como **AC-SIM-006** con sus arreglos (Gear con un paso 4 veces menor
    primero, que es lo que pide un convertidor; BE con uno 10 veces menor; el
    paso 10 veces menor). Si BE tampoco converge, no se dice nada: sigue el
    error genérico del llamante."""
    from academic_core.domain.circuits.mna.transient import TransientStatus, solve_transient
    be = solve_transient(tramo, _config("BE", b - a, h, adaptativo, reltol, abstol, a))
    if be.status != TransientStatus.COMPLETED:
        return
    raise SimulacionOscilacion(
        f"oscilación numérica del trapecio en el trozo [{a}, {b}] s: el Newton de TR "
        f"diverge ({'; '.join(res.diagnostics[-1:])}) y el mismo trozo con Euler hacia "
        "atrás y el mismo paso converge. Es lo que hace el trapecio cuando un diodo se "
        "corta (conducción discontinua): no amortigua y la bobina alterna de signo. Qué "
        "hacer: Gear (BDF2) o BE con un paso menor (§8.14)",
        arreglos=[{"metodo": "BDF2", "h": str(h / 4)}, {"metodo": "BE", "h": str(h / 10)},
                  {"h": str(h / 10)}])


def _plantillas_lineas(circuito: Circuit, h: Decimal) -> dict:
    """§8.13: por línea, los instantes **relativos al final del periodo** en que
    el disparo guarda su historia: de −(TD + h) a 0 cada h (lo que Branin lee
    en el periodo siguiente: t − TD con t en (0, T], más un punto antes)."""
    out = {}
    for c in circuito.components:
        if c.type.upper() == "Z":
            td = c.parameters["TD"].to_base()
            n = int((td / h).to_integral_value(rounding="ROUND_CEILING")) + 1
            out[c.ref.upper()] = tuple(-h * k for k in range(n, -1, -1))
    return out


def _vector(estado: dict, refs: list, plantillas: dict, t_fin) -> list:
    """El estado del disparo como vector: C/L y, por línea, (v1, i1, v2, i2) en
    los instantes de su plantilla (interpolando la historia del motor; todo en
    Decimal: la del motor rápido es de float, exacta al pasar a Decimal)."""
    from academic_core.domain.circuits.mna.rapido import _historia_en
    x = [Decimal(str(estado.get(r, 0))) for r in refs]
    t_fin = _a_decimal(t_fin)
    for ref, rel in plantillas.items():
        hist = estado.get(ref)
        if hist is not None:
            hist = tuple(tuple(_a_decimal(v) for v in col) for col in hist)
        for t in rel:
            vals = _historia_en(hist, t_fin + t) if hist is not None else (Decimal(0),) * 4
            x.extend(vals)
    return x


def _desde_vector(x: list, refs: list, plantillas: dict, desde: Decimal = Decimal(0)) -> dict:
    """Inverso de `_vector` con el periodo empezando en `desde`: la historia de
    cada línea con sus instantes (los de la plantilla, antes de `desde`) y sus
    cuatro columnas."""
    est = dict(zip(refs, x[:len(refs)]))
    k = len(refs)
    for ref, rel in plantillas.items():
        cols = [[], [], [], []]
        for _t in rel:
            for j in range(4):
                cols[j].append(x[k])
                k += 1
        est[ref] = (tuple(desde + t for t in rel), *map(tuple, cols))
    return est


def estacionario(circuito: Circuit, periodo: Decimal, *, metodo: str = "TR",
                 h: Decimal | None = None, motor: str = "exacto",
                 max_iter: int = MAX_ITER_DISPARO, semilla: dict | None = None,
                 calienta: int = CALIENTA_DISPARO, celdas: int | None = None) -> dict:
    """Régimen permanente periódico por **disparo** (shooting): el estado x
    (tensión de cada C, corriente de cada L) tal que integrar un periodo
    desde x vuelve a x. Newton sobre g(x) = Φ(x) − x con el jacobiano de Φ
    por diferencias (un periodo más por estado); cada Φ es `integra` con
    `inicio="reposo"` y `ic = x` (los mismos trozos que el TRAN). La semilla es
    `semilla` o, si no se da, `calienta` periodos desde reposo; el paso de
    Newton se amortigua (medio paso si Φ falla o el residuo no baja, hasta
    `MAX_MEDIOS_PASOS`). Falla cerrado (`InvarianteRota`) si no llega a
    `TOL_PERIODICO` en `max_iter`.

    **Líneas ideales** (2026-12-02): su estado es la historia de las ondas en
    el último TD; el disparo la guarda en una rejilla fija de paso h (de
    −(TD + h) a 0 respecto del final del periodo) y la añade a x, cuatro
    valores (v1, i1, v2, i2) por instante. Con los dos motores (el exacto
    también con cargas no lineales); con un circuito lineal Φ es afín y Newton
    acaba en una o dos iteraciones. Si TD no es múltiplo de h, la historia
    entre puntos se interpola (como hace el propio motor) y TR contra TR/2 acota
    ese error."""
    from academic_core.domain.circuits.circuits.lineas import (
        celdas_auto, con_distorsion, en_celdas,
    )
    from academic_core.domain.circuits.circuits.sim_control import punto
    circuito, desde, notas = regimen_periodico(circuito, periodo)
    circuito_regimen = circuito          # el que se entrega (sin partir en tramos)
    hh = periodo / 400 if h is None else h
    n_celdas = None
    if con_distorsion(circuito):
        # las celdas de las líneas con distorsión son estado del disparo
        n_celdas = celdas if celdas is not None else celdas_auto(circuito, hh)
        circuito = en_celdas(circuito, n_celdas)[0]
    refs = sorted(c.ref.upper() for c in circuito.components if c.type.upper() in ("C", "L"))
    plantillas = _plantillas_lineas(circuito, hh)
    if not refs and not plantillas:
        raise EntradaInvalida("régimen permanente: sin C ni L no hay estado (es resistivo)")
    kw = dict(tstop=periodo, metodo=metodo, h=h, inicio="reposo", motor=motor, desde=desde)
    evaluaciones = [0]
    t_fin = desde + periodo

    def phi(x):
        punto("TRAN: disparo", evaluaciones[0])
        evaluaciones[0] += 1
        r = integra(circuito, ic=_desde_vector(x, refs, plantillas, desde), **kw)
        if not plantillas:
            return _estado_de(circuito, r, refs)
        return _vector(r["estado_final"], refs, plantillas, t_fin)
    n_lineas = sum(4 * len(rel) for rel in plantillas.values())
    x = [Decimal(str((semilla or {}).get(r, 0))) for r in refs] + [Decimal(0)] * n_lineas
    if semilla is None:
        for _ in range(calienta):
            x = phi(x)

    def residuo(x, fx):
        g = [a - b for a, b in zip(fx, x)]
        return g, max(abs(gi) / max(Decimal(1), abs(xi)) for gi, xi in zip(g, x))
    historia = []
    fx = phi(x)
    dim = len(x)
    for it in range(max_iter):
        g, peor = residuo(x, fx)
        historia.append(peor)
        if peor <= TOL_PERIODICO:
            est = _desde_vector(x, refs, plantillas, desde)
            return {"estado": {r: est[r] for r in refs},
                    "lineas": {r: est[r] for r in plantillas},
                    "iteraciones": it, "residuo": peor, "celdas": n_celdas,
                    "plantillas": plantillas, "historia": historia, "desde": desde,
                    "circuito": circuito_regimen, "notas": notas, "evaluaciones": evaluaciones[0], "dimension": dim}
        jac = []
        for j in range(dim):
            d = Decimal("1e-6") * max(Decimal(1), abs(x[j]))
            xp = list(x)
            xp[j] += d
            fj = phi(xp)
            jac.append([(a - b) / d for a, b in zip(fj, fx)])
        # (J − I)·Δ = −g, con J[i][j] = ∂Φi/∂xj (jac está por columnas)
        a = [[jac[j][i] - (1 if i == j else 0) for j in range(dim)]
             for i in range(dim)]
        dx = _resuelve(a, [-gi for gi in g])
        paso = Decimal(1)
        for _ in range(MAX_MEDIOS_PASOS + 1):
            xn = [xi + paso * di for xi, di in zip(x, dx)]
            try:
                fn = phi(xn)
            except InvarianteRota:
                paso /= 2
                continue
            if residuo(xn, fn)[1] < peor or paso < Decimal(1) / 2 ** MAX_MEDIOS_PASOS:
                break
            paso /= 2
        else:
            raise InvarianteRota(f"disparo: el paso de Newton no se puede integrar ni "
                                 f"partido {MAX_MEDIOS_PASOS} veces (iteración {it})")
        x, fx = xn, fn
    raise InvarianteRota(f"disparo sin converger en {max_iter} iteraciones: residuos de "
                         f"periodicidad {[f'{r:.3g}' for r in historia]} (exigido "
                         f"{TOL_PERIODICO}). Qué hacer: más iteraciones, otro paso o una "
                         "semilla cercana")


def corre_tran(circuito: Circuit, params: dict, traza: Traza) -> tuple:
    """El análisis TRAN de `corre`: devuelve (tiempos, valores, medidas extra,
    descripción del segundo camino)."""
    nudo = params.get("mira", "out")
    if isinstance(nudo, (list, tuple)):
        nudo = nudo[0]
    tstop = Decimal(str(params.get("tstop", "0.01")))
    metodo = str(params.get("metodo", "TR")).upper()
    adapt = params.get("paso", "fijo") == "adaptativo"
    if params.get("paso", "fijo") not in ("fijo", "adaptativo"):
        raise EntradaInvalida("paso: fijo o adaptativo")
    h = Decimal(str(params["h"])) if "h" in params else None
    reltol = Decimal(str(params.get("reltol", "1e-3")))
    abstol = Decimal(str(params.get("abstol", "1e-12")))
    inicio = params.get("inicio", "reposo")
    ic = params.get("ic", {})
    if inicio == "reposo":
        traza.anade("ASSUME", "TRAN", "condición inicial de reposo",
                    motivo="sin ic pedidas: escalón desde cero" if not ic
                    else f"reposo salvo las ic pedidas ({sorted(ic)})")
    else:
        traza.anade("ASSUME", "TRAN", "condición inicial: punto de trabajo previo",
                    motivo="C abiertos y L en corto en t = 0⁻ (§8.5 a)"
                    + (f"; ic pedidas en {sorted(ic)} (UIC)" if ic else ""))
    motor, motivo = elige_motor(circuito, params.get("motor", "auto"), transitorio=metodo == "TR",
                                rapido_posible=not adapt and metodo in ("BE", "TR"))
    traza.anade("ASSUME", "TRAN", f"motor {motor}", motivo=motivo)
    pss = None
    if params.get("estacionario") is not None:
        # régimen permanente (§8.13): el estado periódico por disparo, y el
        # transitorio sellado es un periodo desde ese estado
        if adapt or inicio != "reposo" or ic:
            raise EntradaInvalida("régimen permanente: paso fijo y sin inicio ni ic propios "
                                  "(el estado inicial lo busca el disparo)")
        tstop = Decimal(str(params["estacionario"]))
        # ``semilla_disparo``: estado de partida (el punto de trabajo, p. ej.); sin él, unos periodos desde reposo
        pss = estacionario(circuito, tstop, metodo=metodo, h=h, motor=motor, semilla=params.get("semilla_disparo"),
                           max_iter=int(params.get("max_iter_disparo", MAX_ITER_DISPARO)))
        ic = {k: str(v) for k, v in pss["estado"].items()}
        ic.update(pss["lineas"])
        for nota in pss["notas"]:
            traza.anade("ASSUME", "TRAN", nota,
                        motivo="régimen permanente: lo que queda cuando t → ∞")
        circuito = pss["circuito"]       # con las fuentes que tienden a un valor, en él
        desde = pss["desde"]
        traza.anade("SOLVE", "TRAN", f"régimen permanente de periodo {tstop} s por disparo",
                    despues=f"{pss['iteraciones']} iteraciones de Newton, "
                            f"{pss['evaluaciones']} periodos integrados; residuo "
                            f"{pss['residuo']:.3g}",
                    motivo="Newton sobre Φ(x) − x = 0 (Φ: un periodo desde el estado x)")
    else:
        desde = Decimal(0)
    kw = dict(tstop=tstop, metodo=metodo, adaptativo=adapt, inicio=inicio, ic=ic,
              reltol=reltol, abstol=abstol, motor=motor, desde=desde)
    r1 = integra(circuito, h=h, **kw)
    if nudo not in r1["nudos"]:
        raise EntradaInvalida(f"sin trayectoria de {nudo}")
    q = [t for t in r1["limites"][1:-1] if t in set(quiebros(circuito, tstop, desde))]
    traza.anade("SOLVE", "TRAN", f"{metodo} {'adaptativo' if adapt else 'paso fijo'} "
                f"hasta {tstop} s",
                despues=f"{len(r1['tiempos'])} instantes; {len(r1['limites']) - 1} trozos",
                motivo=f"quiebros de las fuentes pisados: {q}" if q
                else "sin quiebros de fuente en el intervalo")
    kw["celdas"] = r1["celdas"]          # el mismo modelo en celdas que r1 (o ninguno)
    if adapt:
        r2 = integra(circuito, h=h, **{**kw, "reltol": reltol / 10, "abstol": abstol / 10})
        segundo = f"{metodo} adaptativo con tolerancias /10"
    else:
        r2 = integra(circuito, h=r1["h"] / 2, finura=FINURA_SEGUNDO, **kw)
        segundo = f"{metodo} contra {metodo}/2" if metodo != "TR" else "TR contra TR/2"
    al_pico = params.get("tolerancia", "instante") == "pico"
    peor = compara(r1, r2, nudo, al_pico)
    for otro in params.get("sondas", ()):              # varias trazas a la vez: la peor manda
        if otro not in r1["nudos"]:
            raise EntradaInvalida(f"sin trayectoria de {otro}")
        peor = max(peor, compara(r1, r2, otro, al_pico))
    if r1["celdas"]:
        # líneas con distorsión partidas en N celdas: otro camino con 2N (su
        # régimen permanente propio si lo hay), que mide el error de la partición
        n2 = 2 * r1["celdas"]
        kw3 = {**kw, "celdas": n2}
        if pss is not None:
            pss3 = estacionario(circuito, tstop, metodo=metodo, h=h, motor=motor, celdas=n2,
                                max_iter=int(params.get("max_iter_disparo", MAX_ITER_DISPARO)))
            kw3["ic"] = {**{k: str(v) for k, v in pss3["estado"].items()}, **pss3["lineas"]}
        r3 = integra(circuito, h=h, **kw3)
        peor_celdas = compara(r1, r3, nudo)
        if peor_celdas > 1:
            exc = InvarianteRota(
                f"líneas con distorsión en {r1['celdas']} tramos contra {n2}: difieren "
                f"{peor_celdas:.3g} veces la tolerancia. Qué hacer: un paso menor")
            exc.arreglos = ({"h": str(h / 4 if h is not None else tstop / 1600)},)
            raise exc
        traza.anade("VERIFY", "TRAN", f"líneas con distorsión: {r1['celdas']} tramos contra "
                    f"{n2}", despues=f"peor diferencia = {peor_celdas:.3g} × tolerancia",
                    motivo="las pérdidas concentradas entre tramos sin pérdidas convergen a "
                           "la línea distribuida")
    racha = oscilacion_numerica(r1["nudos"][nudo]) if metodo == "TR" else 0
    arreglo_osc = [{"metodo": "BE"}, {"metodo": "BDF2"}, {"h": str(r1["h"] / 10)}]
    if peor > 1:
        if racha >= RACHA_OSCILACION:
            raise SimulacionOscilacion(
                f"oscilación numérica del trapecio en {nudo}: {racha} alternancias "
                f"seguidas y {segundo} difieren {peor:.3g} veces la tolerancia. Qué "
                "hacer: Euler hacia atrás (BE) o Gear (BDF2), o un paso menor (§8.14)",
                arreglos=arreglo_osc)
        raise InvarianteRota(f"{segundo}: difieren {peor} veces la tolerancia "
                             + ("(10⁻³ del pico)" if al_pico else "(10⁻³ relativo + 10⁻⁶·máx(1, pico))"))
    traza.anade("VERIFY", "TRAN", segundo,
                despues=f"peor diferencia = {peor:.3g} × tolerancia",
                motivo="el refinamiento confirma la convergencia")
    extra = {"quiebros": q, "trozos": len(r1["limites"]) - 1, "motor": motor}
    if r1["saltos"]:
        extra["saltos"] = r1["saltos"]
        traza.anade("ASSUME", "TRAN", f"cambian de golpe en t = 0: {', '.join(sorted(r1['saltos']))}",
                    motivo="condensadores en bucle con fuentes o bobinas en serie: se conserva la carga o el flujo de cada grupo")
    if r1["celdas"]:
        extra["celdas_lineas"] = r1["celdas"]
    if pss is not None:
        # el periodo sellado vuelve a su estado (otra corrida que las del disparo)
        refs = sorted(pss["estado"])
        # el estado al final de la corrida entregada (`estado_final`: también las
        # celdas de las líneas con distorsión y la historia de las demás líneas)
        plantillas = pss["plantillas"]      # las de las líneas del disparo (y tramos)
        x0 = _vector({**pss["estado"], **pss["lineas"]}, refs, plantillas, desde)
        x1 = _vector(r1["estado_final"], refs, plantillas, desde + tstop)
        cierre = max(abs(a - b) / max(Decimal(1), abs(a)) for a, b in zip(x0, x1))
        if cierre > TOL_PERIODICO * 10:
            raise InvarianteRota(f"régimen permanente: el periodo sellado no cierra "
                                 f"(diferencia relativa {cierre:.3g})")
        traza.anade("VERIFY", "TRAN", "el periodo sellado vuelve a su estado inicial",
                    despues=f"diferencia relativa {cierre:.3g} ≤ {TOL_PERIODICO * 10}",
                    motivo="periodicidad comprobada en la corrida que se entrega")
        extra["estacionario"] = {"periodo": tstop, "estado": dict(pss["estado"]),
                                 "iteraciones": pss["iteraciones"], "residuo": pss["residuo"],
                                 "cierre": cierre, "dimension": pss["dimension"],
                                 "lineas": sorted(pss["lineas"])}
    if racha >= RACHA_OSCILACION:
        extra["avisos"] = [{"codigo": "AC-SIM-006", "racha": racha,
                            "mensaje": f"el trapecio zigzaguea en {nudo} ({racha} "
                                       "alternancias seguidas) aunque TR/2 coincide: "
                                       "revisar con BE o Gear",
                            "arreglos": arreglo_osc}]
        traza.anade("VERIFY", "TRAN", "aviso AC-SIM-006: oscilación numérica",
                    despues=f"{racha} alternancias seguidas",
                    motivo="el trapecio no amortigua los modos rápidos (§8.14)")
    for k, cr in enumerate(params.get("cruces", ())):
        nivel = Decimal(str(cr["nivel"]))
        ins = localiza_cruce(circuito, r1, cr.get("nodo", nudo), nivel,
                             cr.get("sentido", "ambos"))
        extra[f"cruce_{k}"] = ins
        traza.anade("SOLVE", "TRAN", f"cruce de {nivel} en {cr.get('nodo', nudo)}",
                    despues=str(ins), motivo="bisección del paso del integrador")
    return r1["tiempos"], r1["nudos"][nudo], extra, segundo, r1


#: tope de filas de una excitación CSV
MAX_FILAS_CSV = 100_000


def onda_csv(texto: str, magnitud: str = "V", max_filas: int = MAX_FILAS_CSV) -> dict:
    """§8.5 «CSV»: una excitación leída de un texto `t, valor` como onda PWL.

    Filas `t,v` (coma), `t;v` (punto y coma, admite coma decimal) o separadas
    por espacios/tabuladores; se saltan las vacías y las que empiezan por `#`;
    la primera fila puede ser una cabecera (si no son números). Tiempos en
    segundos, ≥ 0 y estrictamente crecientes; valores en V o A (`magnitud`).
    Se rehúsa (con la fila) lo que no cumpla: nunca se reordena ni se rellena.
    Devuelve `{"type": "pwl", "points": ...}` para el parámetro `wave`."""
    from decimal import InvalidOperation

    from academic_core.domain.circuits.units import Quantity, parse_unit
    if magnitud not in ("V", "A"):
        raise EntradaInvalida("CSV: magnitud V o A")
    unidad = parse_unit(magnitud)
    filas = [(i + 1, ln.strip()) for i, ln in enumerate(str(texto).splitlines())]
    filas = [(n, ln) for n, ln in filas if ln and not ln.startswith("#")]
    if not filas:
        raise EntradaInvalida("CSV vacío")
    sep = ";" if ";" in filas[0][1] else ("," if "," in filas[0][1] else None)
    puntos, previo = [], None
    for k, (n, ln) in enumerate(filas):
        campos = [c.strip() for c in (ln.split(sep) if sep else ln.split())]
        if sep == ";":
            campos = [c.replace(",", ".") for c in campos]
        try:
            if len(campos) != 2:
                raise InvalidOperation
            t, v = Decimal(campos[0]), Decimal(campos[1])
            if not (t.is_finite() and v.is_finite()):
                raise InvalidOperation
        except InvalidOperation:
            if k == 0:
                continue                      # cabecera
            raise EntradaInvalida(f"CSV fila {n}: se esperaba «t{sep or ' '}valor» "
                                  f"numérico, hay {ln!r}") from None
        if t < 0 or (previo is not None and t <= previo):
            raise EntradaInvalida(f"CSV fila {n}: el tiempo {t} no es ≥ 0 y creciente")
        puntos.append((t, Quantity(v, unidad)))
        previo = t
        if len(puntos) > max_filas:
            raise EntradaInvalida(f"CSV: más de {max_filas} filas")
    if not puntos:
        raise EntradaInvalida("CSV sin filas de datos")
    return {"type": "pwl", "points": tuple(puntos)}


def _uniones_en_el_rapido(circuito: Circuit) -> bool:
    """¿Lo integra `mna.rapido_uniones` (transistores, o carga en alguna unión)? Si no lo ensambla, que hable el exacto."""
    from academic_core.domain.circuits.mna import rapido as R
    from academic_core.domain.circuits.mna import rapido_uniones as U
    if not any(c.type.upper() in ("D", "Q", "M", "J") for c in circuito.components):
        return False
    try:
        return U.admite(R.ensambla(circuito))
    except (R.NoSoportado, ValueError, ArithmeticError):
        return False


def elige_motor(circuito: Circuit, pedido: str, rapido_posible: bool = True, *,
                transitorio: bool = False) -> tuple:
    """(motor, motivo) para `corre`: "exacto", "rapido" o "auto" (§8.15).

    "auto" escoge el rápido si `mna.rapido.conviene` (≥ `UMBRAL_NUDOS` nodos y
    lineal) y el análisis pedido lo admite, y en transitorio también si hay carga
    en las uniones de algún dispositivo (`mna.rapido_uniones`); si se pide "rapido" y no cabe, se
    rehúsa (no se cambia de motor en silencio).

    Líneas `Z` (§8.13): desde el 2026-12-02 las tienen los dos motores (el
    exacto: ABCD en alterna y Branin en transitorio, también con pérdidas y con
    no lineales). "auto" sigue escogiendo el rápido si puede (lineal, línea sin
    pérdidas en transitorio, BE/TR de paso fijo) y, si no, el exacto."""
    from academic_core.domain.circuits.mna import rapido as R
    if pedido not in ("auto", "exacto", "rapido"):
        raise EntradaInvalida(f"motor {pedido!r}: auto, exacto o rapido")
    lineas = sorted(c.ref for c in circuito.components if c.type.upper() == "Z")
    if lineas:
        if pedido == "exacto":
            return "exacto", f"pedido: motor exacto (líneas {lineas})"
        no = None
        if not rapido_posible:
            no = "el análisis pedido no lo admite (TRAN: BE o TR de paso fijo)"
        else:
            try:
                # (en transitorio las líneas con distorsión se parten en celdas antes
                # de llegar al motor, y las sin distorsión van por Branin atenuado)
                R.ensambla(circuito)
            except R.NoSoportado as exc:
                no = str(exc)
        if pedido == "rapido":
            if no is not None:
                raise EntradaInvalida(f"motor rápido: {no}")
            return "rapido", f"pedido: motor rápido (líneas {lineas})"
        if no is None:
            return "rapido", f"líneas {lineas}: motor rápido (Branin / ABCD en coma flotante)"
        return "exacto", f"líneas {lineas}: motor exacto ({no} en el rápido)"
    if pedido == "exacto":
        return "exacto", "pedido: motor exacto"
    if pedido == "rapido":
        if not rapido_posible:
            raise EntradaInvalida("el motor rápido no hace este análisis con estas "
                                  "opciones (TRAN: BE o TR de paso fijo)")
        try:
            R.ensambla(circuito)
        except R.NoSoportado as exc:
            raise EntradaInvalida(f"motor rápido: {exc}") from None
        return "rapido", "pedido: motor rápido (coma flotante, LU dispersa)"
    if transitorio and rapido_posible and _uniones_en_el_rapido(circuito):
        return "rapido", ("transistores, o diodos con carga en la unión: el motor rápido adapta el paso por dentro "
                          "a tiempos mucho menores que el pedido")
    ok, motivo = R.conviene(circuito)
    if ok and not rapido_posible:
        return "exacto", f"{motivo}, pero el análisis pedido no lo admite: motor exacto"
    return ("rapido" if ok else "exacto"), motivo


__all__ = ["METODOS", "INICIOS", "quiebros", "integra", "estacionario", "comprueba_periodico", "compara", "localiza_cruce",
           "corre_tran", "elige_motor", "onda_csv", "oscilacion_numerica",
           "SimulacionPasoMinimo", "SimulacionOscilacion", "RACHA_OSCILACION"]


def _limite_del_motor(res, metodo, a, b) -> None:
    """CI-16 E11: el tope de pasos o de memoria del motor exacto, dicho como límite (AC-LIM-001)
    en español con su número, en vez de un fallo interno con el diagnóstico en inglés."""
    from academic_core.domain.circuits.circuits.limites_texto import texto_de_limite
    from academic_core.errors import limite_superado
    texto = texto_de_limite(res.diagnostics)
    if texto is None:
        return
    detalle = texto.removeprefix("Se alcanzó un límite: ").rstrip(".")
    donde = f"el trozo [{a}, {b}] s" if b != "" else str(a)
    raise limite_superado(InvarianteRota(f"transitorio {metodo} en {donde}: {detalle}"), detalle)
