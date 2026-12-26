# SPDX-License-Identifier: MIT
"""Coma fija, lógica proposicional, tamaños, temporización de reloj, costes y retardos (§10).

Convenios declarados:

- **Coma fija Qm.n** con signo en C2: ``m`` bits enteros **sin contar el signo** (convenio de
  TI), en total 1 + m + n bits; sin signo, m + n. Redondeos: ``truncar`` (hacia −∞, lo que
  hace el hardware al descartar bits en C2), ``cero`` (hacia cero), ``cercano`` (empates hacia
  +∞) y ``par`` (empates al par). Desbordamiento: ``saturar`` o ``envolver`` (módulo 2^bits).
- **Prefijos**: kB = 1000 B y KiB = 1024 B (IEC 80000-13); se dan los dos.
- **Transistores CMOS (estimación)**: NOT 2; NAND/NOR de k entradas 2k; AND/OR de k entradas
  2k + 2 (NAND/NOR + inversor); XOR/XNOR de 2 entradas 12 (CMOS estático complementario con
  los inversores de entrada), y de k entradas (k − 1)·12. Es una estimación de libro, no un
  dato de una tecnología.
- **Temporización**: t_clk ≥ t_pd,reg + t_pd,lógica + t_setup; restricción de hold:
  t_cd,reg + t_cd,lógica ≥ t_hold.
"""

from __future__ import annotations

import re
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.digital.calc.comun import (
    Resultado,
    a_bits,
    agrupa,
    entero,
    error,
    racional,
    verificar,
)
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.errors import AcademicCoreError

