# SPDX-License-Identifier: MIT
"""Plantillas de FSM (§8.2 y §8.3). Todas devuelven una :class:`FSM` ya validada.

- :func:`detector_secuencia`: detecta un patrón de bits en la entrada ``X``, Moore o Mealy,
  con o sin solapamiento. Construcción: el estado k es «llevo los k primeros bits del
  patrón»; con solapamiento el siguiente es el sufijo más largo que sea prefijo del patrón
  (la función de fallo de Knuth-Morris-Pratt); sin solapamiento, al detectar se vuelve a
  empezar. Oráculo de las pruebas: búsqueda de subcadenas sobre la secuencia entera.
- :func:`detector_flanco`: ``Y`` = 1 en el ciclo en que ``A`` pasa de 0 a 1 (Mealy: en ese
  mismo ciclo; Moore: un ciclo después).
- :func:`antirrebote`: la salida copia la entrada solo cuando esta lleva ``k`` ciclos
  seguidos distinta de la salida.
- :func:`divisor`: divisor de frecuencia por N (Moore sin entradas): ``Y`` = 1 en los
  primeros ⌊N/2⌋ estados de cada ciclo de N.
- :func:`semaforo`, :func:`ascensor`, :func:`expendedora`, :func:`protocolo`: los
  enunciados de cada una están en su docstring; son modelos didácticos, no de producto.
"""

from __future__ import annotations

from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.seq.fsm import FSM, desde_tabla
from academic_core.errors import ValidationError

#: textos (DL-13 corte 20)
TEXTOS = {
    "fpl.e.patron": "el patrón es una cadena de 1 a 16 bits",
    "fpl.e.tipo": "tipo: moore o mealy",
    "fpl.e.k": "k entre 1 y 64",
    "fpl.e.n": "N entre 2 y 4096",
}
registrar(TEXTOS)


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_FSM_TEMPLATE: {msg}"), msg)


def _fallo(patron: str, s: str) -> int:
    """Longitud del sufijo más largo de ``s`` que es prefijo de ``patron`` (≤ len(patron))."""
    for k in range(min(len(s), len(patron)), -1, -1):
        if s.endswith(patron[:k]):
            return k
    return 0


def detector_secuencia(patron: str, solapamiento: bool = True, tipo: str = "moore") -> FSM:
    patron = str(patron).replace(" ", "")
    if not 1 <= len(patron) <= 16 or set(patron) - {"0", "1"}:
        raise _bad(_m("fpl.e.patron"))
    if tipo not in ("moore", "mealy"):
        raise _bad(_m("fpl.e.tipo"))
    n = len(patron)
    if tipo == "moore":
        est = [f"S{k}" for k in range(n + 1)]
        sig = {}
        for k in range(n + 1):
            base = patron[:k] if k < n else (patron if solapamiento else "")
            sig[est[k]] = [est[_fallo(patron, base + b)] for b in "01"]
        sal = {e: "1" if k == n else "0" for k, e in enumerate(est)}
        return desde_tabla("moore", ["X"], ["Y"], est, est[0], sig, sal)
    est = [f"S{k}" for k in range(n)]
    sig, sal = {}, {}
    for k in range(n):
        fila, out = [], []
        for b in "01":
            s = patron[:k] + b
            if s == patron:
                out.append("1")
                fila.append(est[_fallo(patron, patron[1:]) if solapamiento else 0]
                            if n > 1 else est[0])
            else:
                out.append("0")
                fila.append(est[_fallo(patron, s)])
        sig[est[k]], sal[est[k]] = fila, out
    return desde_tabla("mealy", ["X"], ["Y"], est, est[0], sig, sal)


def detector_flanco(tipo: str = "mealy") -> FSM:
    if tipo == "mealy":
        return desde_tabla("mealy", ["A"], ["Y"], ["A0", "A1"], "A0",
                           {"A0": ["A0", "A1"], "A1": ["A0", "A1"]},
                           {"A0": ["0", "1"], "A1": ["0", "0"]})
    if tipo == "moore":
        return desde_tabla("moore", ["A"], ["Y"], ["CERO", "FLANCO", "UNO"], "CERO",
                           {"CERO": ["CERO", "FLANCO"], "FLANCO": ["CERO", "UNO"],
                            "UNO": ["CERO", "UNO"]},
                           {"CERO": "0", "FLANCO": "1", "UNO": "0"})
    raise _bad(_m("fpl.e.tipo"))


def antirrebote(k: int) -> FSM:
    """Estados (salida, cuenta de ciclos seguidos con la entrada distinta de la salida)."""
    if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= 64:
        raise _bad(_m("fpl.e.k"))
    est = [f"{y}_{c}" for y in (0, 1) for c in range(k)]
    sig = {}
    for y in (0, 1):
        for c in range(k):
            fila = []
            for a in (0, 1):
                if a == y:
                    fila.append(f"{y}_0")
                elif c + 1 >= k:
                    fila.append(f"{a}_0")
                else:
                    fila.append(f"{y}_{c + 1}")
            sig[f"{y}_{c}"] = fila
    return desde_tabla("moore", ["A"], ["Y"], est, "0_0", sig,
                       {e: e[0] for e in est})


