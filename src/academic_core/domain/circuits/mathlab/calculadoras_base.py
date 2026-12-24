# SPDX-License-Identifier: MIT
"""Calculadoras de helpers compartidos de las calculadoras, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_base.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: con_discrepancia, pliega_constante.
"""

from __future__ import annotations

import dataclasses
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _expr(entrada: object) -> mx.Expr:
    if isinstance(entrada, mx.Expr):
        return entrada
    if isinstance(entrada, str):
        e = mx.parse(entrada)
        for nodo in mx._walk(e):
            if isinstance(nodo, mx.Div) and mx.exact_value(nodo.right) == 0:
                # «1/0» llegaba hasta un Fraction(1, 0) o un resultado vacío
                raise C.error("BAD_INPUT", f"división por cero en «{entrada}»")
        return e
    raise C.error("BAD_INPUT", "se esperaba una expresión o su texto")


def _diccionario(entrada: object, que: str) -> dict:
    """La entrada, o un rechazo con motivo si no es un diccionario.

    Sin esto, una calculadora que hace ``e.get(...)`` sobre lo que le llega
    responde a ``None`` con un ``AttributeError`` interno. Eso es un bug, no
    una petición mala: el estudiante ve un error de Python en vez de lo que
    debería escribir. Lo encontró ``pulido.audita_robustez`` (2026-10-09),
    que alimenta basura a las 80 operaciones.
    """
    if not isinstance(entrada, dict):
        raise C.error(
            "BAD_INPUT",
            f"«{que}» necesita un diccionario con sus datos; se recibió "
            f"{type(entrada).__name__}")
    return entrada


def _ent_campo(valor: object, que: str) -> int:
    """``int(valor)`` o un rechazo con motivo (no un ``TypeError`` interno)."""
    try:
        return int(valor)  # type: ignore[call-overload]
    except (TypeError, ValueError) as exc:
        raise C.error("BAD_INPUT", f"«{que}» debe ser un entero; se recibió {valor!r}") from exc


def _num_campo(valor: object, que: str) -> float:
    """``float(valor)`` o un rechazo con motivo (no un ``TypeError`` interno)."""
    try:
        return float(valor)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise C.error("BAD_INPUT", f"«{que}» debe ser un número; se recibió {valor!r}") from exc


def _actividades(acts: object) -> list[dict]:
    """Lista de actividades (diccionarios) para CPM/PERT, o un rechazo con motivo."""
    if isinstance(acts, dict):
        acts = [{"id": k, **v} if isinstance(v, dict) else v for k, v in acts.items()]
    if not isinstance(acts, list) or not all(isinstance(a, dict) for a in acts):
        raise C.error("BAD_INPUT", "las actividades deben ser una lista de diccionarios "
                      "con «id», «duracion» y «predecesoras»")
    return acts


def _expresion_de(entrada: object, *claves: str) -> mx.Expr:
    """The expression of a request, whether it is given bare or in a mapping.

    ``derivar`` accepts ``"x^2"``, ``{"expr": "x^2"}`` and
    ``{"integrando": "x^2"}``; the caller should not have to care which.
    """
    if isinstance(entrada, dict):
        for clave in claves:
            if clave in entrada:
                return _expr(entrada[clave])
        raise C.error(
            "BAD_INPUT",
            f"falta {' o '.join(claves)} en la petición; se esperaba una de esas claves",
        )
    return _expr(entrada)


def _exacto_legible(valor: object) -> object:
    """Render an exact result as something readable, not a raw dataclass repr.

    ``Resultado.exacto`` is a value, and ``Como_texto`` prints it; a raw
    ``Add(left=Add(...))`` would be useless to a student. A single expression is
    printed in Unicode notation; a mapping keeps its keys as variable names.
    """
    if isinstance(valor, dict):
        return {k: _exacto_legible(v) for k, v in valor.items()}
    if isinstance(valor, mx.Expr):
        return mx.pretty(valor)
    return valor