#: textos de tamaños, memoria, dimensionado y temporización de reloj (DL-13 corte 18): los
#: valores decimales (truncados a 6 cifras con «…») y los enteros van como números
TEXTOS = {
    "varias.decimal": "{v}{aprox}",
    "varias.magnitud": "{v} {prefijo}{unidad}",
    "varias.titulo.tamanos": "rangos con {n} bits",
    "varias.fila": "{nombre}: {valor}",
    "varias.y": "{a}; {b}",
    "varias.fila.valores": "valores distintos",
    "varias.fila.sin_signo": "sin signo",
    "varias.fila.c2": "complemento a 2",
    "varias.fila.sm": "signo-magnitud y C1",
    "varias.potencia": "2^{n} = {v}",
    "varias.rango": "[{a}, {b}]",
    "varias.metodo.tamanos": "el rango de C2 tiene 2^n valores",
    "varias.titulo.memoria": "memoria de {w} × {a}",
    "varias.valor.memoria": "{lineas} líneas de dirección, {bits} bits",
    "varias.lineas": "líneas de dirección = ⌈log₂ {w}⌉ = {lineas} (2^{lineas} = {p} ≥ {w})",
    "varias.capacidad": "capacidad = {w} · {a} = {bits} bits = {bytes} bytes",
    "varias.prefijos": "= {kib} KiB = {kb} kB (prefijos binarios y decimales)",
    "varias.metodo.memoria": "2^(l−1) < palabras ≤ 2^l",
    "varias.titulo.dimensionado": "{n} estados",
    "varias.valor.dimensionado": "{b} biestables (binario), {n} (one-hot)",
    "varias.binario": "codificación binaria o Gray: ⌈log₂ {n}⌉ = {b} biestables",
    "varias.one_hot": "one-hot: un biestable por estado = {n}",
    "varias.contador": "un contador módulo {n} necesita {b} bits",
    "varias.metodo.dimensionado": "2^(b−1) < estados ≤ 2^b",
    "varias.titulo.reloj": "reloj",
    "varias.valor.reloj": "f = {f}, T = {T}",
    "varias.periodo": "T = 1/f = {T}",
    "varias.ciclo": "ciclo de trabajo = t_alto / T = {ciclo} = {pct} %",
    "varias.metodo.reloj": "f · T = 1",
    "varias.titulo.fmax": "frecuencia máxima",
    "varias.valor.fmax": "T_min = {T}, f_max = {f}",
    "varias.tclk": "t_clk ≥ t_pd,reg + t_pd,lógica + t_setup = {pd} + {lg} + {su} = {T}",
    "varias.fmax": "f_max = 1 / t_clk = {f}",
    "varias.hold": "hold: t_cd,reg + t_cd,lógica = {cd} frente a t_hold = {h} → holgura {holgura}",
    "varias.hold_incumple": ("se incumple el hold: ningún reloj lo arregla; hay que añadir retardo "
                             "al camino corto"),
    "varias.metodo.fmax": "f_max · t_clk = 1",
    "varias.titulo.bus": "ancho de banda del bus",
    "varias.valor.bus": "{bps} = {Bps}",
    "varias.bus": "{w} bits × {f} × {t} = {bps}",
    "varias.metodo.bus": "dividir vuelve a la frecuencia",
    # coma fija, lógica, costes, retardos y convertidor (DL-13 corte 19)
    "varias.e.redondeo": "redondeo desconocido «{modo}» ({lista})",
    "varias.que.m": "m (bits enteros)",
    "varias.que.n": "n (bits fraccionarios)",
    "varias.e.un_bit": "hace falta al menos un bit",
    "varias.titulo.q": "{valor} en Q{m}.{n}",
    "varias.titulo.q_sin": "{valor} en Q{m}.{n} sin signo",
    "varias.q.bits": "{total} bits; resolución (LSB) 2^-{n} = {lsb}; rango [{lo}, {hi}]",
    "varias.q.escala": "x · 2^{n} = {esc} → redondeo «{modo}» → {k}",
    "varias.q.satura": "desbordamiento: se satura al extremo del rango",
    "varias.q.envuelve": "desbordamiento: se envuelve (módulo 2^bits)",
    "varias.e.desbordamiento": "desbordamiento: saturar o envolver",
    "varias.valor.bits": "{bits} = {q}",
    "varias.q.patron": "patrón {bits} (0x{hex}) = {k} · 2^-{n} = {q}",
    "varias.q.error": "error de cuantización x − q = {err}",
    "varias.q.min_abs": "|mín|",
    "varias.q.max": "máx",
    "varias.q.rango_dinamico": "rango dinámico = 20·log10({cual}/LSB) = 20·log10({razon}) = {db} dB",
    "varias.metodo.q": "decodificar el patrón y |error| ≤ cota del redondeo",
    "varias.e.fx_binario": "«{texto}»: escribe un número binario con punto (p. ej. 101.0101)",
    "varias.e.fx_entera": "«{texto}»: falta la parte entera (al menos un bit antes del punto)",
    "varias.e.fx_negativo": "el resultado es negativo: no cabe sin signo",
    "varias.e.operacion": "operación: + − × ÷",
    "varias.titulo.fx": "{a} {op} {b} ({modo})",
    "varias.fx.c2": "con signo, C2",
    "varias.fx.operandos": "a = {a} = {va} ([{na} {fa}]); b = {b} = {vb} ([{nb} {fb}])",
    "varias.fx.suma": "se alinean a {fr} bits fraccionarios y se suma",
    "varias.fx.resta": "se alinean a {fr} bits fraccionarios y se resta",
    "varias.fx.producto": "producto exacto con {fa} + {fb} = {fr} bits fraccionarios",
    "varias.e.fx_x": "la división necesita x, el número de bits fraccionarios del cociente",
    "varias.que.x": "x (bits fraccionarios del cociente)",
    "varias.e.division_cero": "división entre cero",
    "varias.fx.division": ("cociente exacto {exacto}; con x = {fr} bits fraccionarios, truncado "
                           "hacia cero: {q}"),
    "varias.fx.resultado": "resultado con los bits enteros mínimos: {bits}",
    "varias.metodo.fx": "leer el patrón da el resultado; división: |error| < 2^-x hacia cero",
    "varias.e.resolucion": "la resolución debe ser positiva",
    "varias.e.min_max": "el mínimo no puede ser mayor que el máximo",
    "varias.e.sin_negativos": "sin signo no se representan negativos",
    "varias.titulo.formato": "formato mínimo para [{minimo}, {maximo}] con resolución ≤ {r}",
    "varias.valor.formato": "[{n} {p}]: {n} bits, {p} fraccionarios",
    "varias.formato.p": "resolución: 2^-p ≤ {r} → p = {p} (2^-{p} = {lsb})",
    "varias.formato.rango_c2": ("rango con {k} bits enteros (con signo): [−2^{k1}, 2^{k1} − 2^-{p}] "
                                "= [{lo}, {hi}]; con {k1} no cabe"),
    "varias.formato.rango": "rango con {k} bits enteros: [0, {hi}]",
    "varias.metodo.formato": "el formato sirve y ninguno de un bit menos sirve",
    "varias.e.logica_vars": "como mucho {n} variables ({f} filas)",
    "varias.clase.tautologia": "tautología",
    "varias.clase.contradiccion": "contradicción",
    "varias.clase.contingencia": "contingencia (satisfacible y refutable)",
    "varias.titulo.cita": "«{texto}»",
    "varias.logica.resumen": "{nv} variables, {nf} valoraciones, verdadera en {unos}",
    "varias.logica.modelo": "un modelo: {asig}",
    "varias.logica.contraejemplo": "un contraejemplo: {asig}",
    "varias.metodo.logica": "tabla de verdad de mathlab.discreta (otro lector y otro evaluador)",
    "varias.logica.sin_mathlab": ("la fórmula usa operadores que mathlab.discreta no lee: sin "
                                  "segundo camino"),
    "varias.e.sin_equivalente": "sin equivalente directo",
    "varias.que.bits": "el número de bits",
    "varias.que.palabras": "el número de palabras",
    "varias.que.ancho_palabra": "el ancho de palabra (bits)",
    "varias.que.estados": "el número de estados (o el módulo del contador)",
    "varias.e.magnitud": "«{texto}» no es una magnitud en {unidad} (p. ej. 4ns, 250MHz)",
    "varias.e.prefijo_m": "prefijo M en segundos no tiene sentido; usa ms o µs",
    "varias.e.f_o_t": "da la frecuencia o el periodo (uno de los dos)",
    "varias.e.f_positiva": "la frecuencia debe ser positiva",
    "varias.e.t_positivo": "el periodo debe ser positivo",
    "varias.e.t_alto": "el tiempo en alto debe estar entre 0 y el periodo",
    "varias.que.ancho_bus": "el ancho del bus",
    "varias.que.transferencias": "transferencias por ciclo",
    "varias.e.triestado": "{tipo}: la estimación de transistores no cubre los buffers de tres estados",
    "varias.e.tipo": "tipo de puerta desconocido «{tipo}»",
    "varias.titulo.costes": "costes del circuito",
    "varias.valor.costes": "{p} puertas, {e} entradas de puerta, ≈ {t} transistores CMOS",
    "varias.costes.regla": ("transistores (estimación de libro): NOT 2, NAND/NOR 2k, AND/OR 2k+2, "
                            "XOR/XNOR 12 por cada 2 entradas"),
    "varias.metodo.costes": "entradas de puerta = cables que llegan a puertas",
    "varias.e.bucle": "el circuito tiene un bucle: no hay camino crítico",
    "varias.e.sin_salidas": "el circuito no tiene salidas",
    "varias.e.bucle_corto": "bucle",
    "varias.e.falta_tcd": "falta t_cd de «{tipo}»",
    "varias.titulo.retardo": "camino crítico",
    "varias.valor.retardo": "{t} ({camino})",
    "varias.valor.retardo_cd": "{t} ({camino}); t_cd = {tcd}",
    "varias.retardo.tipos": "retardos por tipo: {lista}",
    "varias.retardo.uno": "1 por puerta",
    "varias.retardo.llega": "llega a {g} en {t}",
    "varias.metodo.retardo": "el máximo sobre todos los caminos (búsqueda exhaustiva)",
    "varias.metodo.retardo_cd": "el máximo y el mínimo sobre todos los caminos (búsqueda exhaustiva)",
    "varias.retardo.tcd_tipos": "t_cd por tipo: {lista}",
    "varias.retardo.contaminacion": "contaminación: camino más rápido {camino} = {t}",
    "varias.retardo.entradas": ("entradas cada ≥ t_pd − t_cd + t_estable = {pd} − {cd} + {te} = "
                                "{periodo}"),
    "varias.retardo.subida": "tiempo de subida = t_r de la puerta que gobierna cada salida: {lista}",
    "varias.e.sin_variables": "la expresión no tiene variables",
    "varias.titulo.convertir": "«{texto}» → {destino}",
    "varias.e.destino": "destino: sop, pos, suma (Σm), producto (ΠM), nand o nor",
    "varias.convertir.vars": "variables {vs}; minitérminos {mins}",
    "varias.metodo.convertir": "la tabla de verdad del resultado es la de la expresión",
}
registrar(TEXTOS)

