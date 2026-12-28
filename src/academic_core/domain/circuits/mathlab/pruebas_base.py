# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``pruebas.py``.

Spec: MATH_LAB ML-29 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``pruebas_base.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: PertStmt, ParaTodoStmt, CongStmt.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V

REGLAS = (
    "identidad", "sustitucion", "transitividad", "hipotesis", "teorema",
    "pertenencia_finita", "cuantificador_finito",
    "desigualdad_cadena", "congruencia", "por_casos",
    "induccion_polinomica", "absurdo",
    "recurrencia_lineal", "raiz_exacta", "division_polinomica",
    "induccion_suma", "induccion_producto", "deduccion_proposicional",
    "divisibilidad_entera", "desigualdad_sos", "equivalencia_racional",
    "contrarreciproco", "desigualdad_intervalo", "identidad_trigonometrica",
    "reduccion_al_absurdo",
)

#: topes duros del dominio de cada regla (no prueban corrección por sí solos).
LIMITE_PERT = 64
LIMITE_PARATODO = 500
#: desigualdad_cadena: 2..16 términos racionales por cadena.
LIMITE_CADENA = 16
#: congruencia: |a|, |b| y n como máximo 10**12; n ≥ 2; 1 o 2 enunciados.
LIMITE_CONG = 10 ** 12
#: por_casos: 1..64 valores en la partición finita declarada.
LIMITE_CASOS = 64
#: induccion_polinomica: grado ≤ 8 en la variable; 1..4 bases en 0..8.
LIMITE_GRADO = 8
LIMITE_BASES = 4
LIMITE_BASE_VALOR = 8
#: absurdo: 2..8 cadenas racionales (cada una con ≤ LIMITE_CADENA términos).
LIMITE_ABSURDO = 8
#: recurrencia_lineal: 1..8 condiciones iniciales, índices enteros en 0..64,
#: forma cerrada ``c·b^n·n^k`` con b racional positivo, k ≤ LIMITE_GRADO y
#: coeficientes/base con ≤ 256 bits (cota de tamaño, no de corrección).
LIMITE_INICIO = 8
LIMITE_INDICE_INICIO = 64
LIMITE_BITS_EXP = 256
LIMITE_TERMINOS_EXP = 64
#: raiz_exacta: misma cota de grado que induccion_polinomica (≤ 8); en el lado
#: derecho se admite una única raíz cuadrada cerrada como átomo. El caso
#: acotado ``sqrt(S²)=|S|`` usa un único nodo abs como lado derecho y sujetaba
#: ``S`` a esta misma cota de grado (sin contar el abs como raíz ni como átomo).
LIMITE_RAIZ_ATOMOS = 1
#: division_polinomica: A, B, Q y R comparten la cota de grado de
#: induccion_polinomica (≤ 8) en una sola variable; B ≠ 0 y deg(R) < deg(B)
#: (con deg(0) = -1). No hay cota nueva: se reutiliza LIMITE_GRADO.

#: sellos de un ResultadoTeorema que NO pueden servir de justificación.
_SELLOS_RECHAZADOS = ("invalido", "no_aplicable", "solo_numerico")


@dataclass(frozen=True)
class PertStmt:
    """``Pert(x, [v1, ...])`` ya re-leído: valor y lista exactos."""

    x: Fraction
    valores: tuple[Fraction, ...]


@dataclass(frozen=True)
class ParaTodoStmt:
    """``ParaTodo(var, [v1, ...], L, R)`` ya re-leído; el cuerpo es ``L = R``."""

    var: str
    valores: tuple[Fraction, ...]
    L: mx.Expr
    R: mx.Expr


@dataclass(frozen=True)
class _Booleano:
    """Conclusión lógica de una regla finita.

    ``enunciado`` guarda la regla re-derivada (``PertStmt``/``ParaTodoStmt``/
    ``CongStmt``) para que la tesis pueda ser el propio enunciado re-derivado.
    Un literal ``verdadero``/``falso`` usado como tesis lo tiene a ``None``.
    """

    valor: bool
    enunciado: object = None


@dataclass(frozen=True)
class _Desigualdad:
    """Relación re-derivada entre el primero y el último término de una cadena.

    ``lhs``/``rhs`` son ``Fraction`` exactos y ``relacion`` uno de
    ``< <= > >= =``. Es el tipo de conclusión de ``desigualdad_cadena`` y también
    el de su tesis (se escribe como ``"1/2 < 3/4"``).
    """

    lhs: Fraction
    relacion: str
    rhs: Fraction


