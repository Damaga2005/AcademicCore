# SPDX-License-Identifier: MIT
"""DL-5: motor ampliado, al lado del certificado (F8-Q no se toca).

Simulación dirigida por eventos con cinco valores (``valores.py``), retardos por puerta y
varios conductores por red (resolución IEEE 1164). Tiempo en ``Decimal`` exacto (sin float).

Modelo (declarado):

- **Conductores.** Cada puerta, buffer de tres estados, constante o estímulo es un
  conductor de una red; una red puede tener varios y su valor es ``resolver`` de todos.
  Una red sin conductores vale ``Z``. Una puerta de **drenador abierto** (``od``) solo tira
  a ``0``: donde daría ``1`` deja ``Z``. Una red con **pull-up** vale ``1`` cuando nadie la
  fija (IEEE 1164: ``resolved`` con ``H`` débil y lectura ``to_X01``; aquí sin valores
  débiles, solo esa regla).
- **Retardos.** Cada puerta tiene ``tplh`` (hacia ``1``) y ``tphl`` (hacia ``0``); hacia
  ``X``, ``U`` o ``Z`` usa el menor de los dos (el cambio a desconocido se ve cuanto antes).
  Retardo 0 = ciclos delta en el mismo instante.
- **Inercial** (por defecto): cada conductor guarda como mucho un cambio pendiente. Al
  reevaluar, si el valor nuevo es el pendiente, se mantiene (no se retrasa); si es otro, se
  anula el pendiente y, si difiere del valor actual del conductor, se programa. Un impulso
  de entrada más corto que el retardo no llega a la salida.
- **Transporte**: cada reevaluación programa su cambio; se anulan los pendientes del mismo
  conductor programados en ese instante o después (semántica ``transport`` de VHDL). Pasan
  todos los impulsos. Si la puerta se reevalúa en el mismo ciclo delta (varias entradas que
  cambian a la vez), antes se retira lo que programó en ese ciclo: como en VHDL, los cambios
  simultáneos se ven juntos y el resultado no depende del orden de la cola.
- **Ventana tcd/tpd** (6.004): la salida es una función de la historia de las entradas
  (``_salida_ventana``): válida cuando las entradas que la fijan (todas, si no es laxa) llevan
  estables y válidas al menos tpd; si no, ``X`` desde tcd después del cambio.
- **Arranque**: en t = 0 se aplican los valores iniciales de las redes (``U`` si no se dan),
  se evalúan todas las puertas en orden de id y se programan los estímulos.
- **Orden canónico**: ``(tiempo, secuencia)``; la secuencia la asigna solo ``_programar``.
  Lo que madura en el ciclo delta en proceso está comprometido: ninguna reevaluación lo anula
  aunque la cola aún no lo haya sacado (como en VHDL, un ciclo delta se aplica entero).
- **Retardo por suceso** (opcional, para pruebas de robustez): ``Simulador(...,
  retardo_de=f)`` llama a ``f(puerta, nuevo, nominal)`` en cada cambio que programa una
  puerta inercial o de transporte o un biestable y usa el ``Decimal`` ≥ 0 que devuelva en vez
  del retardo nominal (``nominal`` es ``tplh``/``tphl`` según ``nuevo``). Así cada suceso puede
  tener su propio retardo dentro de un rango; sin ``retardo_de``, el modelo de siempre.
- **Topes**: ``MAX_EVENTOS`` en total y ``MAX_DELTA`` en un mismo instante (bucle de
  retardo cero → ``DomainError`` ``INVALID_CYCLE``), así que ``ejecutar`` siempre termina.

La traza ``digital-trace/2`` guarda, por red, el valor inicial y los cambios (instante,
valor), incluidos los de ancho cero en ciclos delta; ``digest`` es el SHA-256 de su JSON
canónico.
"""

from __future__ import annotations

import hashlib
import heapq
import itertools
import json
import re
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import pairwise