def _fr(x: Fraction):
    """Un racional como campo: entero si lo es (número), si no «a/b» como siempre (texto)."""
    return int(x) if x.denominator == 1 else str(x)


# -- coma fija -----------------------------------------------------------------------------------

REDONDEOS = ("truncar", "cero", "cercano", "par")


def _redondeo(x: Fraction, modo: str) -> int:
    ent = x.numerator // x.denominator                  # suelo
    frac = x - ent
    if frac == 0:
        return ent
    if modo == "truncar":
        return ent
    if modo == "cero":
        return ent if x >= 0 else ent + 1
    mitad = Fraction(1, 2)
    if frac != mitad:
        return ent + (1 if frac > mitad else 0)
    if modo == "cercano":
        return ent + 1
    if modo == "par":
        return ent if ent % 2 == 0 else ent + 1
    raise error(_m("varias.e.redondeo", modo=modo, lista=", ".join(REDONDEOS)))


def coma_fija(valor, m, n, con_signo: bool = True, redondeo: str = "par",
              desbordamiento: str = "saturar") -> Resultado:
    if redondeo not in REDONDEOS:       # antes de calcular: un valor exacto no pasa por _redondeo
        raise error(_m("varias.e.redondeo", modo=redondeo, lista=", ".join(REDONDEOS)))
    m, n = entero(m, _m("varias.que.m"), 0, 64), entero(n, _m("varias.que.n"), 0, 64)
    total = m + n + (1 if con_signo else 0)
    if total < 1:
        raise error(_m("varias.e.un_bit"))
    x = racional(valor)
    lsb = Fraction(1, 1 << n)
    lo = -(1 << (m + n)) if con_signo else 0
    hi = (1 << (m + n)) - 1
    res = Resultado(_m("varias.titulo.q" if con_signo else "varias.titulo.q_sin",
                       valor=_campo(valor), m=m, n=n), "")
    res.pasos.append(_m("varias.q.bits", total=total, n=n, lsb=_fr(lsb), lo=_fr(lo * lsb),
                        hi=_fr(hi * lsb)))
    esc = x * (1 << n)
    k = _redondeo(esc, redondeo)
    res.pasos.append(_m("varias.q.escala", n=n, esc=_fr(esc), modo=redondeo, k=k))
    satura = desborda = False
    if k > hi or k < lo:
        desborda = True
        if desbordamiento == "saturar":
            k = hi if k > hi else lo
            satura = True
            res.avisos.append(_m("varias.q.satura"))
        elif desbordamiento == "envolver":
            k = ((k - lo) % (1 << total)) + lo
            res.avisos.append(_m("varias.q.envuelve"))
        else:
            raise error(_m("varias.e.desbordamiento"))
    patron = k % (1 << total)
    q = k * lsb
    err = x - q
    bits = a_bits(patron, total)
    res.valor = _m("varias.valor.bits", bits=agrupa(bits), q=_fr(q))
    res.pasos.append(_m("varias.q.patron", bits=bits, hex=f"{patron:0{(total + 3) // 4}X}", k=k,
                        n=n, q=_fr(q)))
    res.pasos.append(_m("varias.q.error", err=_fr(err)))
    # rango dinámico: el mayor módulo representable entre la resolución, en dB
    # (con signo |mín|/LSB = 2^(m+n); sin signo máx/LSB = 2^(m+n) − 1)
    from decimal import Decimal, localcontext
    with localcontext() as ctx:
        ctx.prec = 40
        razon = Decimal(-lo if con_signo else hi)
        db = (20 * razon.log10()).quantize(Decimal("0.0001")) if razon > 0 else None
    res.datos.update(bits=bits, entero=k, valor=q, error=err, satura=satura, lsb=lsb,
                     rango=(lo * lsb, hi * lsb), rango_dinamico_db=db)
    if db is not None:
        res.pasos.append(_m("varias.q.rango_dinamico",
                            cual=_m("varias.q.min_abs" if con_signo else "varias.q.max"),
                            razon=razon, db=db))
    cota = {"truncar": lsb, "cero": lsb, "cercano": lsb / 2, "par": lsb / 2}[redondeo]
    back = Fraction(int(bits, 2) - ((1 << total) if con_signo and bits[0] == "1" else 0), 1 << n)
    ok = back == q and (desborda or abs(err) <= cota)
    return verificar(res, ok, _m("varias.metodo.q"))


def _fx_valor(texto: str, con_signo: bool) -> tuple[Fraction, int, int]:
    """«101.0101» → (valor, bits enteros, bits fraccionarios); con signo, el bit de más peso
    pesa negativo (complemento a 2)."""
    t = str(texto).strip().replace(" ", "").replace("_", "")
    if t.count(".") > 1 or not t.replace(".", "") or set(t.replace(".", "")) - {"0", "1"}:
        raise error(_m("varias.e.fx_binario", texto=_campo(texto)))
    ent, _, fr = t.partition(".")
    if not ent:
        raise error(_m("varias.e.fx_entera", texto=_campo(texto)))
    bits = ent + fr
    u = int(bits, 2)
    if con_signo and bits[0] == "1":
        u -= 1 << len(bits)
    return Fraction(u, 1 << len(fr)), len(ent), len(fr)