@dataclass(frozen=True)
class CongStmt:
    """``a ≡ b (mod n)`` ya re-leída: a, b, n enteros exactos con n ≥ 2."""

    a: int
    b: int
    n: int


@dataclass(frozen=True)
class _Induccion:
    """Identidad polinómica re-derivada por ``induccion_polinomica``.

    Guarda los ``L``/``R`` exactos ya validados para que la tesis pueda ser la
    igualdad ``L = R`` (se comparan lado a lado por ruta exacta) o un booleano.
    """

    L: mx.Expr
    R: mx.Expr
    var: str


@dataclass(frozen=True)
class _Absurdo:
    """Contradicción de orden racional re-derivada por ``absurdo``.

    ``restricciones`` son los eslabones exactos leídos de las cadenas y
    ``hip_igualdades`` las igualdades declaradas como hipótesis: por ``ex falso``
    acotado la tesis puede ser «falso» o una de esas igualdades, nunca otra.
    """

    restricciones: tuple[tuple[Fraction, str, Fraction], ...]
    hip_igualdades: tuple[tuple[mx.Expr, mx.Expr], ...]


@dataclass(frozen=True)
class _Recurrencia:
    """Forma cerrada re-derivada por ``recurrencia_lineal``.

    Guarda la forma cerrada ``F`` y el lado izquierdo declarado ``a(n)`` para
    que la tesis pueda ser la igualdad ``a(n) = F`` o el booleano «verdadero».
    NO afirma unicidad: sólo que ``F`` satisface la recurrencia y el inicio.
    """

    var: str
    F: mx.Expr
    cerrada_izq: mx.Expr
    r: Fraction
    s: Fraction
    inicial: tuple[tuple[int, Fraction], ...]


@dataclass(frozen=True)
class _Raiz:
    """Igualdad de raíz re-derivada por ``raiz_exacta``.

    ``lhs`` es el nodo ``Root(2, E)`` leído de ``sqrt(E)`` / ``E^(1/2)``;
    ``R`` es el lado derecho; ``valor`` es el valor lógico re-derivado para la
    igualdad ``lhs = R`` (nunca se toma del certificado).
    """

    lhs: mx.Expr
    E: mx.Expr
    R: mx.Expr
    valor: bool


@dataclass(frozen=True)
class _Division:
    """División euclídea re-derivada por ``division_polinomica``.

    Guarda los cuatro polinomios exactos ya validados y ``identidad`` (el lado
    derecho ``B·Q + R`` construido por el kernel) para que la tesis pueda ser la
    igualdad ``A = B·Q + R``, comparada lado a lado por ruta exacta, o un
    booleano. NO afirma unicidad ni ejecuta el algoritmo de división: sólo que
    la identidad se re-deriva y que ``deg(R) < deg(B)`` con ``B ≠ 0``.
    """

    A: mx.Expr
    B: mx.Expr
    Q: mx.Expr
    R: mx.Expr
    var: str
    identidad: mx.Expr


def _rechazar(motivo: str) -> None:
    """Todo fallo de un paso se reporta como DISCREPANT (nunca como éxito)."""
    raise C.error("DISCREPANT", motivo)


def _divide_args(cuerpo: str) -> list[str]:
    """Divide por comas de nivel 0 respetando paréntesis Y corchetes.

    No se usa ``mx.parse`` para los enunciados finitos: ``normaliza_entrada``
    convertiría los ``[]`` en ``()`` y ``Pert``/``ParaTodo`` no son funciones
    registradas. Aquí se leen como lo que son: enunciados del kernel.
    """
    out: list[str] = []
    nivel, inicio = 0, 0
    for i, ch in enumerate(cuerpo):
        if ch in "([":
            nivel += 1
        elif ch in ")]":
            nivel -= 1
            if nivel < 0:
                _rechazar("paréntesis o corchetes desbalanceados en el enunciado")
        elif ch == "," and nivel == 0:
            out.append(cuerpo[inicio:i].strip())
            inicio = i + 1
    out.append(cuerpo[inicio:].strip())
    if nivel != 0:
        _rechazar("paréntesis o corchetes sin cerrar en el enunciado")
    return out