from academic_core.domain.digital import json_seguro
from academic_core.domain.digital.digital2 import valores as V
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle as _con_detalle
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.d2.motor.tiene_ser_exacto_decimal": "{que} tiene que ser exacto (Decimal, entero o texto), no {t}",
    "dd.d2.motor.no_numero": "{que} «{t}» no es un número",
    "dd.d2.motor.tiene_ser_finito_0": "{que} tiene que ser finito y ≥ 0 (es {d})",
    "dd.d2.motor.no_identificador_valido": "{que} «{x}» no es un identificador válido",
    "dd.d2.motor.tipo_desconocido": "tipo «{tipo}» desconocido",
    "dd.d2.motor.flanco_asc_desc": "{id}: flanco «{flanco}» (asc o desc)",
    "dd.d2.motor.biestable_solo_admite_modelo": "{id}: un biestable solo admite el modelo inercial",
    "dd.d2.motor.flanco_asincronas_son_solo": "{id}: flanco y asíncronas son solo de biestables",
    "dd.d2.motor.buffer_tres_estados_lleva": "{id}: un buffer de tres estados lleva (dato, habilitación)",
    "dd.d2.motor.modelo_retardo": "modelo de retardo «{modelo}» ({v})",
    "dd.d2.motor.modelo_ventana_necesita_tcd": "{id}: el modelo «ventana» necesita tcd",
    "dd.d2.motor.tcd_no_puede_superar": "{id}: tcd ({tcd}) no puede superar tpd ({tpd})",
    "dd.d2.motor.tcd_laxa_solo_valen": "{id}: tcd y laxa solo valen con el modelo «ventana»",
    "dd.d2.motor.drenador_abierto_puertas_no": "{id}: el drenador abierto es para puertas, no para {tipo}",
    "dd.d2.motor.biestable_tiene_estado_lo": "{id}: un biestable tiene estado; lo evalúa el simulador",
    "dd.d2.motor.instantes_tienen_ser_estrictamente": "{id}: los instantes tienen que ser estrictamente crecientes",
    "dd.d2.motor.red_no_existe": "la red {rid} no existe",
    "dd.d2.motor.red_ya_existe": "la red {rid} ya existe",
    "dd.d2.motor.circuito_admite_redes": "el circuito admite {max_redes} redes",
    "dd.d2.motor.id_ya_existe": "el id {cid} ya existe",
    "dd.d2.motor.red_no_existe_2": "{id}: la red {r} no existe",
    "dd.d2.motor.red_no_existe_3": "{id}: la red {red} no existe",
    "dd.d2.motor.esperaba": "se esperaba {schema_traza}",
    "dd.d2.motor.traza_no_valida": "traza no válida: {exc}",
    "dd.d2.motor.retardo_tiene_dar_decimal": "{id}: retardo_de tiene que dar un Decimal finito ≥ 0, no {d}",
    "dd.d2.motor.mas_eventos": "más de {max_eventos} eventos",
    "dd.d2.motor.mas_eventos_t_bucle": "más de {max_delta} eventos en t = {t} (bucle de retardo cero por {cond})",
    "dd.d2.motor.json_circuito_no_valido": "JSON de circuito no válido: {exc}",
    "dd.d2.motor.esperaba_2": "se esperaba {schema_circuito}",
    "dd.d2.motor.circuito_incompleto": "circuito {schema_circuito} incompleto: {exc}",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.d2.motor.b2.lleva_entradas_datos_clk": "{id}: un {tipo} lleva {n} entradas (datos, CLK",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.d2.motor.a.tiempo": "el tiempo",
    "dd.d2.motor.a.puerta": "la puerta",
    "dd.d2.motor.a.red": "la red",
    "dd.d2.motor.a.estimulo": "el estímulo",
}
registrar(TEXTOS)

SCHEMA_TRAZA = "digital-trace/2"
#: Redes del motor ampliado (DL-5). 8 192 desde DL-13 c10 (antes 4 096): un diseño del
#: editor con su máximo de 5 000 elementos se simula con retardos (0,74 s medido).
MAX_REDES = 8192
MAX_EVENTOS = 1_000_000
MAX_DELTA = 100_000
MODELOS = ("inercial", "transporte", "ventana")

_ID = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}\Z")


def _bad(msg: str) -> ValidationError:
    return _con_detalle(ValidationError(msg), msg)


def _dom(razon: str, msg: str) -> DomainError:
    return DomainError(f"{razon}: {msg}", code="AC-DOM-001")


def tiempo(t, que: str = _m("dd.d2.motor.a.tiempo")) -> Decimal:
    """Tiempo exacto ≥ 0: ``Decimal``, entero o texto decimal (nunca float)."""
    if isinstance(t, bool) or not isinstance(t, (Decimal, int, str)):
        raise _bad(_m("dd.d2.motor.tiene_ser_exacto_decimal", que=_v(que), t=_campo(t, repr)))
    try:
        d = Decimal(str(t).strip()) if isinstance(t, str) else Decimal(t)
    except ArithmeticError:
        raise _bad(_m("dd.d2.motor.no_numero", que=_v(que), t=_v(t))) from None
    if not d.is_finite() or d < 0:
        raise _bad(_m("dd.d2.motor.tiene_ser_finito_0", que=_v(que), d=_v(d)))
    return d


def _id(x, que: str) -> str:
    if not isinstance(x, str) or not _ID.fullmatch(x):
        raise _bad(_m("dd.d2.motor.no_identificador_valido", que=_v(que), x=_v(x)))
    return x