def _fx_texto(v: Fraction, fr: int, con_signo: bool) -> str:
    """El valor exacto v (múltiplo de 2^-fr) con los bits enteros mínimos (al menos uno)."""
    k = int(v * (1 << fr))
    assert Fraction(k, 1 << fr) == v
    e = 1
    if con_signo:
        while not -(1 << (e - 1 + fr)) <= k < (1 << (e - 1 + fr)):
            e += 1
    else:
        if k < 0:
            raise error(_m("varias.e.fx_negativo"))
        while k >= (1 << (e + fr)):
            e += 1
    b = format(k % (1 << (e + fr)), f"0{e + fr}b")
    return b[:e] + ("." + b[e:] if fr else "")


def fx_operacion(a: str, b: str, op: str = "+", con_signo: bool = True, x=None) -> Resultado:
    """Suma, resta, producto y división de números en coma fija escritos en binario con punto.

    Convenio (el de los ejercicios de coma fija con formato [n p]): el resultado tiene, en la
    suma y la resta, tantos bits fraccionarios como el operando que más tiene; en el producto,
    la suma de los de los dos; en la división, ``x`` (se trunca hacia cero, como en la división
    entera de las magnitudes). Los bits enteros son los mínimos que representan el resultado
    exacto (al menos uno), así que nunca hay desbordamiento."""
    va, ea, fa = _fx_valor(a, con_signo)
    vb, eb, fb = _fx_valor(b, con_signo)
    ops = {"+": "+", "-": "−", "−": "−", "*": "×", "x": "×", "×": "×", "/": "÷", "÷": "÷"}
    if op not in ops:
        raise error(_m("varias.e.operacion"))
    op = ops[op]
    res = Resultado(_m("varias.titulo.fx", a=_campo(a), op=op, b=_campo(b),
                       modo=_m("varias.fx.c2" if con_signo else "varias.fila.sin_signo")), "")
    res.pasos.append(_m("varias.fx.operandos", a=_campo(a), va=_fr(va), na=ea + fa, fa=fa, b=_campo(b),
                        vb=_fr(vb), nb=eb + fb, fb=fb))
    if op in ("+", "−"):
        fr = max(fa, fb)
        exacto = va + vb if op == "+" else va - vb
        res.pasos.append(_m("varias.fx.suma" if op == "+" else "varias.fx.resta", fr=fr))
        q = exacto
    elif op == "×":
        fr = fa + fb
        exacto = q = va * vb
        res.pasos.append(_m("varias.fx.producto", fa=fa, fb=fb, fr=fr))
    else:
        if x is None:
            raise error(_m("varias.e.fx_x"))
        fr = entero(x, _m("varias.que.x"), 0, 64)
        if vb == 0:
            raise error(_m("varias.e.division_cero"))
        exacto = va / vb
        mag = abs(exacto) * (1 << fr)
        k = mag.numerator // mag.denominator
        q = Fraction(k if exacto >= 0 else -k, 1 << fr)
        res.pasos.append(_m("varias.fx.division", exacto=_fr(exacto), fr=fr, q=_fr(q)))
    bits = _fx_texto(q, fr, con_signo)
    res.valor = _m("varias.valor.bits", bits=bits, q=_fr(q))
    res.pasos.append(_m("varias.fx.resultado", bits=bits))
    res.datos.update(bits=bits, valor=q, exacto=exacto, fraccionarios=fr)
    vuelta = _fx_valor(bits, con_signo)[0]
    ok = vuelta == q and (q == exacto if op != "÷" else
                          abs(exacto - q) < Fraction(1, 1 << fr) and abs(q) <= abs(exacto))
    return verificar(res, ok, _m("varias.metodo.fx"))


def formato_minimo(minimo, maximo, resolucion, con_signo: bool = True) -> Resultado:
    """El formato de coma fija con menos bits que representa [minimo, maximo] con un LSB
    2^-p ≤ resolucion. Devuelve el total de bits n y los fraccionarios p (notación [n p]; en
    Qm.p, m = n − p − 1 con signo)."""
    lo_x, hi_x, r = racional(minimo), racional(maximo), racional(resolucion)
    if r <= 0:
        raise error(_m("varias.e.resolucion"))
    if lo_x > hi_x:
        raise error(_m("varias.e.min_max"))
    if not con_signo and lo_x < 0:
        raise error(_m("varias.e.sin_negativos"))
    p = 0
    while Fraction(1, 1 << p) > r:
        p += 1
    lsb = Fraction(1, 1 << p)

    def cabe(k: int) -> bool:          # k bits enteros (incluido el de signo si lo hay)
        if con_signo:
            return k >= 1 and -(1 << (k - 1)) <= lo_x and (1 << (k - 1)) - lsb >= hi_x
        return (1 << k) - lsb >= hi_x
    k = 1 if con_signo else 0
    while not cabe(k):
        k += 1
    n = k + p
    res = Resultado(_m("varias.titulo.formato", minimo=_campo(minimo), maximo=_campo(maximo),
                       r=_campo(resolucion)),
                    _m("varias.valor.formato", n=n, p=p))
    res.pasos.append(_m("varias.formato.p", r=_fr(r), p=p, lsb=_fr(lsb)))
    if con_signo:
        res.pasos.append(_m("varias.formato.rango_c2", k=k, k1=k - 1, p=p, lo=-(1 << (k - 1)),
                            hi=_fr((1 << (k - 1)) - lsb)))
    else:
        res.pasos.append(_m("varias.formato.rango", k=k, hi=_fr((1 << k) - lsb)))
    res.datos.update(n=n, p=p, enteros=k, m=k - 1 if con_signo else k, lsb=lsb)
    # segundo camino: ningún formato de n − 1 bits (con cualquier reparto) sirve
    def sirve(tot, fr):
        e = tot - fr
        if fr < 0 or e < (1 if con_signo else 0):
            return False
        q = Fraction(1, 1 << fr)
        if q > r:
            return False
        if con_signo:
            return -(1 << (e - 1)) <= lo_x and (1 << (e - 1)) - q >= hi_x
        return (1 << e) - q >= hi_x
    ok = sirve(n, p) and not any(sirve(n - 1, f) for f in range(n))
    return verificar(res, ok, _m("varias.metodo.formato"))