def divisor(n: int) -> FSM:
    if isinstance(n, bool) or not isinstance(n, int) or not 2 <= n <= 4096:
        raise _bad(_m("fpl.e.n"))
    est = [f"C{i}" for i in range(n)]
    return desde_tabla("moore", [], ["Y"], est, est[0],
                       {e: [est[(i + 1) % n]] for i, e in enumerate(est)},
                       {e: "1" if i < n // 2 else "0" for i, e in enumerate(est)})


def semaforo() -> FSM:
    """Cruce de una calle principal y una secundaria con sensor ``S`` de coches en la
    secundaria. Verde principal (VP) hasta que S = 1; luego ámbar principal (AP), verde
    secundaria (VS) un ciclo si ya no hay coches o mientras S = 1, y ámbar secundaria (AS).
    Salidas: luces de la principal (Vp Ap Rp) y de la secundaria (Vs As Rs)."""
    sig = {"VP": ["VP", "AP"], "AP": ["VS", "VS"], "VS": ["AS", "VS"], "AS": ["VP", "VP"]}
    sal = {"VP": "100001", "AP": "010001", "VS": "001100", "AS": "001010"}
    return desde_tabla("moore", ["S"], ["Vp", "Ap", "Rp", "Vs", "As", "Rs"],
                       ["VP", "AP", "VS", "AS"], "VP", sig, sal)


def ascensor() -> FSM:
    """Ascensor de dos plantas con botones ``L0`` y ``L1`` (llamada a la planta 0 / 1).
    Subir o bajar tarda un ciclo. Salidas: motor ``M``, sentido ``U`` (1 = arriba) y puerta
    abierta ``P``. Con las dos llamadas a la vez se atiende la otra planta."""
    # combinaciones L0 L1: 00, 01, 10, 11
    sig = {"P0": ["P0", "SUB", "P0", "SUB"], "SUB": ["P1"] * 4,
           "P1": ["P1", "P1", "BAJ", "BAJ"], "BAJ": ["P0"] * 4}
    sal = {"P0": "001", "SUB": "110", "P1": "001", "BAJ": "100"}
    return desde_tabla("moore", ["L0", "L1"], ["M", "U", "P"], ["P0", "SUB", "P1", "BAJ"],
                       "P0", sig, sal)


def expendedora() -> FSM:
    """Máquina de 15 céntimos que acepta monedas de 5 y 10. Entradas ``M1 M0``: 00 nada,
    01 moneda de 5, 10 moneda de 10, 11 no puede ocurrir (el monedero da una moneda por
    ciclo) y se trata como «nada». Mealy: ``D`` = da el producto, ``C`` = devuelve 5."""
    sig = {"C0": ["C0", "C5", "C10", "C0"], "C5": ["C5", "C10", "C0", "C5"],
           "C10": ["C10", "C0", "C0", "C10"]}
    sal = {"C0": ["00", "00", "00", "00"], "C5": ["00", "00", "10", "00"],
           "C10": ["00", "10", "11", "00"]}
    return desde_tabla("mealy", ["M1", "M0"], ["D", "C"], ["C0", "C5", "C10"], "C0", sig, sal)


def protocolo() -> FSM:
    """Lado que pide en un apretón de manos de cuatro fases: con ``G`` = 1 sube ``R``
    (petición) y espera ``K`` = 1 (reconocimiento); entonces baja R y espera K = 0; al
    terminar da ``F`` = 1 un ciclo. Entradas G K; salidas R F."""
    # combinaciones G K: 00, 01, 10, 11
    sig = {"REPOSO": ["REPOSO", "REPOSO", "PIDE", "PIDE"],
           "PIDE": ["PIDE", "SUELTA", "PIDE", "SUELTA"],
           "SUELTA": ["FIN", "SUELTA", "FIN", "SUELTA"],
           "FIN": ["REPOSO", "REPOSO", "REPOSO", "REPOSO"]}
    sal = {"REPOSO": "00", "PIDE": "10", "SUELTA": "00", "FIN": "01"}
    return desde_tabla("moore", ["G", "K"], ["R", "F"], ["REPOSO", "PIDE", "SUELTA", "FIN"],
                       "REPOSO", sig, sal)


PLANTILLAS = {
    "Detector de 1011 (Moore, con solapamiento)": lambda: detector_secuencia("1011", True, "moore"),
    "Detector de 1011 (Mealy, sin solapamiento)": lambda: detector_secuencia("1011", False, "mealy"),
    "Detector de flanco (Mealy)": lambda: detector_flanco("mealy"),
    "Antirrebote (3 ciclos)": lambda: antirrebote(3),
    "Divisor por 5": lambda: divisor(5),
    "Semáforo": semaforo,
    "Ascensor de dos plantas": ascensor,
    "Máquina expendedora": expendedora,
    "Protocolo de petición/reconocimiento": protocolo,
}