@dataclass(frozen=True)
class Puerta:
    id: str
    tipo: str                    # V.PUERTAS o V.TRIESTADO (entradas = (d, en))
    entradas: tuple[str, ...]
    salida: str
    tplh: Decimal = Decimal(0)
    tphl: Decimal = Decimal(0)
    modelo: str = "inercial"
    tcd: Decimal | None = None   # solo «ventana»: retardo de contaminación
    laxa: bool = False           # solo «ventana»: puerta laxa (lenient)
    od: bool = False             # drenador abierto: donde daría 1 deja la red en Z
    flanco: str = "asc"          # DL-8, biestables: flanco activo del reloj
    asincronas: bool = False     # DL-8, biestables: lleva PRE' y CLR' (activas a 0) al final

    def __post_init__(self):
        _id(self.id, _m("dd.d2.motor.a.puerta"))
        if self.tipo not in V.PUERTAS + V.TRIESTADO + tuple(V.BIESTABLES):
            raise _bad(_m("dd.d2.motor.tipo_desconocido", tipo=_v(self.tipo)))
        if self.tipo in V.BIESTABLES:
            n = len(V.BIESTABLES[self.tipo]) + 1 + (2 if self.asincronas else 0)
            if len(self.entradas) != n:
                raise _bad(_junto(_m("dd.d2.motor.b2.lleva_entradas_datos_clk", id=_v(self.id), tipo=_v(self.tipo),
                                     n=_v(n)),
                                  ", PRE', CLR')" if self.asincronas else ")"))
            if self.flanco not in V.FLANCOS:
                raise _bad(_m("dd.d2.motor.flanco_asc_desc", id=_v(self.id), flanco=_v(self.flanco)))
            if self.modelo != "inercial":
                raise _bad(_m("dd.d2.motor.biestable_solo_admite_modelo", id=_v(self.id)))
        elif self.flanco != "asc" or self.asincronas:
            raise _bad(_m("dd.d2.motor.flanco_asincronas_son_solo", id=_v(self.id)))
        if self.tipo in V.TRIESTADO and len(self.entradas) != 2:
            raise _bad(_m("dd.d2.motor.buffer_tres_estados_lleva", id=_v(self.id)))
        object.__setattr__(self, "entradas", tuple(_id(e, _m("dd.d2.motor.a.red")) for e in self.entradas))
        _id(self.salida, _m("dd.d2.motor.a.red"))
        object.__setattr__(self, "tplh", tiempo(self.tplh, "tplh"))
        object.__setattr__(self, "tphl", tiempo(self.tphl, "tphl"))
        if self.modelo not in MODELOS:
            raise _bad(_m("dd.d2.motor.modelo_retardo", modelo=_v(self.modelo), v=_v(', '.join(MODELOS))))
        if self.modelo == "ventana":
            if self.tcd is None:
                raise _bad(_m("dd.d2.motor.modelo_ventana_necesita_tcd", id=_v(self.id)))
            object.__setattr__(self, "tcd", tiempo(self.tcd, "tcd"))
            if self.tcd > self.tpd:
                raise _bad(_m("dd.d2.motor.tcd_no_puede_superar", id=_v(self.id), tcd=_v(self.tcd), tpd=_v(self.tpd)))
        elif self.tcd is not None or self.laxa:
            raise _bad(_m("dd.d2.motor.tcd_laxa_solo_valen", id=_v(self.id)))
        if self.tipo in V.PUERTAS:
            V.puerta(self.tipo, ["0"] * len(self.entradas))     # valida la aridad
        if self.od and self.tipo not in V.PUERTAS:
            raise _bad(_m("dd.d2.motor.drenador_abierto_puertas_no", id=_v(self.id), tipo=_v(self.tipo)))

    @property
    def es_biestable(self) -> bool:
        return self.tipo in V.BIESTABLES

    def evaluar(self, ins) -> str:
        if self.es_biestable:
            raise _bad(_m("dd.d2.motor.biestable_tiene_estado_lo", id=_v(self.id)))
        if self.tipo in V.TRIESTADO:
            return V.triestado(self.tipo, *ins)
        v = V.puerta(self.tipo, ins)
        return V.drenador_abierto(v) if self.od else v

    @property
    def tpd(self) -> Decimal:
        return max(self.tplh, self.tphl)

    def retardo(self, nuevo: str) -> Decimal:
        if nuevo == "1":
            return self.tplh
        if nuevo == "0":
            return self.tphl
        return min(self.tplh, self.tphl)


@dataclass(frozen=True)
class Estimulo:
    """Conductor de una red con cambios fijos ``(instante, valor)`` estrictamente crecientes."""
    id: str
    red: str
    cambios: tuple[tuple[Decimal, str], ...]

    def __post_init__(self):
        _id(self.id, _m("dd.d2.motor.a.estimulo"))
        _id(self.red, _m("dd.d2.motor.a.red"))
        cs = tuple((tiempo(t), V.valor(v)) for t, v in self.cambios)
        if any(b[0] <= a[0] for a, b in pairwise(cs)):
            raise _bad(_m("dd.d2.motor.instantes_tienen_ser_estrictamente", id=_v(self.id)))
        object.__setattr__(self, "cambios", cs)