# -- lógica proposicional ----------------------------------------------------------------------

def logica(formula: str) -> Resultado:
    """Tabla, y si es tautología, contradicción o contingencia (satisfacible), con un modelo."""
    from academic_core.domain.circuits.mathlab.discreta import (
        tabla_verdad as tabla_mathlab,
    )
    from academic_core.domain.digital.boolean import parse_expr
    from academic_core.domain.digital.boolean.expr import evaluate, variables
    e = parse_expr(formula)
    vs = variables(e)
    if len(vs) > 12:
        raise error(_m("varias.e.logica_vars", n=12, f=4096))
    filas = []
    for k in range(1 << len(vs)):
        env = {v: (k >> (len(vs) - 1 - i)) & 1 for i, v in enumerate(vs)}
        filas.append((env, evaluate(e, env)))
    unos = sum(v for _, v in filas)
    if unos == len(filas):
        clase = _m("varias.clase.tautologia")
    elif unos == 0:
        clase = _m("varias.clase.contradiccion")
    else:
        clase = _m("varias.clase.contingencia")
    res = Resultado(_m("varias.titulo.cita", texto=_campo(formula)), clase)
    res.pasos.append(_m("varias.logica.resumen", nv=len(vs), nf=len(filas), unos=unos))
    modelo = next((env for env, v in filas if v), None)
    contra = next((env for env, v in filas if not v), None)
    if modelo:
        res.pasos.append(_m("varias.logica.modelo",
                            asig=", ".join(f"{k}={x}" for k, x in modelo.items())))
    if contra:
        res.pasos.append(_m("varias.logica.contraejemplo",
                            asig=", ".join(f"{k}={x}" for k, x in contra.items())))
    res.datos.update(clase=clase, filas=filas, variables=vs, modelo=modelo, contraejemplo=contra)
    try:
        t = _a_notacion_mathlab(formula)
        ref = tabla_mathlab(t)
        ok = sorted(bool(v) for _, v in ref["filas"]) == sorted(bool(v) for _, v in filas) and \
            all(bool(evaluate(e, {k: int(x) for k, x in env.items()})) == v for env, v in ref["filas"])
        return verificar(res, ok, _m("varias.metodo.logica"))
    except AcademicCoreError:
        res.avisos.append(_m("varias.logica.sin_mathlab"))
        return res


def _a_notacion_mathlab(f: str) -> str:
    t = f.replace("→", "->").replace("⇒", "->").replace("=>", "->").replace("↔", "<->") \
         .replace("⇔", "<->").replace("¬", "~").replace("∧", "&").replace("∨", "|") \
         .replace("·", "&").replace("*", "&").replace("+", "|").replace("'", "")
    if "'" in f or "⊕" in f or "^" in f:
        raise error(_m("varias.e.sin_equivalente"))
    return t


# -- tamaños, memoria y dimensionado -----------------------------------------------------------

def tamanos(bits) -> Resultado:
    n = entero(bits, _m("varias.que.bits"), 1, 1024)
    res = Resultado(_m("varias.titulo.tamanos", n=n), "")
    filas = [(_m("varias.fila.valores"), _m("varias.potencia", n=n, v=1 << n)),
             (_m("varias.fila.sin_signo"), _m("varias.rango", a=0, b=(1 << n) - 1)),
             (_m("varias.fila.c2"), _m("varias.rango", a=-(1 << (n - 1)), b=(1 << (n - 1)) - 1))]
    if n >= 2:
        filas.append((_m("varias.fila.sm"),
                      _m("varias.rango", a=-((1 << (n - 1)) - 1), b=(1 << (n - 1)) - 1)))
    res.pasos = [_m("varias.fila", nombre=a, valor=b) for a, b in filas]
    valor = res.pasos[0]
    for paso in res.pasos[1:]:                # «a; b; c» como mensajes anidados
        valor = _m("varias.y", a=valor, b=paso)
    res.valor = valor
    res.datos["filas"] = filas
    return verificar(res, len(range(-(1 << (n - 1)), 1 << (n - 1))) == 1 << n,
                     _m("varias.metodo.tamanos"))


def _log2_techo(x: int) -> int:
    return max(0, (x - 1).bit_length())


def memoria(palabras, ancho) -> Resultado:
    w = entero(palabras, _m("varias.que.palabras"), 1)
    a = entero(ancho, _m("varias.que.ancho_palabra"), 1)
    lineas = _log2_techo(w)
    bits_total = w * a
    res = Resultado(_m("varias.titulo.memoria", w=w, a=a),
                    _m("varias.valor.memoria", lineas=lineas, bits=bits_total))
    res.pasos.append(_m("varias.lineas", w=w, lineas=lineas, p=1 << lineas))
    by = Fraction(bits_total, 8)
    # una fracción que no es entera se escribe «a/b», como antes (texto)
    res.pasos.append(_m("varias.capacidad", w=w, a=a, bits=bits_total,
                        bytes=by if by.denominator == 1 else str(by)))
    res.pasos.append(_m("varias.prefijos", kib=_campo(by / 1024), kb=_campo(by / 1000)))
    res.datos.update(lineas=lineas, bits=bits_total, bytes=by)
    return verificar(res, (1 << lineas) >= w and (lineas == 0 or (1 << (lineas - 1)) < w),
                     _m("varias.metodo.memoria"))


