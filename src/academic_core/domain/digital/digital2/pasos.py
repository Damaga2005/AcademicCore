# SPDX-License-Identifier: MIT
"""DL-7: simulación paso a paso del motor ampliado, con causas, retroceso y modo estudio.

Fuente de verdad (``DIGITAL_DESIGN_LAB.md`` §12.1): todo sale del registro del propio
``Simulador`` de DL-5 ejecutado **una vez** con ``registrar=True``. Por cada evento procesado
se sabe qué conductor lo puso, qué valor aportó, cómo quedó la red, durante el proceso de qué
evento anterior se programó (su **causa**) y con qué valores de entrada calculó la puerta ese
valor. Nada se vuelve a simular para explicar; el texto se compone con plantillas (§12.5).

- ``historia(circuito)`` → ``Historia``: los pasos (uno por evento), el estado tras el
  arranque y la traza ``digital-trace/2``.
- ``Reproductor``: posición ``0..N`` (eventos ya procesados). Avanzar y **retroceder** solo
  cambian la posición: el estado en cada posición se recompone desde el arranque (la
  simulación es determinista, así que retroceder es reponer hasta el evento anterior,
  §7.3). Siguiente/anterior evento, instante, cambio de una red, flanco y puntos de parada.
- ``camino_causal(i)``: la cadena de causas del paso ``i`` hasta un estímulo o el arranque,
  y los elementos del esquema que hay que resaltar (§12.3).
- ``explicar(i, nivel)``: «resumen», «paso» o «detallado» (§12.2).
- ``Estudio``: oculta el siguiente cambio; el alumno predice el valor y se corrige (§12.4).
- ``exportar(historia, formato)``: la demostración en Markdown, LaTeX o HTML (para el PDF).

Límites declarados: con varios conductores en una red, la causa es la del conductor que
cambió (la resolución se explica con los aportes de todos); los cambios anulados (impulsos
filtrados por el modelo inercial) se listan con el paso que los anuló, pero no son pasos.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.digital.digital2 import valores as V
from academic_core.domain.digital.digital2.motor import (
    Anulacion,
    Circuito,
    Simulador,
    Traza,
)
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import lineas as _lineas
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import palabra as _palabra
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.d2.pasos.w.estimulo": "estímulo",
    "dd.d2.pasos.w.puerta": "puerta",
    "dd.d2.pasos.titulo": "Simulación paso a paso",
    "dd.d2.pasos.traza": "Traza",
    "dd.d2.pasos.arranque": "Arranque",
    "dd.d2.pasos.posicion_fuera_0": "posición {pos} fuera de 0..{n}",
    "dd.d2.pasos.eventos_paso_paso_admite": "{n} eventos: el paso a paso admite {max_pasos}",
    "dd.d2.pasos.nivel": "nivel «{nivel}» ({v})",
    "dd.d2.pasos.no_hay_paso": "no hay paso {i}",
    "dd.d2.pasos.sigue": "{red} sigue en {despues}",
    "dd.d2.pasos.estimulo_tenia_declarado_valor": "El estímulo {cond} tenía declarado el valor {valor} en t = {v}.",
    "dd.d2.pasos.punto_control_puerta_modelo": "Punto de control de la puerta {cond} ({funcion}, modelo de ventana "
                                               "tcd/tpd): con las entradas ({ent}) y su historia, la salida vale "
                                               "{valor}.",
    "dd.d2.pasos.puerta_calculo_entradas": "La puerta {cond} ({funcion}) calculó {valor} con las entradas ({ent}) "
                                           "{cuando}.",
    "dd.d2.pasos.cambio_llega_despues_retardo": "El cambio llega {v} después (retardo hacia {valor}).",
    "dd.d2.pasos.red_tiene_conductor_resolucion": "La red tiene {n} conductor(es) ({txt}); resolución IEEE 1164 = {res}",
    "dd.d2.pasos.pull_up_queda": ", y con el pull-up queda {v}",
    "dd.d2.pasos.red_no_cambia_asi": "La red no cambia, así que no se reevalúa ninguna puerta.",
    "dd.d2.pasos.reevaluan_puertas_leen": "Se reevalúan las puertas que la leen: ",
    "dd.d2.pasos.anula_cambio_pendiente_previsto": "Se anula el cambio pendiente de {v} a {valor} previsto en t = "
                                                   "{v2}: la nueva evaluación lo sustituye (modelo {modelo}).",
    "dd.d2.pasos.no_hay_paso_2": "no hay paso {i}",
    "dd.d2.pasos.posicion_fuera_0_2": "posición {pos} fuera de 0..{n}",
    "dd.d2.pasos.flanco_subida_bajada": "el flanco es de «subida» o de «bajada»",
    "dd.d2.pasos.red_no_existe": "la red {red} no existe",
    "dd.d2.pasos.t_actua_estimulo_sobre": "En t = {v} actúa el estímulo {v2} sobre {v3}",
    "dd.d2.pasos.t_cambia_salida": "En t = {v} cambia la salida de {v2} ({funcion})",
    "dd.d2.pasos.valor_toma_ahora_vale": "{base}. ¿Qué valor toma {v}? (ahora vale {antes})",
    "dd.d2.pasos.no_quedan_cambios_predecir": "no quedan cambios por predecir",
    "dd.d2.pasos.no_valor": "«{valor}» no es un valor ({v})",
    "dd.d2.pasos.formato": "formato «{formato}» ({v})",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.d2.pasos.a.arrancar_t_0": "al arrancar (t = 0)",
    "dd.d2.pasos.a.t_cambiar_paso": "en t = {v}, al cambiar {v2} (paso {v3})",
    "dd.d2.pasos.a.modelo_tplh_tphl": "Modelo {modelo}; tplh = {v}, tphl = {v2}",
    "dd.d2.pasos.a.drenador_abierto_1_deja": " (drenador abierto: un 1 deja la red en Z)",
    "dd.d2.pasos.a.entradas": " con entradas ",
    # añadidas con el convertidor (DL-13 corte 21)
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.d2.pasos.b.t_paso": "t = {v} · paso {v2}: {cambio}",
    "dd.d2.pasos.b.tcd": ", tcd = {v}",
    "dd.d2.pasos.b.era": "✘ era {despues}. ",
}
registrar(TEXTOS)

NIVELES = ("resumen", "paso", "detallado")
FORMATOS = ("markdown", "latex", "html")
MAX_PASOS = 20_000                 # historia explicable (más eventos → ValidationError)
_CADA = 256                        # estados guardados para reponer rápido al retroceder


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_STEP: {msg}"), msg)


@dataclass(frozen=True)
class Paso:
    i: int
    t: Decimal
    conductor: str
    tipo: str                      # «estimulo», «puerta» o «control» (punto de una puerta ventana)
    red: str
    valor: str                     # lo que aporta el conductor
    antes: str
    despues: str
    causa: int | None              # índice del paso durante el que se programó
    programado: Decimal | None     # instante en que se programó (None: arranque o estímulo)
    entradas: tuple[tuple[str, str], ...] | None
    funcion: str | None            # tipo de puerta
    anuladas: tuple[Anulacion, ...] = ()

    @property
    def cambia(self) -> bool:
        return self.antes != self.despues


@dataclass
class Historia:
    circuito: Circuito
    inicio: dict[str, str]          # tras el arranque, antes del primer evento
    pasos: tuple[Paso, ...]
    traza: Traza
    sin_causa: tuple[Anulacion, ...] = ()       # anulaciones durante el arranque
    _estados: dict[int, dict[str, str]] = field(default_factory=dict, repr=False)

    def __len__(self) -> int:
        return len(self.pasos)

    def estado(self, pos: int) -> dict[str, str]:
        """Valor de cada red tras procesar ``pos`` eventos (0 = tras el arranque)."""
        if not 0 <= pos <= len(self.pasos):
            raise _bad(_m("dd.d2.pasos.posicion_fuera_0", pos=_v(pos), n=_v(len(self.pasos))))
        base = (pos // _CADA) * _CADA
        if base not in self._estados:
            k = max(b for b in [0, *self._estados] if b <= base)
            est = dict(self.inicio if k == 0 else self._estados[k])
            for j in range(k, base):
                est[self.pasos[j].red] = self.pasos[j].despues
                if (j + 1) % _CADA == 0:
                    self._estados[j + 1] = dict(est)
            self._estados.setdefault(base, dict(est))
        est = dict(self.inicio if base == 0 else self._estados[base])
        for j in range(base, pos):
            est[self.pasos[j].red] = self.pasos[j].despues
        return est

    def instantes(self) -> list[Decimal]:
        return sorted({p.t for p in self.pasos} | {Decimal(0)})

    def fin_de_instante(self, t: Decimal) -> int:
        """Posición tras el último evento de instante ≤ ``t``."""
        return sum(1 for p in self.pasos if p.t <= t)

    def tabla(self) -> list[tuple[Decimal, dict[str, str]]]:
        """Estado asentado de todas las redes al final de cada instante con eventos (§7.3)."""
        return [(t, self.estado(self.fin_de_instante(t))) for t in self.instantes()]


def historia(circuito: Circuito, hasta=None, max_pasos: int = MAX_PASOS) -> Historia:
    """Ejecuta el motor **una vez**, registrando causas, y construye la historia."""
    sim = Simulador(circuito, registrar=True)
    inicio = sim.arrancar()
    sin_causa = tuple(sim.anulaciones)
    traza = sim.ejecutar(hasta=hasta)
    if len(sim.registro) > max_pasos:
        raise _bad(_m("dd.d2.pasos.eventos_paso_paso_admite", n=_v(len(sim.registro)), max_pasos=_v(max_pasos)))
    indice = {e.seq: k for k, e in enumerate(sim.registro)}
    anul: dict[int, list[Anulacion]] = {}
    for a in sim.anulaciones[len(sin_causa):]:
        anul.setdefault(a.por, []).append(a)
    pasos = []
    for k, e in enumerate(sim.registro):
        p = circuito.puertas.get(e.conductor)
        if p is None:
            tipo, ent, fun = "estimulo", None, None
        else:
            tipo = "control" if p.modelo == "ventana" else "puerta"
            ent = tuple(zip(p.entradas, e.entradas)) if e.entradas is not None else None
            fun = p.tipo + ("_OD" if p.od else "")
        pasos.append(Paso(k, e.t, e.conductor, tipo, e.red, e.valor, e.antes, e.despues,
                          indice.get(e.causa) if e.causa is not None else None,
                          e.programado, ent, fun, tuple(anul.get(e.seq, ()))))
    return Historia(circuito, inicio, tuple(pasos), traza, sin_causa)


# -- explicación -------------------------------------------------------------------------------
def _nombre(x: str, nombres: dict | None) -> str:
    return (nombres or {}).get(x, x)


def _t(t: Decimal) -> str:
    return format(t.normalize(), "f")


def explicar(h: Historia, i: int, nivel: str = "paso", nombres: dict | None = None) -> str:
    """Texto del paso ``i`` con plantillas; ``nombres`` traduce ids del motor a rótulos."""
    if nivel not in NIVELES:
        raise _bad(_m("dd.d2.pasos.nivel", nivel=_v(nivel), v=_v(', '.join(NIVELES))))
    if not 0 <= i < len(h.pasos):
        raise _bad(_m("dd.d2.pasos.no_hay_paso", i=_v(i)))
    p = h.pasos[i]
    N = lambda x: _nombre(x, nombres)
    red, cond = N(p.red), N(p.conductor)
    cambio = f"{red}: {p.antes} → {p.despues}" if p.cambia else _m("dd.d2.pasos.sigue", red=_v(red),
                                                                   despues=_v(p.despues))
    cab = _m("dd.d2.pasos.b.t_paso", v=_v(_t(p.t)), v2=_v(i + 1), cambio=_v(cambio))
    if nivel == "resumen":
        quien = (_m("dd.d2.pasos.w.estimulo") if p.tipo == "estimulo"
                 else (p.funcion or _m("dd.d2.pasos.w.puerta")))
        return _junto(cab, " (", quien, " ", cond, ")")
    lineas = [cab]
    if p.tipo == "estimulo":
        lineas.append(_m("dd.d2.pasos.estimulo_tenia_declarado_valor", cond=_v(cond), valor=_v(p.valor), v=_v(_t(p.t))))
    else:
        ent = ", ".join(f"{N(r)}={v}" for r, v in (p.entradas or ()))
        if p.tipo == "control":
            lineas.append(_m("dd.d2.pasos.punto_control_puerta_modelo", cond=_v(cond), funcion=_v(p.funcion),
                             ent=_v(ent), valor=_v(p.valor)))
        else:
            cuando = (_m("dd.d2.pasos.a.arrancar_t_0") if p.causa is None
                      else _m("dd.d2.pasos.a.t_cambiar_paso", v=_v(_t(p.programado)), v2=_v(N(h.pasos[p.causa].red)),
                              v3=_v(p.causa + 1)))
            lineas.append(_m("dd.d2.pasos.puerta_calculo_entradas", cond=_v(cond), funcion=_v(p.funcion),
                             valor=_v(p.valor), ent=_v(ent), cuando=_v(cuando)))
            d = p.t - (p.programado or Decimal(0))
            lineas.append(_m("dd.d2.pasos.cambio_llega_despues_retardo", v=_v(_t(d)), valor=_v(p.valor)))
    if nivel == "detallado":
        g = h.circuito.puertas.get(p.conductor)
        if g is not None:
            lineas.append(_junto(_m("dd.d2.pasos.a.modelo_tplh_tphl", modelo=_palabra(g.modelo), v=_v(_t(g.tplh)),
                                    v2=_v(_t(g.tphl))),
                                 _m("dd.d2.pasos.b.tcd", v=_v(_t(g.tcd))) if g.tcd is not None else "",
                                 _m("dd.d2.pasos.a.drenador_abierto_1_deja") if g.od else "", "."))
        conductores = h.circuito.conductores(p.red)
        if len(conductores) > 1 or p.red in h.circuito.pullups or p.valor != p.despues:
            est = h.estado(i + 1)
            aportes = _aportes(h, i)
            txt = ", ".join(f"{N(c)}={aportes.get(c, '?')}" for c in conductores)
            res = V.resolver([aportes[c] for c in conductores if c in aportes])
            lineas.append(_junto(_m("dd.d2.pasos.red_tiene_conductor_resolucion", n=_v(len(conductores)), txt=_v(txt),
                                    res=_v(res)), _m("dd.d2.pasos.pull_up_queda",
                                                     v=_v(est[p.red])) if p.red in h.circuito.pullups
                             and res == "Z" else "", "."))
        if not p.cambia:
            lineas.append(_m("dd.d2.pasos.red_no_cambia_asi"))
        else:
            lect = sorted(g.id for g in h.circuito.puertas.values() if p.red in g.entradas)
            if lect:
                lineas.append(_junto(_m("dd.d2.pasos.reevaluan_puertas_leen"), ", ".join(map(N, lect)), "."))
        for a in p.anuladas:
            lineas.append(_m("dd.d2.pasos.anula_cambio_pendiente_previsto", v=_v(N(a.conductor)), valor=_v(a.valor),
                             v2=_v(_t(a.previsto)), modelo=_palabra(h.circuito.puertas[a.conductor].modelo)))
    return _lineas(lineas)


def _aportes(h: Historia, i: int) -> dict[str, str]:
    """Aporte de cada conductor tras el paso ``i`` (arranque: el valor inicial de su red)."""
    out = {c: h.circuito.redes[r] for r in h.circuito.redes for c in h.circuito.conductores(r)}
    for p in h.pasos[:i + 1]:
        out[p.conductor] = p.valor
    return out


# -- camino causal -------------------------------------------------------------------------------
@dataclass(frozen=True)
class Camino:
    pasos: tuple[int, ...]          # de la causa raíz al paso pedido
    conductores: tuple[str, ...]
    redes: tuple[str, ...]


def camino_causal(h: Historia, i: int) -> Camino:
    if not 0 <= i < len(h.pasos):
        raise _bad(_m("dd.d2.pasos.no_hay_paso_2", i=_v(i)))
    cadena, k, vistos = [], i, set()
    while k is not None and k not in vistos:
        vistos.add(k)
        cadena.append(k)
        k = h.pasos[k].causa
    cadena.reverse()
    return Camino(tuple(cadena), tuple(dict.fromkeys(h.pasos[j].conductor for j in cadena)),
                  tuple(dict.fromkeys(h.pasos[j].red for j in cadena)))


# -- reproductor --------------------------------------------------------------------------------
class Reproductor:
    """Posición en la historia; ``paso_actual`` es el último evento procesado."""

    def __init__(self, h: Historia):
        self.h = h
        self.pos = 0
        self.paradas: set[str] = set()

    @property
    def paso_actual(self) -> Paso | None:
        return self.h.pasos[self.pos - 1] if self.pos else None

    @property
    def ahora(self) -> Decimal:
        return self.paso_actual.t if self.pos else Decimal(0)

    def estado(self) -> dict[str, str]:
        return self.h.estado(self.pos)

    def ir(self, pos: int) -> int:
        if not 0 <= pos <= len(self.h):
            raise _bad(_m("dd.d2.pasos.posicion_fuera_0_2", pos=_v(pos), n=_v(len(self.h))))
        self.pos = pos
        return pos

    def siguiente(self) -> bool:
        if self.pos >= len(self.h):
            return False
        self.pos += 1
        return True

    def anterior(self) -> bool:
        if self.pos == 0:
            return False
        self.pos -= 1
        return True

    def siguiente_instante(self) -> bool:
        """Hasta el final del siguiente instante con eventos (o del actual si está a medias)."""
        if self.pos >= len(self.h):
            return False
        t = self.h.pasos[self.pos].t
        self.pos = self.h.fin_de_instante(t)
        return True

    def instante_anterior(self) -> bool:
        """Al final del instante anterior al del último evento procesado (0 = arranque)."""
        if self.pos == 0:
            return False
        t = self.h.pasos[self.pos - 1].t
        self.pos = sum(1 for p in self.h.pasos if p.t < t)
        return True

    def _buscar(self, cond, adelante: bool = True) -> bool:
        rango = (range(self.pos, len(self.h)) if adelante
                 else range(self.pos - 2, -1, -1))
        for j in rango:
            if cond(self.h.pasos[j]):
                self.pos = j + 1
                return True
        if adelante:
            self.pos = len(self.h)
        else:
            self.pos = 0
        return False

    def hasta_cambio(self, red: str | None = None) -> bool:
        """Hasta el siguiente cambio (de ``red`` si se da). ``False``: no hay más (va al final)."""
        self._red(red)
        return self._buscar(lambda p: p.cambia and (red is None or p.red == red))

    def cambio_anterior(self, red: str | None = None) -> bool:
        self._red(red)
        return self._buscar(lambda p: p.cambia and (red is None or p.red == red), adelante=False)

    def hasta_flanco(self, red: str, sentido: str = "subida") -> bool:
        self._red(red)
        if sentido not in ("subida", "bajada"):
            raise _bad(_m("dd.d2.pasos.flanco_subida_bajada"))
        a, b = ("0", "1") if sentido == "subida" else ("1", "0")
        return self._buscar(lambda p: p.red == red and p.antes == a and p.despues == b)

    def continuar(self) -> bool:
        """Hasta que cambie una red con punto de parada (sin paradas, hasta el final)."""
        return self._buscar(lambda p: p.cambia and p.red in self.paradas)

    def _red(self, red: str | None) -> None:
        if red is not None and red not in self.h.circuito.redes:
            raise _bad(_m("dd.d2.pasos.red_no_existe", red=_v(red)))


# -- modo estudio --------------------------------------------------------------------------------
@dataclass(frozen=True)
class Correccion:
    acierto: bool
    correcto: str
    explicacion: str


class Estudio:
    """Oculta el siguiente cambio de una red: el alumno predice el valor y se le corrige.

    Con ``con_entradas`` la pregunta da las entradas de la puerta (evaluar la puerta);
    sin ellas, hay que deducirlas del estado visible."""

    def __init__(self, h: Historia, con_entradas: bool = True, nombres: dict | None = None,
                 solo_puertas: bool = True):
        self.r = Reproductor(h)
        self.con_entradas = con_entradas
        self.solo_puertas = solo_puertas
        self.nombres = nombres
        self.aciertos = 0
        self.preguntas = 0

    def _siguiente(self) -> Paso | None:
        for p in self.r.h.pasos[self.r.pos:]:
            if p.cambia and not (self.solo_puertas and p.tipo == "estimulo"):
                return p
        return None

    def pregunta(self) -> str | None:
        p = self._siguiente()
        if p is None:
            return None
        N = lambda x: _nombre(x, self.nombres)
        if p.tipo == "estimulo":
            base = _m("dd.d2.pasos.t_actua_estimulo_sobre", v=_v(_t(p.t)), v2=_v(N(p.conductor)), v3=_v(N(p.red)))
        else:
            base = _m("dd.d2.pasos.t_cambia_salida", v=_v(_t(p.t)), v2=_v(N(p.conductor)), funcion=_v(p.funcion))
            if self.con_entradas and p.entradas is not None:
                base = _junto(base, _m("dd.d2.pasos.a.entradas"), ", ".join(f"{N(r)}={v}" for r, v in p.entradas))
        return _m("dd.d2.pasos.valor_toma_ahora_vale", base=_v(base), v=_v(N(p.red)), antes=_v(p.antes))

    def responder(self, valor: str) -> Correccion:
        p = self._siguiente()
        if p is None:
            raise _bad(_m("dd.d2.pasos.no_quedan_cambios_predecir"))
        v = str(valor).strip().upper()
        if v not in V.VALORES:
            raise _bad(_m("dd.d2.pasos.no_valor", valor=_v(valor), v=_v(', '.join(V.VALORES))))
        self.preguntas += 1
        ok = v == p.despues
        self.aciertos += ok
        self.r.ir(p.i + 1)
        texto = explicar(self.r.h, p.i, "paso", self.nombres)
        return Correccion(ok, p.despues, ("✔ " if ok else _m("dd.d2.pasos.b.era", despues=_v(p.despues))) + texto)


# -- exportar ----------------------------------------------------------------------------------
def _latex(texto: str) -> str:
    for a, b in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("$", r"\$"),
                 ("#", r"\#"), ("_", r"\_"), ("{", r"\{"), ("}", r"\}"), ("→", r"$\to$"),
                 ("✔", r"$\checkmark$"), ("⚠", "!"), ("·", r"$\cdot$"), ("≤", r"$\le$")):
        texto = texto.replace(a, b)
    return texto


def exportar(h: Historia, formato: str = "markdown", nivel: str = "paso",
             nombres: dict | None = None, solo_cambios: bool = True, texto=str) -> str:
    """La demostración completa (§12.4), generada desde la historia con las plantillas.
    ``texto`` (DL-13): cómo se escribe cada texto con plantilla antes de darle el formato;
    por omisión, en español (la interfaz pasa ``TX.mensaje``)."""
    if formato not in FORMATOS:
        raise _bad(_m("dd.d2.pasos.formato", formato=_v(formato), v=_v(', '.join(FORMATOS))))
    pasos = [p for p in h.pasos if p.cambia or not solo_cambios]
    ini = ", ".join(f"{_nombre(r, nombres)}={v}" for r, v in sorted(h.inicio.items()))
    bloques = [texto(explicar(h, p.i, nivel, nombres)) for p in pasos]
    titulo = texto(_m("dd.d2.pasos.titulo"))
    traza = texto(_m("dd.d2.pasos.traza"))
    arranque = texto(_m("dd.d2.pasos.arranque"))
    if formato == "html":
        from html import escape
        out = ["<html><body>", f"<h1>{escape(titulo)}</h1>",
               f"<p>{escape(traza)} <code>digital-trace/2</code> · <code>{h.traza.digest}</code></p>",
               f"<p>{escape(arranque)} (t = 0): {escape(ini)}</p>"]
        for b in bloques:
            cab, *resto = b.split("\n")
            out.append(f"<h2>{escape(cab)}</h2>")
            out += [f"<p>{escape(x)}</p>" for x in resto]
        out.append("</body></html>")
        return "\n".join(out) + "\n"
    if formato == "markdown":
        out = [f"# {titulo}", "", f"{traza} `digital-trace/2` · `{h.traza.digest}`",
               "", f"{arranque} (t = 0): {ini}", ""]
        for b in bloques:
            cab, *resto = b.split("\n")
            out += [f"## {cab}", "", *resto, ""]
        return _lineas(out)
    out = [r"\section*{" + _latex(titulo) + "}",
           _latex(traza) + r" \texttt{digital-trace/2} $\cdot$ \texttt{" + h.traza.digest[:16] + "}", "",
           _latex(arranque) + " ($t = 0$): " + _latex(ini), "", r"\begin{enumerate}"]
    for b in bloques:
        cab, *resto = b.split("\n")
        out.append(r"\item \textbf{" + _latex(cab) + "}" + "".join(r"\\ " + _latex(x) for x in resto))
    out.append(r"\end{enumerate}")
    return "\n".join(out) + "\n"