@dataclass
class Circuito:
    redes: dict[str, str] = field(default_factory=dict)          # red → valor inicial
    puertas: dict[str, Puerta] = field(default_factory=dict)
    estimulos: dict[str, Estimulo] = field(default_factory=dict)
    pullups: set[str] = field(default_factory=set)               # redes con resistencia a 1

    def pullup(self, rid: str) -> str:
        """Resistencia de pull-up en la red: si ningún conductor la fija (todos en ``Z``, o
        ninguno), vale ``1`` (el ``H`` débil de IEEE 1164 leído con ``to_X01``)."""
        if rid not in self.redes:
            raise _bad(_m("dd.d2.motor.red_no_existe", rid=_v(rid)))
        self.pullups.add(rid)
        return rid

    def red(self, rid: str, inicial="U") -> str:
        _id(rid, _m("dd.d2.motor.a.red"))
        if rid in self.redes:
            raise _bad(_m("dd.d2.motor.red_ya_existe", rid=_v(rid)))
        if len(self.redes) >= MAX_REDES:
            raise _dom("NET_LIMIT", _m("dd.d2.motor.circuito_admite_redes", max_redes=_v(MAX_REDES)))
        self.redes[rid] = V.valor(inicial)
        return rid

    def _conductor(self, cid: str) -> None:
        if cid in self.puertas or cid in self.estimulos:
            raise _bad(_m("dd.d2.motor.id_ya_existe", cid=_v(cid)))

    def puerta(self, p: Puerta) -> Puerta:
        self._conductor(p.id)
        for r in p.entradas + (p.salida,):
            if r not in self.redes:
                raise _bad(_m("dd.d2.motor.red_no_existe_2", id=_v(p.id), r=_v(r)))
        self.puertas[p.id] = p
        return p

    def estimulo(self, e: Estimulo) -> Estimulo:
        self._conductor(e.id)
        if e.red not in self.redes:
            raise _bad(_m("dd.d2.motor.red_no_existe_3", id=_v(e.id), red=_v(e.red)))
        self.estimulos[e.id] = e
        return e

    def conductores(self, rid: str) -> list[str]:
        return sorted([p.id for p in self.puertas.values() if p.salida == rid]
                      + [e.id for e in self.estimulos.values() if e.red == rid])


@dataclass(frozen=True)
class Traza:
    inicio: Decimal
    fin: Decimal
    iniciales: dict[str, str]
    cambios: dict[str, tuple[tuple[Decimal, str], ...]]

    def valor_en(self, red: str, t) -> str:
        """Valor de la red tras procesar todos los eventos del instante ``t``."""
        t = tiempo(t)
        v = self.iniciales[red]
        for ti, vi in self.cambios[red]:
            if ti > t:
                break
            v = vi
        return v

    def instantes(self) -> list[Decimal]:
        return sorted({t for cs in self.cambios.values() for t, _ in cs})

    def a_dict(self) -> dict:
        return {"schema": SCHEMA_TRAZA, "inicio": str(self.inicio), "fin": str(self.fin),
                "canales": [{"red": r, "inicial": self.iniciales[r],
                             "cambios": [[str(t), v] for t, v in self.cambios[r]]}
                            for r in sorted(self.iniciales)]}

    def a_json(self) -> str:
        return json.dumps(self.a_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.a_json().encode("utf-8")).hexdigest()

    @classmethod
    def desde_json(cls, texto: str) -> Traza:
        try:
            d = json_seguro.cargar(texto)
            if d.get("schema") != SCHEMA_TRAZA:
                raise _bad(_m("dd.d2.motor.esperaba", schema_traza=_v(SCHEMA_TRAZA)))
            ini = {c["red"]: V.valor(c["inicial"]) for c in d["canales"]}
            cam = {c["red"]: tuple((tiempo(t), V.valor(v)) for t, v in c["cambios"])
                   for c in d["canales"]}
            return cls(tiempo(d["inicio"]), tiempo(d["fin"]), ini, cam)
        except ValidationError:
            raise
        except (KeyError, TypeError, ValueError, AttributeError) as exc:   # «[1,2]»: sin .get
            raise _bad(_m("dd.d2.motor.traza_no_valida", exc=_v(exc))) from None


@dataclass(frozen=True)
class EventoMotor:
    """Un evento procesado, con su causa (DL-7; solo con ``registrar=True``).

    ``seq`` es la secuencia del evento; ``causa`` la del evento durante cuyo proceso se
    programó (``None``: arranque, o estímulo declarado); ``entradas`` los valores de las
    entradas de la puerta con los que se calculó ``valor`` (al programarlo o, en una puerta
    «ventana», al resolver el punto de control); ``antes``/``despues`` el valor de la red."""
    n: int
    t: Decimal
    seq: int
    conductor: str
    valor: str
    red: str
    antes: str
    despues: str
    causa: int | None
    entradas: tuple[str, ...] | None
    programado: Decimal | None = None      # instante en que se programó (None: arranque)


@dataclass(frozen=True)
class Anulacion:
    """Un cambio pendiente que se anuló (impulso filtrado por el modelo inercial, o
    sustituido en transporte): lo anuló el proceso del evento ``por``."""
    t: Decimal
    seq: int
    conductor: str
    valor: str | None
    previsto: Decimal
    por: int | None