def _objetivo_declarado(traza: Trace, nombre: str) -> None:
    """Write an engine objective's declared method into the trajectory (T-20).

    The four objectives that used to live in the modules that need them —
    ``derivar``, ``integrar``, ``complejos`` and ``fasores`` — are declared in
    ``trig_motor_reglas.OBJETIVOS`` with the same discipline as the eight rewrite ones: a
    written «por qué este método» and a named second path. This is what puts
    them in front of the student, because a declaration nobody reads is a
    declaration in a file.

    The step is emitted at ``resumen`` level, so it costs nothing at the other
    two and is still there when someone asks «why this method».
    """
    from academic_core.domain.circuits.mathlab import trig_motor_reglas

    objetivo = trig_motor_reglas.objetivo(nombre)
    traza.metodo(
        f"objetivo.{objetivo.nombre}",
        objetivo.porque[:120],
        why=objetivo.porque,
        alternatives=(
            (f"call it without naming the objective ({objetivo.procede_de})",
             "the method is then the only thing that happened and nothing says "
             "which one it was, nor whether anyone checked it (§5.2)"),
        ),
        before=f"objetivo declarado en {objetivo.procede_de}",
    )
    traza.verificacion(
        f"objetivo.{objetivo.nombre}.verifica", objetivo.verifica,
        after=("por derivación" if objetivo.verifica.startswith("se deriva")
               else "declarado"),
    )


def _finalizar(peticion: C.Peticion, traza: Trace, exacto, *,
               aproximado=None, error=None, sello: V.Seal, grafica=None,
               avisos: tuple[str, ...] = (), expr: mx.Expr | None = None) -> C.Resultado:
    traza.level = peticion.nivel
    peticion.limites.validar(len(traza), 0)
    hipotesis = tuple(traza.hypotheses())
    convenciones = peticion.convenciones
    for linea in convenciones.as_lines():
        traza.convencion(f"convencion.{linea.split('=')[0].strip()}", linea)
    if sello.verdict == V.DISCREPANT:
        traza.verificacion(
            "verificacion.discrepa",
            "el segundo camino no coincide: el resultado no se da por bueno",
            after=sello.detail,
        )
    elif sello.verdict == V.VERIFIED:
        traza.verificacion("verificacion.ok", sello.method, after=sello.detail)
    else:
        traza.verificacion("verificacion.numerico", sello.method, after=sello.detail)
    return C.Resultado(
        operacion=peticion.operacion,
        exacto=_exacto_legible(exacto),
        # «expr»: la expresión que acompaña a un resultado escrito como texto, para
        # poder enviarla a otra calculadora (§8.1)
        exacto_expr=expr if expr is not None else exacto if isinstance(exacto, mx.Expr)
        or (isinstance(exacto, dict) and all(isinstance(v, mx.Expr)
                                             for v in exacto.values()))
        else None,
        aproximado=aproximado,
        error_acotado=error,
        cifras=peticion.cifras,
        traza=traza,
        sello=sello,
        grafica=grafica,
        convenciones=convenciones,
        hipotesis=hipotesis,
        version=C.CONTRACT_VERSION,
        avisos=avisos,
    )



def _sello_teorema(trace: Trace, res_t, metodo: str) -> V.Seal:
    """Vuelca hipótesis y pasos de un teorema en la traza y traduce su sello.

    «no_aplicable» no es una discrepancia: las hipótesis se comprobaron y
    fallan, así que el teorema no garantiza nada (⚠). «invalido» significa
    que el cálculo no pudo hacerse y se devuelve como error de entrada.
    """
    if res_t.sello == "invalido":
        # el detalle puede traer el texto de una excepción interna: se acota
        detalle = "; ".join(h.detalle[:160] for h in res_t.hipotesis
                            if not h.cumplida and h.detalle)
        raise C.error("BAD_INPUT", f"{res_t.tesis}" + (f": {detalle}" if detalle else ""))
    for h in res_t.hipotesis:
        trace.hipotesis(h.enunciado, h.detalle or h.enunciado,
                        "cumplida" if h.cumplida else "no cumplida")
    for p in res_t.pasos:
        trace.regla(p.regla or p.titulo, p.antes or p.titulo,
                    after=p.despues, why=p.justificacion)
    if res_t.sello == "verificado":
        return V.Seal(V.VERIFIED, metodo, res_t.teorema)
    if res_t.sello == "solo_numerico":
        return V.Seal(V.NUMERIC_ONLY, f"{metodo} (solo con tolerancia numérica)", res_t.teorema)
    if res_t.sello == "no_aplicable":
        return V.Seal(V.NUMERIC_ONLY, "hipótesis no cumplidas: el teorema no garantiza la tesis",
                      res_t.teorema)
    return V.Seal(V.DISCREPANT, "la comprobación por un segundo camino no coincide",
                  res_t.teorema)