def dimensionado(estados) -> Resultado:
    n = entero(estados, _m("varias.que.estados"), 1)
    b = max(1, _log2_techo(n))
    res = Resultado(_m("varias.titulo.dimensionado", n=n), _m("varias.valor.dimensionado", b=b, n=n))
    res.pasos.append(_m("varias.binario", n=n, b=b))
    res.pasos.append(_m("varias.one_hot", n=n))
    res.pasos.append(_m("varias.contador", n=n, b=b))
    res.datos.update(binario=b, one_hot=n)
    return verificar(res, (1 << b) >= n and (b == 1 or (1 << (b - 1)) < n),
                     _m("varias.metodo.dimensionado"))


# -- temporización de reloj ----------------------------------------------------------------------

_PREF = {"": Fraction(1), "k": Fraction(10**3), "m": Fraction(1, 10**3), "u": Fraction(1, 10**6),
         "µ": Fraction(1, 10**6), "n": Fraction(1, 10**9), "p": Fraction(1, 10**12),
         "M": Fraction(10**6), "G": Fraction(10**9), "T": Fraction(10**12)}


def magnitud(texto, unidad: str) -> Fraction:
    """«250MHz» → 250·10^6; «4 ns» → 4·10^-9 (unidad ``Hz`` o ``s``)."""
    s = str(texto).strip().replace(" ", "").replace("\u03bc", "\u00b5")
    m = re.fullmatch(r"([-+0-9.,/eE]+)([kmuµnpMGT]?)(" + unidad + r")?", s)
    if not m:
        raise error(_m("varias.e.magnitud", texto=_campo(texto), unidad=unidad))
    pref = m.group(2)
    if unidad == "s" and pref == "M":
        raise error(_m("varias.e.prefijo_m"))
    return racional(m.group(1)) * _PREF[pref]


def _fmt(x: Fraction, unidad: str) -> str:
    for p, k in (("G", 10**9), ("M", 10**6), ("k", 10**3), ("", 1), ("m", Fraction(1, 10**3)),
                 ("µ", Fraction(1, 10**6)), ("n", Fraction(1, 10**9)), ("p", Fraction(1, 10**12))):
        if abs(x) >= k or p == "p":
            v = x / k
            return _m("varias.magnitud", v=_dec(v), prefijo=p, unidad=unidad)
    return f"{x} {unidad}"


def _dec(v: Fraction) -> str:
    """Decimal con hasta 6 cifras tras el punto, exacto si termina antes (sin float). Es un
    ``Mensaje`` con el número aparte (truncado) y «…» si sigue."""
    signo = "-" if v < 0 else ""
    v = abs(v)
    ent, resto = divmod(v.numerator, v.denominator)
    cifras = ""
    for _ in range(6):
        if not resto:
            break
        resto *= 10
        d, resto = divmod(resto, v.denominator)
        cifras += str(d)
    aprox = "…" if resto else ""
    return _m("varias.decimal", v=Decimal(f"{signo}{ent}" + (f".{cifras}" if cifras else "")),
              aprox=aprox if cifras else "")


def reloj(frecuencia=None, periodo=None, t_alto=None) -> Resultado:
    if (frecuencia is None) == (periodo is None):
        raise error(_m("varias.e.f_o_t"))
    if frecuencia is not None:
        f = magnitud(frecuencia, "Hz")
        if f <= 0:
            raise error(_m("varias.e.f_positiva"))
        T = 1 / f
    else:
        T = magnitud(periodo, "s")
        if T <= 0:
            raise error(_m("varias.e.t_positivo"))
        f = 1 / T
    res = Resultado(_m("varias.titulo.reloj"), _m("varias.valor.reloj", f=_fmt(f, "Hz"), T=_fmt(T, "s")),
                    [_m("varias.periodo", T=_fmt(T, "s"))])
    res.datos.update(frecuencia=f, periodo=T)
    if t_alto is not None:
        th = magnitud(t_alto, "s")
        if not 0 <= th <= T:
            raise error(_m("varias.e.t_alto"))
        ciclo = th / T
        res.pasos.append(_m("varias.ciclo", ciclo=_campo(ciclo), pct=_dec(ciclo * 100)))
        res.datos["ciclo"] = ciclo
    return verificar(res, f * T == 1, _m("varias.metodo.reloj"))


def frecuencia_maxima(t_pd_reg, t_logica, t_setup, t_cd_reg=None, t_cd_logica=None,
                      t_hold=None) -> Resultado:
    pd, lg, su = (magnitud(x, "s") for x in (t_pd_reg, t_logica, t_setup))
    T = pd + lg + su
    res = Resultado(_m("varias.titulo.fmax"),
                    _m("varias.valor.fmax", T=_fmt(T, "s"), f=_fmt(1 / T, "Hz")))
    res.pasos.append(_m("varias.tclk", pd=_fmt(pd, "s"), lg=_fmt(lg, "s"), su=_fmt(su, "s"),
                        T=_fmt(T, "s")))
    res.pasos.append(_m("varias.fmax", f=_fmt(1 / T, "Hz")))
    res.datos.update(periodo_min=T, fmax=1 / T)
    if None not in (t_cd_reg, t_cd_logica, t_hold):
        cdr, cdl, h = (magnitud(x, "s") for x in (t_cd_reg, t_cd_logica, t_hold))
        holgura = cdr + cdl - h
        res.pasos.append(_m("varias.hold", cd=_fmt(cdr + cdl, "s"), h=_fmt(h, "s"),
                            holgura=_fmt(holgura, "s")))
        res.datos["holgura_hold"] = holgura
        if holgura < 0:
            res.avisos.append(_m("varias.hold_incumple"))
    return verificar(res, T * res.datos["fmax"] == 1, _m("varias.metodo.fmax"))


def ancho_de_banda(ancho_bits, frecuencia, transferencias_por_ciclo=1) -> Resultado:
    w = entero(ancho_bits, _m("varias.que.ancho_bus"), 1)
    f = magnitud(frecuencia, "Hz")
    t = entero(transferencias_por_ciclo, _m("varias.que.transferencias"), 1, 16)
    bps = w * f * t
    res = Resultado(_m("varias.titulo.bus"),
                    _m("varias.valor.bus", bps=_fmt(bps, "bit/s"), Bps=_fmt(bps / 8, "B/s")),
                    [_m("varias.bus", w=w, f=_fmt(f, "Hz"), t=t, bps=_fmt(bps, "bit/s"))])
    res.datos["bps"] = bps
    return verificar(res, bps / (w * t) == f, _m("varias.metodo.bus"))