def _lista_racional(texto: str, *, tope: int, que: str) -> tuple[Fraction, ...]:
    """Lista explícita ``[v1, ...]`` de racionales exactos, con tope duro."""
    t = texto.strip()
    if not (t.startswith("[") and t.endswith("]")):
        _rechazar(f"{que}: la lista debe ir entre corchetes [v1, v2, ...] («{texto}»)")
    cuerpo = t[1:-1].strip()
    items = [] if not cuerpo else _divide_args(cuerpo)
    if len(items) > tope:
        _rechazar(f"{que}: lista de {len(items)} valores supera el tope de {tope}")
    valores: list[Fraction] = []
    for item in items:
        try:
            expr = mx.parse(item)
            valor = mx.exact_value(expr)
        except Exception as exc:  # noqa: BLE001 - un valor ilegible nunca prueba nada
            _rechazar(f"{que}: no se lee el valor «{item}» ({exc})")
        if valor is None:
            _rechazar(f"{que}: «{item}» no es un racional exacto")
        valores.append(valor)
    return tuple(valores)


def _parse_pert(texto: str, *, que: str) -> PertStmt:
    """``Pert(x, [v1, ...])``: x y la lista se re-leen de forma exacta."""
    cuerpo = texto[len("Pert("):-1]
    args = _divide_args(cuerpo)
    if len(args) != 2:
        _rechazar(f"{que}: Pert(x, [v1, ...]) necesita 2 argumentos; llegaron {len(args)}")
    try:
        valor = mx.exact_value(mx.parse(args[0]))
    except Exception as exc:  # noqa: BLE001
        _rechazar(f"{que}: no se lee x «{args[0]}» ({exc})")
    if valor is None:
        _rechazar(f"{que}: x «{args[0]}» debe ser un racional exacto")
    return PertStmt(valor, _lista_racional(args[1], tope=LIMITE_PERT, que=que))


def _parse_paratodo(texto: str, *, que: str) -> ParaTodoStmt:
    """``ParaTodo(var, [v1, ...], L, R)``: cuerpo = una sola igualdad ``L = R``."""
    cuerpo = texto[len("ParaTodo("):-1]
    args = _divide_args(cuerpo)
    if len(args) != 4:
        _rechazar(f"{que}: ParaTodo(var, [v1, ...], L, R) necesita 4 argumentos; "
                  f"llegaron {len(args)}")
    var = args[0].strip()
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", var):
        _rechazar(f"{que}: «{var}» no es un nombre de variable válido")
    valores = _lista_racional(args[1], tope=LIMITE_PARATODO, que=que)
    if not valores:
        _rechazar(f"{que}: lista vacía (cuantificador de 0 instancias) — "
                  "sin instancias no hay nada re-derivado")
    try:
        # mx.parse rechaza '=' y también Pert/ParaTodo anidados: el cuerpo queda
        # forzado a ser una única igualdad entre dos expresiones.
        izq, der = mx.parse(args[2]), mx.parse(args[3])
    except Exception as exc:  # noqa: BLE001
        _rechazar(f"{que}: el cuerpo L = R no se lee ({exc})")
    return ParaTodoStmt(var, valores, izq, der)


# --- helpers de las tres reglas nuevas -------------------------------------

def _racional_literal(texto: str, *, que: str) -> Fraction:
    """Lee un literal racional exacto. π, raíces y símbolos se rechazan (fail closed)."""
    t = texto.strip()
    if not t:
        _rechazar(f"{que}: falta un literal racional")
    try:
        valor = mx.exact_value(mx.parse(t))
    except Exception as exc:  # noqa: BLE001 - un literal ilegible nunca prueba nada
        _rechazar(f"{que}: «{t}» no es un racional exacto legible ({exc})")
    if valor is None:
        _rechazar(f"{que}: «{t}» no es un racional exacto")
    return valor


def _racional_python(valor: object, *, que: str) -> Fraction:
    """Lee un racional que llega ya como objeto Python (str/int/Fraction)."""
    if isinstance(valor, bool) or not isinstance(valor, (str, int, Fraction)):
        _rechazar(f"{que}: «{valor!r}» no es un literal racional")
    try:
        expr = mx.parse(valor) if isinstance(valor, str) else mx.Num(valor)
        exacto = mx.exact_value(expr)
    except Exception as exc:  # noqa: BLE001
        _rechazar(f"{que}: «{valor!r}» no se lee como racional exacto ({exc})")
    if exacto is None:
        _rechazar(f"{que}: «{valor!r}» no es un racional exacto")
    return exacto


#: los operadores de relación se parten en orden: «<=» antes que «<», etc.
_RELOP_TOKEN = re.compile(r"(<=|>=|<|>|=)")
_RELOPS_ORDEN = ("<", "<=", ">", ">=", "=")