def con_discrepancia(funcion):
    """Un ``DISCREPANT`` lanzado por el segundo camino de un módulo de dominio se
    devuelve como sello «discrepa», no como excepción (§5.3: el resultado se informa
    como no correcto y el consumidor decide; un error rompería la llamada como si la
    petición estuviera mal escrita). Antes, ML-8 lo lanzaba (2026-10-07)."""
    import functools

    from academic_core.errors import ValidationError as _VE

    @functools.wraps(funcion)
    def envoltura(peticion: C.Peticion) -> C.Resultado:
        try:
            return funcion(peticion)
        except _VE as exc:
            texto = str(exc)
            if not texto.startswith("DISCREPANT"):
                raise
            traza = Trace()
            traza.aviso("verificacion.discrepa_dominio", texto)
            return _finalizar(peticion, traza, "el segundo camino no coincide: no se da "
                                               "ningún valor por bueno",
                              sello=V.Seal(V.DISCREPANT, "segundo camino", texto),
                              avisos=(texto,))
    return envoltura


# ---------------------------------------------------------------------------
# derivar
# ---------------------------------------------------------------------------


def _es_constante(f: mx.Expr, vars_) -> bool:
    try:
        from academic_core.domain.circuits.mathlab import polinomios_multivariables as _P

        return not (mx.variables(_P.to_expr(_P.as_poly(f))) & set(vars_))
    except Exception:  # noqa: BLE001
        return False


def _real_exacto(texto, que: str) -> mx.Expr:
    """Un número del enunciado (``2``, ``pi/2``, ``sqrt(3)``) como expresión cerrada.

    Un extremo o un centro con letras (``a = x^2``) no es un número: antes llegaba
    como ``None`` hasta un ``float()`` o una comparación y saltaba un TypeError
    (barrido de 2026-10-07); ahora se rechaza diciendo qué falla."""
    e = _expr(str(texto))
    libres = mx.variables(e)
    if libres:
        try:
            from academic_core.domain.circuits.mathlab import polinomios_multivariables as _P

            normal = _P.to_expr(_P.as_poly(e))       # «x − x» es 0, no tiene x
            if not mx.variables(normal):
                e, libres = normal, set()
        except Exception:  # noqa: BLE001
            pass
    if libres:
        raise C.error("BAD_INPUT", f"{que} «{texto}» no es un número (tiene "
                                   f"{', '.join(sorted(libres))})")
    v = mx.valor_real(e, {})
    if v is None:
        raise C.error("BAD_INPUT", f"{que} «{texto}» no es un número real")
    return e


def _una_variable(f: mx.Expr, var: str, que: str = "la función") -> None:
    """Las operaciones de una variable no admiten letras sin valor (``k·x``)."""
    sobran = mx.variables(f) - {var}
    if sobran:
        raise C.error("BAD_INPUT", f"{que} tiene letras sin valor ({', '.join(sorted(sobran))}); "
                                   f"esta operación es de una sola variable ({var}): dales un "
                                   "valor o usa la operación con parámetro")