# -- costes y retardos ---------------------------------------------------------------------------

def transistores(tipo: str, k: int) -> int:
    if tipo == "NOT":
        return 2
    if tipo in ("NAND", "NOR"):
        return 2 * k
    if tipo in ("AND", "OR"):
        return 2 * k + 2
    if tipo in ("XOR", "XNOR"):
        return 12 * (k - 1)
    if tipo in ("OUTPUT", "INPUT", "CONST0", "CONST1"):
        return 0
    if tipo in ("BUFIF1", "BUFIF0", "BUS"):
        raise error(_m("varias.e.triestado", tipo=tipo))
    raise error(_m("varias.e.tipo", tipo=_campo(tipo)))


def costes(elements: dict, wires: list) -> Resultado:
    """Puertas, entradas de puerta y transistores CMOS estimados de un circuito plano."""
    puertas = {g: e for g, e in elements.items() if e["type"] not in ("INPUT", "OUTPUT", "CONST0", "CONST1")}
    entradas = sum(int(e["n"]) for e in puertas.values())
    tr = sum(transistores(e["type"], int(e["n"])) for e in puertas.values())
    por_tipo: dict[str, int] = {}
    for e in puertas.values():
        por_tipo[e["type"]] = por_tipo.get(e["type"], 0) + 1
    res = Resultado(_m("varias.titulo.costes"),
                    _m("varias.valor.costes", p=len(puertas), e=entradas, t=tr))
    res.pasos += [_m("varias.fila", nombre=t, valor=c) for t, c in sorted(por_tipo.items())]
    res.pasos.append(_m("varias.costes.regla"))
    res.datos.update(puertas=len(puertas), entradas=entradas, transistores=tr, por_tipo=por_tipo)
    return verificar(res, entradas == sum(1 for _s, d, _p in wires if d in puertas),
                     _m("varias.metodo.costes"))


def retardo(elements: dict, wires: list, tiempos: dict | None = None,
            contaminacion: dict | None = None, subida: dict | None = None,
            t_estable=None) -> Resultado:
    """Camino crítico (el más lento de entrada a salida) con un retardo por tipo de puerta.

    Con ``contaminacion`` (t_cd por tipo) da también el retardo de contaminación del circuito:
    el camino **más rápido** de una entrada a una salida. Con ``subida`` (t_r por tipo), el
    tiempo de subida de cada salida: el de la puerta que la gobierna. Con ``t_estable`` (y
    t_cd), el periodo mínimo entre cambios de las entradas para que las salidas estén estables
    al menos ese tiempo: t_pd − t_cd + t_estable (la salida deja de ser válida t_cd después
    de un cambio y vuelve a serlo t_pd después)."""
    tiempos = {k: racional(v) for k, v in (tiempos or {}).items()}
    puertas = {g: e for g, e in elements.items() if e["type"] not in ("INPUT", "OUTPUT", "CONST0", "CONST1")}
    src: dict[str, list[str]] = {}
    for s, d, _p in wires:
        src.setdefault(d, []).append(s)

    def t(g):
        if elements[g]["type"] == "BUS":                # unión de buffers: es una red, no retrasa
            return Fraction(0)
        return tiempos.get(elements[g]["type"], Fraction(1))
    llegada: dict[str, Fraction] = {}
    previo: dict[str, str | None] = {}
    pendientes = dict(puertas)
    for g in elements:
        if g not in puertas:
            llegada[g], previo[g] = Fraction(0), None
    while pendientes:
        avance = False
        for g in list(pendientes):
            ins = src.get(g, [])
            if all(i in llegada for i in ins):
                mejor = max(ins, key=lambda i: llegada[i], default=None)
                llegada[g] = (llegada[mejor] if mejor else 0) + t(g)
                previo[g] = mejor
                del pendientes[g]
                avance = True
        if not avance:
            raise error(_m("varias.e.bucle"))
    salidas = [g for g, e in elements.items() if e["type"] == "OUTPUT"] or \
              [g for g in puertas if not any(s == g for s, _d, _p in wires)]
    if not salidas:
        raise error(_m("varias.e.sin_salidas"))
    for o in salidas:
        if elements[o]["type"] == "OUTPUT":
            s = src.get(o, [None])[0]
            llegada[o], previo[o] = (llegada.get(s, Fraction(0)), s)
    fin = max(salidas, key=lambda o: llegada[o])
    camino, x = [], fin
    while x is not None:
        camino.append(x)
        x = previo.get(x)
    camino.reverse()
    total = llegada[fin]
    res = Resultado(_m("varias.titulo.retardo"),
                    _m("varias.valor.retardo", t=_fr(total), camino=" → ".join(camino)))
    res.pasos.append(_m("varias.retardo.tipos",
                        lista=", ".join(f"{k} = {v}" for k, v in tiempos.items())
                        or _m("varias.retardo.uno")))
    res.pasos += [_m("varias.retardo.llega", g=g, t=_fr(llegada[g])) for g in camino]
    res.datos.update(total=total, camino=camino)
    # segundo camino: recorrer todos los caminos (DFS) y quedarse con el mayor
    def peor(g, visit=()):
        if g in visit:
            raise error(_m("varias.e.bucle_corto"))
        if g not in puertas:
            return Fraction(0) if elements[g]["type"] != "OUTPUT" else max(
                (peor(s, visit + (g,)) for s in src.get(g, [])), default=Fraction(0))
        return t(g) + max((peor(s, visit + (g,)) for s in src.get(g, [])), default=Fraction(0))
    ok = len(elements) > 200 or max(peor(o) for o in salidas) == total
    metodo = _m("varias.metodo.retardo")
    if contaminacion is not None:
        tcd = {k: racional(v) for k, v in contaminacion.items()}

        def cd(g):
            if elements[g]["type"] not in tcd:
                raise error(_m("varias.e.falta_tcd", tipo=elements[g]["type"]))
            return tcd[elements[g]["type"]]
        corto: dict[str, Fraction] = {}
        prev_c: dict[str, str | None] = {}

        def minimo(g):                 # camino más corto desde alguna entrada hasta g
            if g in corto:
                return corto[g]
            ins = src.get(g, [])
            if g not in puertas:
                if elements[g]["type"] == "OUTPUT" and ins:
                    corto[g] = minimo(ins[0])
                    prev_c[g] = ins[0]
                else:
                    corto[g], prev_c[g] = Fraction(0), None
                return corto[g]
            mejor = min(ins, key=minimo, default=None)
            corto[g] = (minimo(mejor) if mejor else Fraction(0)) + cd(g)
            prev_c[g] = mejor
            return corto[g]
        rapida = min(salidas, key=minimo)
        t_cd = corto[rapida]
        cam, x = [], rapida
        while x is not None:
            cam.append(x)
            x = prev_c.get(x)
        cam.reverse()
        res.pasos.append(_m("varias.retardo.tcd_tipos",
                            lista=", ".join(f"{k} = {v}" for k, v in tcd.items())))
        res.pasos.append(_m("varias.retardo.contaminacion", camino=" → ".join(cam), t=_fr(t_cd)))
        res.datos.update(t_cd=t_cd, camino_corto=cam)
        res.valor = _m("varias.valor.retardo_cd", t=_fr(total), camino=" → ".join(camino),
                       tcd=_fr(t_cd))

        def mejor_caso(g, visit=()):   # segundo camino: mínimo sobre todos los caminos
            if g in visit:
                raise error(_m("varias.e.bucle_corto"))
            ins = src.get(g, [])
            if g not in puertas:
                return Fraction(0) if elements[g]["type"] != "OUTPUT" else min(
                    (mejor_caso(s, visit + (g,)) for s in ins), default=Fraction(0))
            return cd(g) + min((mejor_caso(s, visit + (g,)) for s in ins), default=Fraction(0))
        ok = ok and (len(elements) > 200 or min(mejor_caso(o) for o in salidas) == t_cd)
        metodo = _m("varias.metodo.retardo_cd")
        if t_estable is not None:
            te = racional(t_estable)
            periodo = total - t_cd + te
            res.pasos.append(_m("varias.retardo.entradas", pd=_fr(total), cd=_fr(t_cd),
                                te=_fr(te), periodo=_fr(periodo)))
            res.datos["periodo_entradas"] = periodo
    if subida is not None:
        tr = {k: racional(v) for k, v in subida.items()}
        sub = {}
        for o in salidas:
            g = src.get(o, [None])[0] if elements[o]["type"] == "OUTPUT" else o
            if g in puertas:
                sub[o] = tr.get(elements[g]["type"])
        res.pasos.append(_m("varias.retardo.subida",
                            lista=", ".join(f"{o}: {v}" for o, v in sub.items())))
        res.datos["subida"] = sub
    return verificar(res, ok, metodo)