class Simulador:
    def __init__(self, circuito: Circuito, max_eventos: int = MAX_EVENTOS,
                 max_delta: int = MAX_DELTA, registrar: bool = False, retardo_de=None):
        self.c = circuito
        self._retardo_de = retardo_de
        self.registrar = registrar
        self.registro: list[EventoMotor] = []
        self.anulaciones: list[Anulacion] = []
        self._origen: dict[int, tuple[int | None, tuple[str, ...] | None, Decimal | None]] = {}
        self._causa: int | None = None                           # evento en proceso
        self.max_eventos, self.max_delta = max_eventos, max_delta
        self.ahora = Decimal(0)
        self._cola: list[tuple[Decimal, int, str, str | None]] = []  # None: punto de control
        self._anulados: set[int] = set()
        self._pendientes: dict[str, list[tuple[Decimal, int, str]]] = {}
        self._seq = 0
        self._procesados = 0
        self._delta = (None, 0)
        self.valor = dict(circuito.redes)
        self._aporte: dict[str, str] = {}                        # conductor → valor actual
        self._por_red = {r: circuito.conductores(r) for r in circuito.redes}
        self._lectores: dict[str, list[Puerta]] = {r: [] for r in circuito.redes}
        for p in sorted(circuito.puertas.values(), key=lambda p: p.id):
            for r in dict.fromkeys(p.entradas):
                self._lectores[r].append(p)
        self._cambios: dict[str, list[tuple[Decimal, str]]] = {r: [] for r in circuito.redes}
        self._ultimo: dict[str, Decimal] = {}                    # red → instante de su último cambio
        self._iniciado = False
        self._reloj_antes: dict[str, str] = {}                   # biestable → reloj que vio
        self._cierre: dict[str, object] = {}                     # latch → instante en que cerró
        # ciclos delta: un evento programado para el mismo instante por el proceso de otro
        # va al nivel siguiente; los estímulos y los cambios de otro instante, al 0
        self._nivel_de: dict[int, int] = {}                      # seq → nivel delta
        self._nivel = 0                                          # nivel del evento en proceso
        self._en_evento = False
        self._previo: dict[str, tuple[Decimal, int, str]] = {}   # red → (t, nivel, valor de antes)
        self._flanco: dict[str, tuple] = {}                      # biestable → flanco de ahora
        # biestable → ((t, nivel), seqs que programó en ese ciclo delta)
        self._prog_ciclo: dict[str, tuple[tuple, list[int]]] = {}

    def _retardo(self, p: Puerta, nuevo: str) -> Decimal:
        nominal = p.retardo(nuevo)
        if self._retardo_de is None:
            return nominal
        d = self._retardo_de(p, nuevo, nominal)
        if not isinstance(d, Decimal) or not d.is_finite() or d < 0:
            raise _bad(_m("dd.d2.motor.retardo_tiene_dar_decimal", id=_v(p.id), d=_campo(d, repr)))
        return d

    # -- cola --------------------------------------------------------------------------------
    def _programar(self, t: Decimal, conductor: str, v: str,
                   entradas: tuple[str, ...] | None = None) -> None:
        if self._seq >= self.max_eventos:
            raise _dom("EVENT_LIMIT", _m("dd.d2.motor.mas_eventos", max_eventos=_v(self.max_eventos)))
        if self.registrar:
            self._origen[self._seq] = (self._causa, entradas,
                                       self.ahora if self._causa is not None else None)
        if self._en_evento and t == self.ahora:
            self._nivel_de[self._seq] = self._nivel + 1
        heapq.heappush(self._cola, (t, self._seq, conductor, v))
        self._pendientes.setdefault(conductor, []).append((t, self._seq, v))
        self._seq += 1

    def _anular(self, conductor: str, desde: Decimal | None = None,
                despues_de: Decimal | None = None) -> None:
        """Anula los pendientes del conductor con instante ≥ ``desde`` o > ``despues_de``. Lo que
        madura en este instante en el ciclo delta en proceso (o uno anterior) ya está
        comprometido y no se anula aunque la cola aún no lo haya sacado: como en VHDL, lo de un
        ciclo delta se aplica entero antes de reevaluar (si no, el resultado dependería del
        orden de la cola)."""
        quedan = []
        for t, s, v in self._pendientes.get(conductor, []):
            comprometido = t == self.ahora and self._nivel_de.get(s, 0) <= self._nivel
            if not comprometido and ((desde is not None and t >= desde)
                                     or (despues_de is not None and t > despues_de)):
                self._anulados.add(s)
                if self.registrar:
                    self.anulaciones.append(Anulacion(self.ahora, s, conductor, v, t, self._causa))
                    self._origen.pop(s, None)
            else:
                quedan.append((t, s, v))
        self._pendientes[conductor] = quedan

    def _retirar_ciclo(self, conductor: str) -> tuple:
        """Retira lo que el conductor programó antes en este mismo ciclo delta (se calculó con
        parte de los cambios simultáneos; como en VHDL, se decide con todos). Devuelve la
        clave del ciclo. Lo del arranque va antes de todo ciclo delta (clave ``(0, -1)``): una
        reevaluación en t = 0 no lo retira."""
        ciclo = (self.ahora, self._nivel if self._en_evento else -1)
        prev = self._prog_ciclo.get(conductor)
        if prev is not None and prev[0] == ciclo and prev[1]:
            self._anular_seqs(conductor, set(prev[1]))
        self._prog_ciclo[conductor] = (ciclo, [])
        return ciclo

    def _anular_seqs(self, conductor: str, seqs: set[int]) -> None:
        """Anula los pendientes del conductor cuya secuencia está en ``seqs``."""
        quedan = []
        for t, s, v in self._pendientes.get(conductor, []):
            if s in seqs:
                self._anulados.add(s)
                if self.registrar:
                    self.anulaciones.append(Anulacion(self.ahora, s, conductor, v, t, self._causa))
                    self._origen.pop(s, None)
            else:
                quedan.append((t, s, v))
        self._pendientes[conductor] = quedan

    def _proyectado(self, conductor: str) -> str:
        pend = [x for x in self._pendientes.get(conductor, []) if x[2] is not None]
        return pend[-1][2] if pend else self._aporte.get(conductor, "Z")

    def _ventana(self, p: Puerta, red: str) -> None:
        """Modelo de 6.004 (ver ``_salida_ventana``): tras un cambio de entrada en ``c`` la
        salida solo puede cambiar en ``c + tcd`` (deja de ser válida) o en ``c + tpd`` (vuelve
        a serlo); se programan dos puntos de control que la recalculan desde la historia."""
        for t in (self.ahora + p.tcd, self.ahora + p.tpd):
            self._programar(t, p.id, None)

    def _salida_ventana(self, p: Puerta) -> str:
        """Salida en ``ahora`` como función de la historia de las entradas: una entrada está
        fija si su último cambio fue hace al menos tpd. No laxa: si todas están fijas y son
        válidas, la función; si no, ``X``. Laxa: la función con las no fijas como ``X`` (sale
        válida si las fijas bastan). Solo se llama en ``c + tcd`` y ``c + tpd`` de un cambio
        ``c``, así que antes de ``c + tcd`` la salida conserva su valor. Aproximación
        declarada (conservadora): si un cambio irrelevante precede en menos de tcd a uno
        relevante, la ``X`` puede empezar antes (nunca después) de tcd tras el relevante."""
        ins = [self.valor[r] for r in p.entradas]
        lim = self.ahora - p.tpd

        def fija(r: str) -> bool:
            u = self._ultimo.get(r)
            return u is None or u <= lim

        if p.laxa:
            return p.evaluar([v if fija(r) else "X" for r, v in zip(p.entradas, ins)])
        if all(fija(r) for r in p.entradas):
            return p.evaluar(ins)
        return "X"

    def _biestable(self, p: Puerta) -> None:
        """DL-8. Un biestable mira su reloj y sus asíncronas en cada cambio de entrada; si
        no hay flanco ni asíncrona activa, no hace nada (un cambio de dato entre flancos no
        anula el cambio de Q ya programado). En el flanco, Q⁺ se calcula con los datos de este
        instante y con el Q **interno**: el último valor programado, aunque con retardo aún no
        haya llegado a la salida (``valores.biestable``). Un dato que cambia **en el mismo ciclo
        delta** que el reloj (violación de setup/hold con retardo nulo), antes o después de
        él en la cola, se prueba con su valor de antes y con el de ahora: si Q⁺ no coincide,
        ``X`` (ver :meth:`_alternativas`; no depende del orden de la cola). El cambio se
        programa a ``ahora + retardo`` y anula lo pendiente posterior. Si el biestable se
        reevalúa en el mismo ciclo delta, antes se retira lo que programó en ese ciclo (con
        tplh ≠ tphl no dejaría un impulso que dependiera del orden de la cola)."""
        nd = len(V.BIESTABLES[p.tipo])
        datos = tuple(self.valor[r] for r in p.entradas[:nd])
        rel = p.entradas[nd]
        clk = self.valor[rel]
        antes = self._reloj_antes.get(p.id, clk)
        self._reloj_antes[p.id] = clk
        pre, clr = ((self.valor[p.entradas[nd + 1]], self.valor[p.entradas[nd + 2]])
                    if p.asincronas else ("1", "1"))
        q = self._proyectado(p.id)
        asinc = pre != "1" or clr != "1"
        dato_ahora = any(self._ultimo.get(r) == self.ahora for r in p.entradas[:nd])
        if p.tipo in V.LATCHES:
            # por nivel: un cambio de D cuenta mientras puede estar transparente (EN activo o
            # desconocido). Si D cambia en el mismo instante en que se cierra, da igual el
            # orden de la cola: Q⁺ = X (setup/hold nulos violados).
            inactivo = "0" if p.flanco == "asc" else "1"
            cierra = antes != clk and antes != inactivo and clk == inactivo
            if cierra:
                self._cierre[p.id] = self.ahora
            if not asinc and clk == inactivo and (
                    (cierra and dato_ahora)
                    or (antes == clk and dato_ahora and self._cierre.get(p.id) == self.ahora)):
                nuevo = "X"
            elif not asinc and antes == clk == inactivo:
                return
            else:
                nuevo = V.biestable(p.tipo, q, datos, antes, clk, pre, clr, p.flanco)
        else:
            ahora = (self.ahora, self._nivel)
            if not asinc and antes == clk:
                f = self._flanco.get(p.id)
                if f is None or f[0] != ahora:
                    return
                # un dato cambia en el mismo ciclo delta que el flanco, después de él
                _, q, antes, clk = f
            elif not asinc:
                self._flanco[p.id] = (ahora, q, antes, clk)
            nuevo = self._alternativas(p, nd, q, antes, clk, pre, clr) if not asinc else \
                V.biestable(p.tipo, q, datos, antes, clk, pre, clr, p.flanco)
            q = self._proyectado(p.id)
        # Lo que este biestable programó antes en este mismo ciclo delta se calculó con parte
        # de los cambios simultáneos: se retira y se decide con todos. Con tplh ≠ tphl, si no,
        # quedaba un impulso que dependía del orden de la cola (el primer cambio maduraba antes
        # que el instante desde el que el segundo anula).
        self._retirar_ciclo(p.id)
        q = self._proyectado(p.id)
        if nuevo == q:
            return
        t = self.ahora + self._retardo(p, nuevo)
        self._anular(p.id, desde=t)
        if nuevo != self._proyectado(p.id):
            self._prog_ciclo[p.id][1].append(self._seq)
            self._programar(t, p.id, nuevo, datos + (clk,))

    def _alternativas(self, p: Puerta, nd: int, q, antes, clk, pre, clr) -> str:
        """Q⁺ en un flanco. Un dato que cambia en el **mismo ciclo delta** que el reloj
        (antes o después en la cola: el orden es arbitrario) puede verse con su valor de
        antes o con el de ahora; si las dos dan lo mismo, ese valor; si no, ``X``. Un dato
        que cambia en un ciclo delta posterior (p. ej. la salida de otro biestable del mismo
        flanco) llega tarde: se ve el de antes (ya lo vio el flanco)."""
        opciones = []
        for r in p.entradas[:nd]:
            pr = self._previo.get(r)
            v = self.valor[r]
            opciones.append((pr[2], v) if pr is not None and pr[:2] == (
                self.ahora, self._nivel) and pr[2] != v else (v,))
        res = {V.biestable(p.tipo, q, d, antes, clk, pre, clr, p.flanco)
               for d in itertools.product(*opciones)}
        if len(res) == 1:
            return res.pop()
        return "U" if "U" in res else "X"

    def _reevaluar(self, p: Puerta, red: str | None = None) -> None:
        if p.es_biestable:
            self._biestable(p)
            return
        if p.modelo == "ventana" and red is not None:
            self._ventana(p, red)
            return
        ins = tuple(self.valor[r] for r in p.entradas)
        nuevo = p.evaluar(ins)
        t = self.ahora + (p.tpd if p.modelo == "ventana" else self._retardo(p, nuevo))
        if p.modelo == "transporte":
            self._retirar_ciclo(p.id)
            self._anular(p.id, desde=t)
            if nuevo != self._proyectado(p.id):
                self._prog_ciclo[p.id][1].append(self._seq)
                self._programar(t, p.id, nuevo, ins)
            return
        if p.modelo == "ventana":
            self._anular(p.id, desde=t)
            if nuevo != self._proyectado(p.id):
                self._programar(t, p.id, nuevo, ins)
            return
        pend = self._pendientes.get(p.id)
        if pend and pend[-1][2] == nuevo:
            return
        # Lo que madura en este mismo instante ya no se puede rechazar (como en VHDL, un
        # impulso de ancho igual al retardo pasa); se anula solo lo posterior.
        self._anular(p.id, despues_de=self.ahora)
        base = self._proyectado(p.id)
        if nuevo != base:
            self._programar(t, p.id, nuevo, ins)

    def _resolver(self, red: str) -> str:
        v = V.resolver([self._aporte[c] for c in self._por_red[red] if c in self._aporte])
        return "1" if v == "Z" and red in self.c.pullups else v

    # -- arranque y pasos ------------------------------------------------------------------------
    def _arrancar(self) -> None:
        if self._iniciado:
            return
        self._iniciado = True
        for r, cs in self._por_red.items():
            for c in cs:                       # el aporte inicial de cada conductor es el de su red
                self._aporte[c] = self.c.redes[r]
        for r in self.c.redes:
            if self._por_red[r] or r in self.c.pullups:
                self.valor[r] = self._resolver(r)
                if self.valor[r] != self.c.redes[r]:   # p. ej. el pull-up sube una red en Z
                    self._cambios[r].append((Decimal(0), self.valor[r]))
                    self._ultimo[r] = Decimal(0)
        for p in sorted(self.c.puertas.values(), key=lambda p: p.id):
            self._reevaluar(p)
        for e in sorted(self.c.estimulos.values(), key=lambda e: e.id):
            for t, v in e.cambios:
                self._programar(t, e.id, v)

    def arrancar(self) -> dict[str, str]:
        """Aplica el arranque (t = 0, sin procesar eventos) y devuelve el valor de cada red."""
        self._arrancar()
        return dict(self.valor)

    def _red_de(self, conductor: str) -> str:
        if conductor in self.c.puertas:
            return self.c.puertas[conductor].salida
        return self.c.estimulos[conductor].red

    def paso(self) -> bool:
        """Procesa el siguiente evento vigente; ``False`` si la cola está vacía."""
        self._arrancar()
        while self._cola and self._cola[0][1] in self._anulados:
            self._anulados.discard(heapq.heappop(self._cola)[1])
        if not self._cola:
            return False
        t, s, cond, v = heapq.heappop(self._cola)
        ultimo, n = self._delta
        n = n + 1 if t == ultimo else 1
        if n > self.max_delta:
            raise _dom("INVALID_CYCLE",
                       _m("dd.d2.motor.mas_eventos_t_bucle", max_delta=_v(self.max_delta), t=_v(t), cond=_v(cond)))
        self._delta = (t, n)
        self._procesados += 1
        self.ahora = t
        self._nivel = self._nivel_de.pop(s, 0)
        self._pendientes[cond] = [x for x in self._pendientes.get(cond, []) if x[1] != s]
        causa, ins, prog = self._origen.pop(s, (None, None, None))
        red = self._red_de(cond)
        antes = self.valor[red]
        if v is None:                                # punto de control de una puerta «ventana»
            v = self._salida_ventana(self.c.puertas[cond])
            ins = tuple(self.valor[r] for r in self.c.puertas[cond].entradas)
            if v == self._aporte.get(cond):
                if self.registrar:
                    self.registro.append(EventoMotor(self._procesados, t, s, cond, v, red, antes,
                                                     antes, causa, ins, prog))
                return True
        self._aporte[cond] = v
        nuevo = self._resolver(red)
        if self.registrar:
            self.registro.append(EventoMotor(self._procesados, t, s, cond, v, red, antes, nuevo,
                                             causa, ins, prog))
        if nuevo != self.valor[red]:
            pr = self._previo.get(red)
            if pr is None or pr[:2] != (t, self._nivel):
                self._previo[red] = (t, self._nivel, self.valor[red])
            self.valor[red] = nuevo
            self._cambios[red].append((t, nuevo))
            self._ultimo[red] = t
            self._causa = s
            self._en_evento = True
            try:
                for p in self._lectores[red]:
                    self._reevaluar(p, red)
            finally:
                self._causa = None
                self._en_evento = False
        return True

    def ejecutar(self, hasta=None) -> Traza:
        """Procesa los eventos (los de instante ≤ ``hasta``, si se da) y devuelve la traza."""
        self._arrancar()
        lim = None if hasta is None else tiempo(hasta, "hasta")
        while True:
            while self._cola and self._cola[0][1] in self._anulados:
                self._anulados.discard(heapq.heappop(self._cola)[1])
            if not self._cola or (lim is not None and self._cola[0][0] > lim):
                break
            self.paso()
        if lim is not None and lim > self.ahora:
            self.ahora = lim
        return self.traza()

    def traza(self) -> Traza:
        return Traza(Decimal(0), self.ahora, dict(self.c.redes),
                     {r: tuple(cs) for r, cs in self._cambios.items()})

    @property
    def eventos_procesados(self) -> int:
        return self._procesados