def _presentable(e: mx.Expr, trace: Trace, profunda: bool = False) -> mx.Expr:
    """The result as a student should read it: ``2·x`` and not ``2·x¹``.

    The rules write what they apply — ``cos(2x)·2·1`` is the chain rule with the
    derivative of ``2x`` still visible — and that belongs in the steps, which keep
    it. The ANSWER is folded to its exact normal form, and only if the folded one
    agrees with the raw one at seeded points: a presentation step may never change
    the value it presents.
    """
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import trig_motor_reglas

    candidatas = []
    try:
        candidatas.append(trig_motor_reglas.simplify(P.to_expr(P.as_poly(trig_motor_reglas.simplify(e)))))
    except Exception:  # noqa: BLE001 - the raw form is still the right answer
        pass
    if profunda and len(mx.text(e)) <= 400:
        try:
            from academic_core.domain.circuits.mathlab import multiple_integrando

            candidatas.append(multiple_integrando._limpio(e))
        except Exception:  # noqa: BLE001
            pass
    variables = sorted(mx.variables(e))
    if len(variables) == 1:
        # a rational function reads best as ONE quotient: 2·x/(x² + 1), and not
        # 2·1/(x² + 1)·x, which is the ring's polynomial-in-an-atom form
        try:
            razon = P.as_ratio(e, variables[0])
            if razon is not None:
                candidatas.append(mx.Div(P.to_expr(razon.numerator),
                                         P.to_expr(razon.denominator))
                                  if not razon.is_constant_ratio()
                                  else P.to_expr(razon.numerator))
        except Exception:  # noqa: BLE001
            pass
    if profunda:
        from academic_core.domain.circuits.mathlab import factores_juntos

        candidatas += [_sin_ceros(c) for c in (e, *candidatas)]
        candidatas += [factores_juntos.junta(c) for c in (e, *candidatas)]
    validas = [c for c in candidatas if mx.text(c) != mx.text(e)
               and V.numeric_agreement(c, e)[0]]
    if not validas:
        return e
    plegada = min(validas, key=lambda c: len(mx.text(c)))
    if len(mx.text(plegada)) > len(mx.text(e)):
        return e
    trace.cambio("presentacion.simplificada", "se presenta la forma simplificada",
                 before=mx.text(e), after=mx.text(plegada),
                 why=("los pasos conservan la forma en que la regla la escribe; el "
                      "resultado se da plegado, comprobado igual en puntos sembrados"),
                 latex=LX.paso(e, plegada, relacion=LX.IGUAL))
    return plegada


def _sin_ceros(e: mx.Expr) -> mx.Expr:
    """Quita los «+ 0» que deja la derivada de una constante, también dentro de productos y cocientes."""
    if not dataclasses.is_dataclass(e):
        return e
    cambios = {}
    for campo in dataclasses.fields(e):
        v = getattr(e, campo.name)
        if isinstance(v, mx.Expr):
            cambios[campo.name] = _sin_ceros(v)
        elif isinstance(v, tuple) and v and all(isinstance(w, mx.Expr) for w in v):
            cambios[campo.name] = tuple(_sin_ceros(w) for w in v)
    e = dataclasses.replace(e, **cambios) if cambios else e
    cero = mx.Num(Fraction(0))
    if isinstance(e, (mx.Add, mx.Sub)) and e.right == cero:
        return e.left
    return e.right if isinstance(e, mx.Add) and e.left == cero else e


def _real(value: complex | None) -> float:
    if value is None or value != value:
        return float("nan")
    return value.real


def _con_letras(datos) -> bool:
    if isinstance(datos, (list, tuple)):
        return any(_con_letras(d) for d in datos)
    if isinstance(datos, str):
        try:
            return bool(mx.variables(mx.parse(datos)))
        except Exception:  # noqa: BLE001 - lo rechazará la vía numérica con su mensaje
            return False
    return False


def _saca_signo(e: mx.Expr) -> tuple[int, mx.Expr]:
    if isinstance(e, mx.Neg):
        s_, x = _saca_signo(e.arg)
        return -s_, x
    if isinstance(e, mx.Num) and e.value < 0:
        return -1, mx.Num(-e.value)
    if isinstance(e, mx.Mul):
        s1, a = _saca_signo(e.left)
        s2, b = _saca_signo(e.right)
        return s1 * s2, (b if a == mx.ONE else a if b == mx.ONE else mx.Mul(a, b))
    return 1, e