# -- convertidor de expresión --------------------------------------------------------------------

def convertir_expresion(texto: str, destino: str = "sop") -> Resultado:
    """SOP/POS canónicas, Σm/ΠM y solo NAND/NOR, con los pasos de DL-0/DL-2."""
    from academic_core.domain.digital.boolean import parse_expr, truth_table
    from academic_core.domain.digital.boolean.canonical import (
        pos_canonica,
        sop_canonica,
    )
    from academic_core.domain.digital.boolean.expr import to_text, variables
    e = parse_expr(texto)
    vs = variables(e)
    if not vs:
        raise error(_m("varias.e.sin_variables"))
    tt = truth_table(e, vs)
    res = Resultado(_m("varias.titulo.convertir", texto=_campo(texto), destino=_campo(destino)), "")
    if destino in ("sop", "pos"):
        out = sop_canonica(tt) if destino == "sop" else pos_canonica(tt)
        res.valor = to_text(out)
    elif destino == "suma":
        res.valor = "Σm(" + ", ".join(map(str, tt.minterms())) + ")"
        out = None
    elif destino == "producto":
        maxs = [i for i in range(1 << len(vs)) if i not in tt.minterms()]
        res.valor = "ΠM(" + ", ".join(map(str, maxs)) + ")"
        out = None
    elif destino in ("nand", "nor"):
        from academic_core.domain.digital.boolean.synth import sintetizar
        s = sintetizar(list(vs), list(tt.minterms()), [], objetivo=destino)
        res.pasos += [_m("varias.fila", nombre=p.descripcion, valor=to_text(p.expr)) for p in s.pasos]
        out = None
        f_red = s.red.exprs()
        salida = s.red.salida if hasattr(s.red, "salida") else list(f_red)[-1]
        res.valor = to_text(f_red[salida])
        res.pasos.append(s.explicacion().splitlines()[-1] if s.informe else "")
        res.datos["sintesis"] = s
    else:
        raise error(_m("varias.e.destino"))
    res.pasos.insert(0, _m("varias.convertir.vars", vs=", ".join(vs),
                           mins=str(list(tt.minterms()))))
    if out is not None:
        ok = truth_table(out, vs).minterms() == tt.minterms()
    elif destino in ("nand", "nor"):
        ok = truth_table(f_red[salida], vs).minterms() == tt.minterms()
    else:
        ok = True
    return verificar(res, ok, _m("varias.metodo.convertir"))


__all__ = [
    "REDONDEOS",
    "ancho_de_banda",
    "coma_fija",
    "convertir_expresion",
    "costes",
    "dimensionado",
    "formato_minimo",
    "frecuencia_maxima",
    "fx_operacion",
    "logica",
    "magnitud",
    "memoria",
    "reloj",
    "retardo",
    "tamanos",
    "transistores",
]
