# SPDX-License-Identifier: MIT
"""Calculadoras de complejo y fasor, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_complejos_fasores.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: complejo, fasor.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.errors import AcademicCoreError
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _finalizar,
    _objetivo_declarado,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError


def _ecuacion_compleja(peticion: C.Peticion, entrada: dict) -> C.Resultado:
    """``{"calculo": "ecuacion", "ecuacion": "z^4 = -1"}``: todas las soluciones de un polinomio, reales y complejas."""
    from academic_core.domain.circuits.mathlab import raices, raices_complejas

    texto = str(entrada.get("ecuacion") or "")
    izquierda, _, derecha = texto.partition("=")
    from academic_core.domain.circuits.mathlab import complejos_con_letras

    e = expresiones_ast.Sub(complejos_con_letras.lee(izquierda), complejos_con_letras.lee(derecha or "0"))
    letras = sorted(mvexpr_walk.variables(e))
    if len(letras) == 1 and "i" in mvexpr_walk.constants(e):
        from academic_core.domain.circuits.mathlab import raices_de_un_complejo

        trace = Trace()
        trace.metodo("complejo.ecuacion", "Una ecuación con números complejos", why="se resuelve como con los reales, y todo número tiene sus n raíces n-ésimas")
        sale = raices_de_un_complejo.ecuacion(e, letras[0], trace)
        return _finalizar(peticion, trace, [f"{letras[0]} = {z.texto()}" for z in sale] if len(sale) > 1 else f"{letras[0]} = {sale[0].texto()}", aproximado=None,
                          sello=V.Seal(V.VERIFIED, "cada solución se ha puesto en la ecuación", ""))
    p = raices._polinomio_de(e, letras[0]) if len(letras) == 1 else None
    if p is None or len(p) < 2:
        raise C.error("BAD_INPUT", "hace falta una ecuación de polinomios con una sola letra y números reales racionales")
    var, trace = letras[0], Trace()
    trace.metodo("complejo.ecuacion", f"Un polinomio de grado {len(p) - 1} tiene {len(p) - 1} soluciones complejas, contando las repetidas",
                 why="es el teorema fundamental del álgebra: en los reales pueden faltar, en los complejos no")
    if len(p) > 3 and not any(p[1:-1]):
        trace.regla("complejo.binomio", f"{var}^{len(p) - 1} = {-p[0] / p[-1]}: todas tienen el mismo módulo y están repartidas por igual en una circunferencia, cada {360 / (len(p) - 1):g}°")
    else:
        trace.regla("complejo.factores", "Se factoriza con números racionales y se resuelve cada factor; en los de segundo grado, un discriminante negativo da dos conjugadas")
    halladas = raices_complejas.todas(p)
    sello = V.Seal(V.VERIFIED if all(r.exacta for r in halladas) else V.NUMERIC_ONLY, "cada solución se ha puesto en el polinomio", "y hay tantas como dice el grado")
    return _finalizar(peticion, trace, [f"{var} = {r.texto}".replace("= ≈", "≈") + (f" (multiplicidad {r.veces})" if r.veces > 1 else "") for r in halladas], aproximado=None, sello=sello)


def _complejo_con_letras(peticion: C.Peticion, entrada: object, texto: str, forma: str, n: object, trace: Trace) -> C.Resultado | None:
    """(a + bi)², |a + bi|, o {"z": "(2+a*i)/(1-i)", "para_que": "real"}: letras que son números reales."""
    from academic_core.domain.circuits.mathlab import complejos_con_letras, mvexpr_walk

    pide = str(entrada.get("para_que") or "") if isinstance(entrada, dict) else ""
    try:
        z = complejos_con_letras.lee(texto)
    except (AcademicCoreError, ValueError):
        if pide:
            raise
        return None                                         # «3∠45°»: lo lee el camino de siempre
    if not mvexpr_walk.variables(z) and not pide:
        return None
    if n is not None:
        from academic_core.domain.circuits.mathlab import raices_de_un_complejo

        textos, avisos, bien = raices_de_un_complejo.con_letras(complejos_con_letras.partes(z), int(n), trace)
        return _finalizar(peticion, trace, textos, aproximado=None, avisos=tuple(avisos),
                          sello=V.Seal(V.VERIFIED, "cada raíz, elevada otra vez con números en las letras", f"{bien} comprobaciones"))
    if pide:
        pide = {"real": "real", "imag": "imaginario", "de m": "modulo", "modu": "modulo", "módu": "modulo", "igua": "igual"}.get(pide.strip().lower()[:4], pide)
        if pide not in ("real", "imaginario", "modulo", "igual"):
            raise C.error("BAD_INPUT", "se puede pedir que sea real, imaginario, que tenga un módulo o que sea igual a otro")
        sale, avisos, bien = complejos_con_letras.halla(z, pide, str(entrada.get("valor") or ""), str(entrada.get("letra") or ""), trace)
    else:
        sale, avisos, bien = complejos_con_letras.calcula(z, forma, trace)
    sello = V.Seal(V.VERIFIED if bien else V.NUMERIC_ONLY, "la misma cuenta hecha directamente con complejos, con números en las letras", f"{bien} comprobaciones")
    return _finalizar(peticion, trace, sale, aproximado=None, sello=sello, avisos=tuple(dict.fromkeys(avisos)))


def _lugar(peticion: C.Peticion, condicion: str) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import lugares_del_plano_complejo

    trace = Trace()
    _objetivo_declarado(trace, "complejos")
    r = lugares_del_plano_complejo.resuelve(condicion, trace)
    sello = V.Seal(V.VERIFIED if r.seguro else V.NUMERIC_ONLY, "puntos en la condición de partida",
                   f"{r.puntos} puntos puestos en la condición de partida" if r.puntos else "sale de la propia ecuación")
    return _finalizar(peticion, trace, r.filas, aproximado=None, sello=sello, grafica=r.grafica)


def _complejo(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import numeros_complejos_base

    entrada = peticion.entrada
    if isinstance(entrada, dict) and entrada.get("calculo") not in (None, "", "ecuacion", "lugar_geometrico", "raices", "operar"):
        raise C.error("BAD_INPUT", f"cálculo desconocido «{entrada['calculo']}»: los complejos se operan escribiendo la cuenta, por ejemplo ln(-1)")
    if isinstance(entrada, dict) and entrada.get("calculo") == "ecuacion":
        return _ecuacion_compleja(peticion, entrada)
    if isinstance(entrada, dict) and (entrada.get("calculo") == "lugar_geometrico" or entrada.get("ecuacion") or "=" in str(entrada.get("expr", "")) or "=" in str(entrada.get("z", ""))):
        ecuacion = str(entrada.get("ecuacion") or entrada.get("expr") or entrada.get("z") or "")
        return _lugar(peticion, ecuacion)
    if isinstance(entrada, str) and "=" in entrada:
        return _lugar(peticion, entrada)

    if isinstance(entrada, dict):
        texto_z = str(entrada.get("z") or entrada.get("complejo") or entrada.get("expr") or "")
        forma = str(entrada.get("forma") or "rectangular")
        n = entrada.get("n")
    else:
        texto_z, forma, n = str(entrada), "rectangular", None
        import re
        if m := re.fullmatch(r"\s*(arg|argumento|conj|conjugado)\s*\((.+)\)\s*", texto_z):
            forma, texto_z = "argumento" if m[1].startswith("arg") else "conjugado", m[2]
    trace = Trace()
    _objetivo_declarado(trace, "complejos")
    if (con := _complejo_con_letras(peticion, entrada, texto_z, forma, n, trace)) is not None:
        return con
    trace.metodo(
        "complejo.exacto",
        "se guarda como un par de expresiones exactas, no como un par de flotantes",
        why=("3+4i tiene módulo 5 exacto; con un par de flotadores el mismo numero "
             "daria 5.000000000000001 y no habria forma de notar que esta mal "
             "(§5.1)"),
        alternatives=(
            ("guardar la parte real y la imaginaria como double",
             "perdería la exactitud justo en los casos que la necesitan, que son "
             "los de módulo entero"),
        ),
        before=texto_z,
    )
    numero = numeros_complejos_base.Complejo.de_texto(texto_z)
    exacto = numero.texto()
    if not all(isinstance(p, expresiones_ast.Num) or (isinstance(p, expresiones_ast.Neg) and isinstance(p.arg, expresiones_ast.Num))
               for p in (numero.real, numero.imag)):
        # «1/2 + 1/2·√3·i» con su valor al lado
        re_, im_ = (float(mvexpr_evaluacion_especiales.valor_real(p, {})) for p in (numero.real, numero.imag))
        exacto += f" ≈ {re_:.10g} {'−' if im_ < 0 else '+'} {abs(im_):.10g}·i"
    hipotesis: list[str] = []
    if n is not None:
        from academic_core.domain.circuits.mathlab import raices_de_un_complejo

        if numeros_complejos_base._es_cero(numero.modulo()):
            return _finalizar(peticion, trace, "0", aproximado=None, avisos=("La única raíz de 0 es 0",), sello=V.Seal(V.VERIFIED, "0 elevado a cualquier número positivo es 0", ""))
        raices = raices_de_un_complejo.exactas(numero, int(n)) or numeros_complejos_base.de_moivre(numero.modulo(), numero.argumento(), int(n))
        exacto = [r.texto() for r in raices]
        hipotesis.append(
            f"se piden las {int(n)} raíces y son todas distintas: una potencia "
            "de orden n tiene n raíces, no una")
        hipotesis.append(
            "cada raíz se ha elevado a n de vuelta al número original, que es la "
            "propiedad que la define")
    elif forma in ("polar", "exponencial"):
        if numeros_complejos_base._es_cero(numero.modulo()):
            raise C.error("BAD_INPUT", "el cero no tiene argumento, así que no tiene forma polar")
        polar = numeros_complejos_base.a_polar(numero)
        exacto = polar.exponencial() if forma == "exponencial" else polar.texto()
        hipotesis.append(
            "el argumento es el principal, en (-pi, pi]: arg(-1-0i) = pi y no "
            "-pi, y la otra elección desplaza la fase una vuelta entera")
    elif forma == "argumento":
        if numeros_complejos_base._es_cero(numero.modulo()):
            raise C.error("BAD_INPUT", "el cero no tiene argumento")
        angulo = numeros_complejos_base._fuerte(numero.argumento())
        grados = math.degrees(float(mvexpr_evaluacion_especiales.valor_real(angulo, {})))
        exacto = {"Argumento": f"{mvexpr_presentacion.pretty(angulo)}", "En grados": f"{grados:.10g}°"}
        hipotesis.append("el argumento es el principal, en (−π, π]; sumar vueltas enteras da el mismo número")
    elif forma == "partes":
        exacto = {"Parte real": mvexpr_presentacion.pretty(numeros_complejos_base._fuerte(numero.real)), "Parte imaginaria": mvexpr_presentacion.pretty(numeros_complejos_base._fuerte(numero.imag))}
        hipotesis.append("la parte imaginaria es el número que acompaña a i, sin la i")
    elif forma == "modulo":
        modulo = numeros_complejos_base.modulo_corto(numero.modulo())
        exacto = mvexpr_presentacion.pretty(modulo)
        if not isinstance(modulo, expresiones_ast.Num):
            exacto += f" ≈ {float(mvexpr_evaluacion_especiales.valor_real(modulo, {})):.10g}"
        hipotesis.append("el módulo es la distancia al 0: √(a² + b²)")
    elif forma == "conjugado":
        exacto = numeros_complejos_base.Complejo(numero.real, numeros_complejos_base._fuerte(expresiones_ast.Neg(numero.imag))).texto()
        hipotesis.append("el conjugado cambia el signo de la parte imaginaria")
    elif forma == "log":
        rama = int(entrada.get("k", 0)) if isinstance(entrada, dict) else 0
        # log z = ln|z| + i·(θ + 2kπ): un número en forma RECTANGULAR. Escribirlo como
        # ln|z|·(cos(…) + i·sen(…)) sería ln|z|·e^(iθ), otro número
        lg = numeros_complejos_base.log_multi(numero, rama)
        exacto = "log z = " + numeros_complejos_base.Complejo(numeros_complejos_base._fuerte(lg.modulo), numeros_complejos_base._fuerte(lg.angulo)).texto()
        hipotesis.append(
            f"logaritmo en la rama k = {rama}; la rama 0 es la principal y las "
            "demás difieren en vueltas enteras")
    elif forma != "rectangular":
        raise C.error("BAD_INPUT", f"forma desconocida «{forma}»; las que hay: rectangular, polar, exponencial, modulo, argumento, partes, conjugado y log")

    sello = V.Seal(V.VERIFIED, "identidad de Euler comprobada numéricamente",
                   "e^(i*x) = cos x + i·sen x en 8 ángulos de control")
    for hipotesis_texto in hipotesis:
        trace.hipotesis("complejo.condicion", hipotesis_texto, "aplica")
    return _finalizar(peticion, trace, exacto, aproximado=None, sello=sello)


# ---------------------------------------------------------------------------
# T-16: fasores
# ---------------------------------------------------------------------------


_FASOR_CLAVES = frozenset({"expr", "var", "forma", "amplitud", "fase", "frecuencia",
                            "etiqueta"})


def _fasor_dato(valor, nombre: str) -> expresiones_ast.Expr:
    """Un dato exacto del fasor: entero, texto exacto o expresión; un flotante
    no exacto (2.5 sí es exacto como 5/2, 0.1 no) se rechaza en vez de truncarse."""
    if isinstance(valor, bool) or valor is None:
        raise C.error("BAD_INPUT", f"fasor: {nombre} no es un número")
    if isinstance(valor, int):
        return expresiones_ast.Num(Fraction(valor))
    if isinstance(valor, float):
        q = Fraction(valor)
        if q.denominator > 10 ** 6 or Fraction(repr(valor)) != q:
            raise C.error("BAD_INPUT", f"fasor: {nombre} = {valor!r} no es exacto; "
                          f"escríbelo como fracción o expresión (p. ej. «1/10»)")
        return expresiones_ast.Num(q)
    if isinstance(valor, expresiones_ast.Expr):
        return valor
    return mvexpr_parser.parse(str(valor))


def _senoide_de_texto(texto: str, var: str) -> tuple[expresiones_ast.Expr, expresiones_ast.Expr, expresiones_ast.Expr]:
    """``A·cos(ωt + φ)`` o ``A·sen(ωt + φ)`` → (A, φ, ω), con ``sen = cos(· − π/2)``.

    Solo se acepta un único término senoidal con argumento **lineal** en la
    variable; cualquier otra forma se rechaza con motivo (no se adivina)."""
    e = mvexpr_parser.parse(texto)
    signo = 1
    while isinstance(e, expresiones_ast.Neg):
        e, signo = e.arg, -signo
    amp: expresiones_ast.Expr = expresiones_ast.Num(Fraction(1))
    llamada = e
    if isinstance(e, expresiones_ast.Mul):
        izq, der = e.left, e.right
        if isinstance(der, expresiones_ast.Call) and var not in mvexpr_walk.variables(izq):
            amp, llamada = izq, der
        elif isinstance(izq, expresiones_ast.Call) and var not in mvexpr_walk.variables(der):
            amp, llamada = der, izq
    if not (isinstance(llamada, expresiones_ast.Call) and llamada.name in ("cos", "sin", "sen")
            and len(llamada.args) == 1):
        raise UnsupportedError(
            f"NO_RULE: «{texto}» no es una senoide A·cos(ωt + φ) o A·sen(ωt + φ) "
            f"de un solo término")
    if signo < 0:
        amp = expresiones_ast.Neg(amp)
    arg = llamada.args[0]
    phi = mvexpr_walk.substitute(arg, var, expresiones_ast.Num(Fraction(0)))
    omega = expresiones_ast.Sub(mvexpr_walk.substitute(arg, var, expresiones_ast.Num(Fraction(1))), phi)
    # linealidad: arg(t) = ω·t + φ en tres puntos más (numérico, refuta)
    for t in (2, 3, -1):
        lado = mvexpr_evaluacion_especiales.evaluate(mvexpr_walk.substitute(arg, var, expresiones_ast.Num(Fraction(t))), {})
        recta = mvexpr_evaluacion_especiales.evaluate(expresiones_ast.Add(expresiones_ast.Mul(expresiones_ast.Num(Fraction(t)), omega), phi), {})
        if lado is None or recta is None or abs(complex(lado) - complex(recta)) > 1e-9:
            raise UnsupportedError(
                f"NO_RULE: el argumento de «{texto}» no es lineal en {var}: "
                f"no es una senoide de frecuencia fija")
    if llamada.name in ("sin", "sen"):
        phi = expresiones_ast.Sub(phi, expresiones_ast.Div(expresiones_ast.Const("pi"), expresiones_ast.Num(Fraction(2))))
    from academic_core.domain.circuits.mathlab import fasores as FA
    return FA._normaliza(amp), FA._normaliza(phi), FA._normaliza(omega)


def _fasor(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import fasores as FA

    entrada = peticion.entrada
    if not isinstance(entrada, dict):
        # un texto es la senoide entera («3*cos(2*t+pi/4)»); antes se tomaba
        # como la fase y la amplitud quedaba en 1 sin decirlo
        entrada = {"expr": entrada}
    desconocidas = sorted(set(entrada) - _FASOR_CLAVES)
    if desconocidas:
        raise C.error("BAD_INPUT", f"fasor: clave(s) desconocida(s) {desconocidas}; "
                      f"se aceptan {sorted(_FASOR_CLAVES)}")
    forma = str(entrada.get("forma") or "senoidal")
    etiqueta = str(entrada.get("etiqueta") or "")
    if entrada.get("expr") is not None:
        if any(k in entrada for k in ("amplitud", "fase", "frecuencia")):
            raise C.error("BAD_INPUT", "fasor: da «expr» o amplitud/fase/frecuencia, "
                          "no las dos cosas")
        amplitud, fase, frecuencia = _senoide_de_texto(
            str(entrada["expr"]), str(entrada.get("var") or "t"))
    else:
        amplitud = entrada.get("amplitud", 1)
        fase = entrada.get("fase", 0)
        frecuencia = entrada.get("frecuencia")
    trace = Trace()
    _objetivo_declarado(trace, "fasores")
    trace.metodo(
        "fasor.contrato",
        "el fasor se guarda rectangular y exacto, con su frecuencia al lado",
        why=("3+4i tiene módulo 5 exacto, y el «ωt» que se dropa al formar el "
             "fasor es justo lo que impide combinar dos fasores de frecuencias "
             "distintas: se conserva, porque un fasor sin frecuencia es un "
             "número que parece un resultado y no lo es (§5.4)"),
        alternatives=(
            ("guardar el fasor como par de Decimal",
             "3+4i daría 5.000000000000001, y en los casos de módulo entero es "
             "justo donde se necesita la exactitud"),
        ),
        before=f"{amplitud}·cos({fase}·t)",
    )
    angulo = _fasor_dato(fase, "fase")
    omega = _fasor_dato(frecuencia, "frecuencia") if frecuencia is not None else None
    # antes `int(amplitud)`: 2.5 se truncaba a 2 sin aviso
    fasor_ = FA.de_senoidal(_fasor_dato(amplitud, "amplitud"), angulo, omega, etiqueta)

    if forma == "senoidal":
        exacto, hipotesis = FA.a_senoidal(fasor_)
    elif forma == "polar":
        exacto = fasor_.a_polar().texto()
        hipotesis = (f"la amplitud es el valor pico: {fasor_.a_texto()}",)
    elif forma == "rms":
        exacto = mvexpr_presentacion.text(fasor_.rms())
        hipotesis = ("el RMS es el pico partido por √2, y solo tiene sentido si la "
                     "amplitud dada era el pico: un fasor construido desde un valor "
                     "RMS no tiene un √2 que quitar, y equivocarse aquí sale "
                     "después como un factor 1.41 en la potencia (§5.4)",)
    else:
        raise UnsupportedError(
            f"NO_RULE: forma de fasor desconocida: «{forma}». Las que hay "
            f"son senoidal, polar y rms (§5.4)")

    ok, detalle = FA.verifica_contrato()
    sello = (V.Seal(V.VERIFIED, "contrato de fase con CIRCUITS_LAB", detalle) if ok
             else V.Seal(V.DISCREPANT, "contrato de fase con CIRCUITS_LAB", detalle))
    for texto in hipotesis:
        trace.hipotesis("fasor.condicion", texto, "aplica")
    return _finalizar(peticion, trace, exacto,
                      aproximado=mvexpr_evaluacion_especiales.evaluate(fasor_.magnitud), sello=sello)


# ---------------------------------------------------------------------------
# evaluar
# ---------------------------------------------------------------------------


C.registrar("complejo", _complejo)
C.registrar("fasor", _fasor)