def pliega_constante(e: mx.Expr) -> mx.Expr:
    """A closed expression with every argument folded before its function.

    ``trig_motor_reglas.simplify`` reads ``sin(2·(2·pi))`` with the argument as written and does
    not reduce it; folding the argument to ``4·pi`` first lets the notable value
    appear. The inverse functions take their PRINCIPAL value at notable points
    (``atan(sqrt(3)) = pi/3``, ``atan(-1) = -pi/4``), checked against the float.
    """
    import math as _m

    from academic_core.domain.circuits.mathlab import ecuaciones_base
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import trig_motor_reglas

    def normal(x: mx.Expr) -> mx.Expr:
        try:
            return trig_motor_reglas.simplify(P.to_expr(P.as_poly(x)))
        except Exception:  # noqa: BLE001
            return trig_motor_reglas.simplify(x)

    if isinstance(e, mx.Call):
        args = tuple(pliega_constante(a) for a in e.args)
        directa = {"asin": ("sin", _m.asin), "acos": ("cos", _m.acos),
                   "atan": ("tan", _m.atan)}.get(e.name)
        if directa and len(args) == 1 and not mx.variables(args[0]):
            valor = mx.valor_real(args[0], {})
            if valor is not None and (e.name == "atan" or abs(valor) <= 1):
                angulo, multiplo, _nota = ecuaciones_base._inversa(directa[0], args[0])
                if multiplo:
                    principal = directa[1](valor)
                    for candidato in (angulo, mx.Sub(angulo, mx.PI),
                                      mx.Sub(mx.PI, angulo), mx.Neg(angulo)):
                        v = mx.valor_real(candidato, {})
                        if v is not None and abs(v - principal) < 1e-12:
                            return normal(candidato)
        if len(args) == 1 and not mx.variables(args[0]):
            valor = mx.valor_real(args[0], {})
            if e.name == "abs" and valor is not None and valor != 0:
                return args[0] if valor > 0 else normal(mx.Neg(args[0]))
            if e.name == "ln" and mx.exact_value(args[0]) == 1:
                return mx.ZERO
            if e.name == "exp" and mx.exact_value(args[0]) == 0:
                return mx.ONE
        return trig_motor_reglas.simplify(mx.Call(e.name, args))
    if isinstance(e, mx.Neg):
        return normal(mx.Neg(pliega_constante(e.arg)))
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return normal(type(e)(pliega_constante(e.left), pliega_constante(e.right)))
    if isinstance(e, mx.Pow):
        base, exponente = pliega_constante(e.base), pliega_constante(e.exponent)
        exacta = _potencia_exacta(base, exponente)
        return exacta if exacta is not None else normal(mx.Pow(base, exponente))
    if isinstance(e, mx.Root):
        radicando = pliega_constante(e.radicand)
        exacta = _potencia_exacta(radicando, mx.Num(Fraction(1, e.degree)))
        return exacta if exacta is not None else normal(mx.Root(e.degree, radicando))
    return e


def _potencia_exacta(base: mx.Expr, exponente: mx.Expr) -> mx.Expr | None:
    """``q^(p/k)`` as a rational when ``q`` is a perfect k-th power: sqrt(4) = 2."""
    q, r = mx.exact_value(base), mx.exact_value(exponente)
    if q is None or r is None:
        return None
    q, r = Fraction(q), Fraction(r)
    k = r.denominator
    if q < 0:
        if k % 2 == 0:
            return None
        # an odd root of a negative is real: (-1)^(1/3) = -1
        positiva = _potencia_exacta(mx.Num(-q), exponente)
        if positiva is None:
            return None
        valor = mx.exact_value(positiva)
        return mx.Num(valor if r.numerator % 2 == 0 else -valor)

    def raiz(n: int) -> int | None:
        c = round(n ** (1.0 / k))
        for d in (c - 1, c, c + 1):
            if d >= 0 and d ** k == n:
                return d
        return None

    num, den = raiz(q.numerator), raiz(q.denominator)
    if num is None or den is None or (q == 0 and r < 0):
        return None
    return mx.Num(Fraction(num, den) ** r.numerator)