def _cumple_rel(izq: Fraction, der: Fraction, relacion: str) -> bool:
    """Comprueba un eslabón con comparación exacta de ``Fraction``."""
    if relacion == "<":
        return izq < der
    if relacion == "<=":
        return izq <= der
    if relacion == ">":
        return izq > der
    if relacion == ">=":
        return izq >= der
    return izq == der  # «=»


def _texto_desig(d: _Desigualdad) -> str:
    return f"{d.lhs} {d.relacion} {d.rhs}"


def _parse_desigualdad(texto: object, *, que: str) -> _Desigualdad:
    """Parte y RE-DERIVA una cadena de racionales; devuelve su conclusión.

    2..16 términos, relaciones ``< <= > >= =``, dirección monótona (todas
    no-decrecientes o todas no-crecientes) y cada eslabón verificado con
    ``Fraction``. La conclusión es la relación entre el primero y el último:
    estricta si aparece algún eslabón estricto, ``=`` si todos son ``=``, y
    ``<=``/``>=`` en el resto de los casos.
    """
    if not isinstance(texto, str) or not texto.strip():
        _rechazar(f"{que}: la cadena de desigualdades debe ser texto no vacío")
    partes = _RELOP_TOKEN.split(texto.strip())
    terminos, rels = partes[0::2], partes[1::2]
    if len(terminos) < 2:
        _rechazar(f"{que}: la cadena necesita al menos 2 términos (llegaron {len(terminos)})")
    if len(terminos) > LIMITE_CADENA:
        _rechazar(f"{que}: cadena de {len(terminos)} términos supera el tope de "
                  f"{LIMITE_CADENA}")
    if len(rels) != len(terminos) - 1 or any(r not in _RELOPS_ORDEN for r in rels):
        _rechazar(f"{que}: la cadena de relaciones está mal formada")
    valores = tuple(_racional_literal(t, que=que) for t in terminos)
    for idx, (a, b, rel) in enumerate(zip(valores, valores[1:], rels), start=1):
        if not _cumple_rel(a, b, rel):
            _rechazar(f"{que}: el eslabón {idx} ({a} {rel} {b}) no se cumple")
    creciente = all(r in ("<", "<=", "=") for r in rels)
    decreciente = all(r in (">", ">=", "=") for r in rels)
    if not creciente and not decreciente:
        _rechazar(f"{que}: dirección no monótona en {list(rels)}; el kernel sólo "
                  f"encadena una dirección (documentado en el docstring)")
    if all(r == "=" for r in rels):
        relacion = "="
    elif creciente:
        relacion = "<" if "<" in rels else "<="
    else:
        relacion = ">" if ">" in rels else ">="
    return _Desigualdad(valores[0], relacion, valores[-1])


#: «a ≡ b (mod n)», también «a = b (mod n)». Los grupos 1 y 3 no llevan
#: paréntesis, ≡ ni =; el módulo va entre paréntesis detrás de «mod».
_CONG_RE = re.compile(
    r"^\s*([^()≡=]+?)\s*(≡|=)\s*([^()≡=]+?)\s*\(\s*mod\s+([^()]+?)\s*\)\s*$",
    re.IGNORECASE,
)


def _entero_acotado(texto: str, *, que: str, nombre: str) -> int:
    """Lee un entero exacto y comprueba el tope duro |valor| ≤ 10**12."""
    valor = _racional_literal(texto, que=f"{que} ({nombre})")
    if valor.denominator != 1:
        _rechazar(f"{que}: {nombre} debe ser un entero exacto (llegó {valor})")
    entero = int(valor)
    if abs(entero) > LIMITE_CONG:
        _rechazar(f"{que}: |{nombre}| supera el tope de {LIMITE_CONG}")
    return entero


def _parse_cong(texto: object, *, que: str) -> CongStmt:
    """Lee y acota ``a ≡ b (mod n)``; rechaza no enteros, módulos y sintaxis malos."""
    if not isinstance(texto, str):
        _rechazar(f"{que}: el enunciado de congruencia debe ser texto")
    m = _CONG_RE.fullmatch(texto.strip())
    if not m:
        _rechazar(f"{que}: se esperaba «a ≡ b (mod n)» o «a = b (mod n)»; "
                  f"llegó «{texto}»")
    a = _entero_acotado(m.group(1), que=que, nombre="a")
    b = _entero_acotado(m.group(3), que=que, nombre="b")
    n = _entero_acotado(m.group(4), que=que, nombre="n")
    if n < 2:
        _rechazar(f"{que}: el módulo n debe ser ≥ 2 (llegó {n})")
    return CongStmt(a, b, n)