SCHEMA_CIRCUITO = "digital-circuit/2"


def circuito_a_dict(c: Circuito) -> dict:
    """Forma canónica del circuito ampliado (tiempos como texto exacto, orden por id)."""
    def T(x):
        return None if x is None else format(x.normalize(), "f")
    return {
        "schema": SCHEMA_CIRCUITO,
        "redes": dict(sorted(c.redes.items())),
        "pullups": sorted(c.pullups),
        "puertas": [{"id": p.id, "tipo": p.tipo, "entradas": list(p.entradas), "salida": p.salida,
                     "tplh": T(p.tplh), "tphl": T(p.tphl), "modelo": p.modelo, "tcd": T(p.tcd),
                     "laxa": p.laxa, "od": p.od, **({"flanco": p.flanco, "asincronas": p.asincronas}
                                                    if p.es_biestable else {})} for p in sorted(c.puertas.values(),
                                                                                                key=lambda p: p.id)],
        "estimulos": [{"id": e.id, "red": e.red, "cambios": [[T(t), v] for t, v in e.cambios]}
                      for e in sorted(c.estimulos.values(), key=lambda e: e.id)],
    }


def circuito_a_json(c: Circuito) -> str:
    return json.dumps(circuito_a_dict(c), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def circuito_digest(c: Circuito) -> str:
    return hashlib.sha256(circuito_a_json(c).encode()).hexdigest()


def circuito_desde_json(texto: str) -> Circuito:
    try:
        d = json_seguro.cargar(texto)
    except (TypeError, ValueError) as exc:
        raise _bad(_m("dd.d2.motor.json_circuito_no_valido", exc=_v(exc))) from None
    if not isinstance(d, dict) or d.get("schema") != SCHEMA_CIRCUITO:
        raise _bad(_m("dd.d2.motor.esperaba_2", schema_circuito=_v(SCHEMA_CIRCUITO)))
    try:
        c = Circuito()
        for r, v in d["redes"].items():
            c.red(r, v)
        for r in d["pullups"]:
            c.pullup(r)
        for p in d["puertas"]:
            c.puerta(Puerta(p["id"], p["tipo"], tuple(p["entradas"]), p["salida"], p["tplh"],
                            p["tphl"], p["modelo"], p["tcd"], bool(p["laxa"]), bool(p["od"]),
                            p.get("flanco", "asc"), bool(p.get("asincronas", False))))
        for e in d["estimulos"]:
            c.estimulo(Estimulo(e["id"], e["red"], tuple((t, v) for t, v in e["cambios"])))
    except (KeyError, TypeError, AttributeError) as exc:
        raise _bad(_m("dd.d2.motor.circuito_incompleto", schema_circuito=_v(SCHEMA_CIRCUITO), exc=_v(exc))) from None
    return c