def _primitiva_por_metodo(f: mx.Expr, var: str, metodo: str, trace: Trace) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import primitivas_fracciones_integracion
    from academic_core.domain.circuits.mathlab import primitivas_sustitucion
    from academic_core.domain.circuits.mathlab import raices as RZ

    if metodo == "fracciones_simples":
        razon = P.as_ratio(f, var)
        N = RZ._polinomio_de(P.to_expr(razon.numerator), var) if razon else None
        D = RZ._polinomio_de(P.to_expr(razon.denominator), var) if razon else None
        if N is None or D is None or len(RZ._recorta(D)) < 2:
            raise C.error("BAD_INPUT", "fracciones simples: hace falta un cociente de polinomios")
        trace.metodo("primitiva.fracciones_simples", "descomposición en fracciones simples",
                     why="un cociente de polinomios se integra descomponiéndolo en fracciones "
                         "con primitiva de tabla")
        return primitivas_fracciones_integracion.fracciones_simples(N, D, var, trace).primitiva
    if metodo == "sustitucion":
        # primero el cambio u = g(x) que la expresión trae (x·cos(x²): u = x²); si no
        # lo hay, la sustitución trigonométrica de las raíces de cuadráticas
        import time

        from academic_core.domain.circuits.mathlab import integracion_base
        from academic_core.domain.circuits.mathlab import integracion_metodos

        trace.metodo("primitiva.cambio", "cambio de variable u = g(x)",
                     why="si f = H(g(x))·g′(x), en u queda ∫H(u) du, de tabla")
        integracion_base._fijar_plazo(time.monotonic() + integracion_base.MAX_SEGUNDOS)
        try:
            F = integracion_metodos._cambio(f, var, trace, 0)
        except (UnsupportedError, ValidationError, ZeroDivisionError, ValueError):
            F = None
        if F is not None:
            return F
        return primitivas_sustitucion.sustitucion_trigonometrica(f, var, trace)
    if metodo == "partes":
        import time

        from academic_core.domain.circuits.mathlab import integracion_base
        from academic_core.domain.circuits.mathlab import integracion_metodos

        trace.metodo("primitiva.partes", "integración por partes ∫u dv = uv − ∫v du",
                     why="producto de un factor que se simplifica al derivar (polinomio, "
                         "ln, arco) por otro con primitiva de tabla")
        integracion_base._fijar_plazo(time.monotonic() + integracion_base.MAX_SEGUNDOS)
        F = integracion_metodos._partes(f, var, trace, 0)
        if F is None:
            raise C.unsupported("por partes no sale; prueba metodo = auto")
        return F
    if metodo == "auto":
        # sin método pedido: fracciones simples si es racional; si no, el motor
        # completo (tabla, cambio, trigonométricas, partes, especiales)
        from academic_core.domain.circuits.mathlab import integracion_base
        from academic_core.domain.circuits.mathlab import integracion_metodos
        from academic_core.domain.circuits.mathlab import pasos_primitiva

        try:
            return _primitiva_por_metodo(f, var, "fracciones_simples", trace)
        except ValidationError:
            pass
        t2 = Trace()
        F = integracion_metodos.primitiva(f, var, t2)
        if not pasos_primitiva.pasos(f, var, trace):
            trace.metodo("primitiva.auto", "estrategia automática",
                         why="no es un cociente de polinomios: se prueban tabla, cambio de "
                             "variable, trigonométricas, partes y funciones especiales, y se "
                             "comprueba derivando")
        trace.extend(t2)
        return F
    raise C.error("BAD_INPUT", "metodo = auto | fracciones_simples | sustitucion | partes")


def _comprobacion_independiente(expresion: mx.Expr, var: str,
                                familias: tuple, pasos: int = 240) -> V.Seal:
    """Sustituye un miembro de cada familia en la ecuación original.

    This is the only check that catches a spurious root, and it is independent of
    the machinery that produced the root: it never looks at how the family was
    derived, only at whether it satisfies the equation it claims to. Every family
    is tried, so one bad root cannot hide behind the good ones.
    """
    from academic_core.domain.circuits.mathlab import ecuaciones_verificacion

    if not familias:
        return V.Seal(V.NUMERIC_ONLY, "sin familias que comprobar",
                      "la ecuación no tiene soluciones")
    malos: list[str] = []
    for familia in familias:
        if not ecuaciones_verificacion.verifica_miembro(familia, expresion, var):
            malos.append(familia.texto(var))
    if malos:
        return V.Seal(V.DISCREPANT, "sustitución de miembros",
                      "no satisfacen la ecuación original: " + "; ".join(malos))
    return V.Seal(V.VERIFIED, "sustitución de miembros en la ecuación original",
                  f"las {len(familias)} familias cumplen al sustituir" if len(familias) > 1 else "la familia cumple al sustituir")