# --- helpers de induccion_polinomica ----------------------------------------

#: nodos permitidos en un polinomio acotado: aritmética exacta de mx, sin
#: constantes ni llamadas (Root/Call y objetos de cálculo se rechazan).
_NODOS_POLI = (mx.Num, mx.Sym, mx.Add, mx.Sub, mx.Mul, mx.Div, mx.Pow, mx.Neg)


def _estructura_polinomio(e: mx.Expr) -> bool:
    """Sólo átomos y aritmética; rechaza Root, Call, Const y objetos de cálculo."""
    if isinstance(e, (mx.Num, mx.Sym)):
        return True
    if isinstance(e, mx.Neg):
        return _estructura_polinomio(e.arg)
    if isinstance(e, mx.Pow):
        return _estructura_polinomio(e.base) and _estructura_polinomio(e.exponent)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return _estructura_polinomio(e.left) and _estructura_polinomio(e.right)
    return False


def _grado_polinomio(e: mx.Expr, var: str) -> int | None:
    """Grado exacto con los coeficientes racionales del motor; None si no lo es."""
    coefs = mx._coeficientes(e, var)
    if coefs is None:
        return None
    while len(coefs) > 1 and coefs[-1] == 0:
        coefs.pop()
    return len(coefs) - 1


def _expr_polinomica(texto, var: str, *, que: str) -> mx.Expr:
    """Lee y acota una expresión polinómica en la única variable ``var``."""
    if not isinstance(texto, str) or not texto.strip():
        _rechazar(f"{que}: L y R deben ser expresiones textuales")
    try:
        e = mx.parse(texto)
    except Exception as exc:  # noqa: BLE001 - un parseo ajeno no prueba nada
        _rechazar(f"{que}: «{texto}» no se lee como expresión ({exc})")
    try:
        libres = mx.variables(e)
        constantes = mx.constants(e)
        estructura_ok = _estructura_polinomio(e)
        grado = _grado_polinomio(e, var)
    except Exception as exc:  # noqa: BLE001 - cualquier duda se rechaza (fail closed)
        _rechazar(f"{que}: no se puede acotar «{texto}» como polinomio ({exc})")
    if libres - {var}:
        _rechazar(f"{que}: «{texto}» usa variables distintas de «{var}»")
    if constantes:
        _rechazar(f"{que}: «{texto}» contiene constantes libres (π, e, i); fail closed")
    if not estructura_ok:
        _rechazar(f"{que}: «{texto}» contiene nodos no aritméticos (raíz, función, cálculo)")
    if grado is None or grado > LIMITE_GRADO:
        _rechazar(f"{que}: «{texto}» no es un polinomio en «{var}» de grado ≤ "
                  f"{LIMITE_GRADO}")
    return e


def _bases_induccion(crudos, *, que: str) -> tuple[int, ...]:
    """1..4 bases enteras exactas, distintas y en 0..8."""
    if not isinstance(crudos, (list, tuple)) or not (1 <= len(crudos) <= LIMITE_BASES):
        _rechazar(f"{que}: «base» debe tener entre 1 y {LIMITE_BASES} valores")
    bases = []
    for crudo in crudos:
        valor = _racional_python(crudo, que=que)
        if valor.denominator != 1:
            _rechazar(f"{que}: cada base debe ser un entero literal (llegó {valor})")
        entero = int(valor)
        if not 0 <= entero <= LIMITE_BASE_VALOR:
            _rechazar(f"{que}: la base {entero} está fuera de 0..{LIMITE_BASE_VALOR}")
        bases.append(entero)
    if len(set(bases)) != len(bases):
        _rechazar(f"{que}: hay bases duplicadas")
    return tuple(bases)


def _induccion_rederivada(antes, *, que: str) -> _Induccion:
    """Re-deriva L(n)=R(n): bases exactas y paso simbólico n→n+1.

    Nunca lee ``despues``: el resultado se calcula aquí. El paso prueba
    ``L(n+1)=R(n+1)`` como identidad polinómica INDEPENDIENTEMENTE (más fuerte
    que usar ``L(n)=R(n)`` como hipótesis inductiva: es una identidad global que
    también fuerza L≡R; se documenta, no se oculta).
    """
    if not isinstance(antes, dict):
        _rechazar(f"{que}: «antes» debe ser un dict {{var, base, L, R}}")
    if set(antes) != {"var", "base", "L", "R"}:
        _rechazar(f"{que}: «antes» debe tener exactamente var, base, L y R "
                  "(sin campos anidados: no hay inducción anidada)")
    var = antes.get("var")
    if not isinstance(var, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", var):
        _rechazar(f"{que}: «{var!r}» no es un nombre de variable válido")
    if var in ("pi", "e", "i", "j", "gamma"):
        _rechazar(f"{que}: «{var}» es un nombre reservado, no una variable")
    L = _expr_polinomica(antes.get("L"), var, que=f"{que} (L)")
    R = _expr_polinomica(antes.get("R"), var, que=f"{que} (R)")
    bases = _bases_induccion(antes.get("base"), que=f"{que} (base)")
    for base in bases:
        literal = mx.Num(Fraction(base))
        li = mx.substitute(L, var, literal)
        ri = mx.substitute(R, var, literal)
        _exactos(li, ri, f"{que}: base n={base}")
    n_mas_uno = mx.Add(mx.Sym(var), mx.Num(Fraction(1)))
    paso_L = mx.substitute(L, var, n_mas_uno)
    paso_R = mx.substitute(R, var, n_mas_uno)
    _exactos(paso_L, paso_R, f"{que}: paso n→n+1")
    return _Induccion(L, R, var)


def _exactos(a: mx.Expr, b: mx.Expr, motivo: str) -> bool:
    """Igualdad por ruta EXACTA. Nunca usa muestreo numérico (fail closed)."""
    try:
        igual, metodo, detalle = V.check_equivalence(a, b)
    except Exception as exc:  # noqa: BLE001 - un checker que revienta no prueba
        _rechazar(f"{motivo}: el comparador exacto falló ({exc})")
    if not igual:
        _rechazar(f"{motivo}: «{mx.text(a)}» y «{mx.text(b)}» no son iguales "
                  f"({detalle})")
    if any(k in metodo for k in ("numér", "puntos", "muestre")):
        _rechazar(f"{motivo}: el método no es exacto ({metodo})")
    return True


def _term(texto: object, *, que: str):
    """Parsea un enunciado: Expr, igualdad, booleano o enunciado del kernel.

    Además de ``Pert(...)``/``ParaTodo(...)`` y de los literales lógicos, aquí
    se leen las cadenas de desigualdad (contienen ``<`` o ``>``, o más de un
    ``=``) y las congruencias ``a ≡ b (mod n)``. Van antes que ``mx.parse`` para
    que ``(mod n)`` y los operadores de orden no se confundan con expresiones.
    Un ``=`` suelto sigue siendo la igualdad de siempre; dos o más son una
    cadena con todas las relaciones ``=``.
    """
    if isinstance(texto, bool):
        return _Booleano(texto)
    if not isinstance(texto, str) or not texto.strip():
        _rechazar(f"{que} vacío o no textual")
    t = texto.strip()
    if _CONG_RE.fullmatch(t):
        return _parse_cong(t, que=que)
    if t.startswith("Pert(") and t.endswith(")"):
        return _parse_pert(t, que=que)
    if t.startswith("ParaTodo(") and t.endswith(")"):
        return _parse_paratodo(t, que=que)
    if "<" in t or ">" in t:
        return _parse_desigualdad(t, que=que)
    if t.lower() in ("verdadero", "falso"):
        return _Booleano(t.lower() == "verdadero")
    trozos = texto.split("=")
    if len(trozos) > 2:
        return _parse_desigualdad(texto, que=que)
    if len(trozos) == 2:
        # `a(n)` es el símbolo fijo de recurrencia_lineal, no una función
        # registrada en mx: se lee como una llamada simple, y nada más (nunca
        # una función desconocida cualquiera, para no relajar el parser).
        izq = _simbolo_a(trozos[0])
        if izq is not None:
            return izq, mx.parse(trozos[1])
    try:
        if len(trozos) == 2:
            return mx.parse(trozos[0]), mx.parse(trozos[1])
        return mx.parse(texto.strip())
    except Exception as exc:  # noqa: BLE001 - parser ajeno: no decidimos
        _rechazar(f"no se lee {que} «{texto}»: {exc}")


def _simbolo_a(texto: str) -> mx.Call | None:
    """Lee exactamente ``a(var)`` como ``mx.Call``; si no encaja, devuelve None."""
    m = re.fullmatch(r"\s*a\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)\s*", texto)
    if m is None:
        return None
    return mx.Call("a", (mx.Sym(m.group(1)),))
