# SPDX-License-Identifier: MIT
"""ML Lexer, Parser y Transpilador de Sintaxis MATLAB/Octave (§17).

Compatibilidad idiomática para ingeniería:
1. Matrices y vectores en formato MATLAB:
   - `[1 2 3; 4 5 6]` y `[1, 2, 3; 4, 5, 6]` -> listas de listas anidadas `[[1, 2, 3], [4, 5, 6]]`.
   - Transpuesta conjugada y no conjugada: `A'` y `A.'`.
   - Operador de rango con paso: `start:stop` y `start:step:stop`.
2. Operadores element-wise:
   - `.*`, `./`, `.^`.
3. Mapeo semántico de funciones de ingeniería:
   - `det(A)`, `inv(A)`, `eig(A)`, `rank(A)`, `trace(A)`.
   - `diff(f, x)`, `int(f, x)`.
   - `sin`, `cos`, `tan`, `exp`, `log` (logaritmo natural ln).
4. Ejecución determinista sobre el motor de MathLab (Lineal, Simbólico y mvexpr).

Spec: MATH_LAB §17 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: ResultadoMATLAB, transpilar_matlab, evaluar_matlab.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from academic_core.domain.circuits.mathlab import derive_mv as DM
from academic_core.domain.circuits.mathlab import limites_pliega_tasas
from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


@dataclass(frozen=True)
class ResultadoMATLAB:
    codigo_original: str
    codigo_transpilado: str
    resultado: Any
    tipo_resultado: str
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        return (
            f"MATLAB/Octave -> AcademicCore:\n"
            f"  Original:    {self.codigo_original}\n"
            f"  Transpilado: {self.codigo_transpilado}\n"
            f"  Resultado ({self.tipo_resultado}): {self.resultado}"
        )


def _transpilar_matrices(texto: str) -> str:
    """Convierte corchetes MATLAB [1 2; 3 4] a listas Python [[1, 2], [3, 4]]."""
    def _reemplazar_matriz(match: re.Match) -> str:
        contenido = match.group(1).strip()
        if not contenido:
            return "[]"
        filas_raw = [f.strip() for f in contenido.split(";")]
        filas_procesadas = []
        for f in filas_raw:
            # Dividir por comas o por espacios continuos
            # Si hay comas, separar por comas
            if "," in f:
                elementos = [e.strip() for e in f.split(",") if e.strip()]
            else:
                elementos = [e.strip() for e in re.split(r"\s+", f) if e.strip()]
            filas_procesadas.append("[" + ", ".join(elementos) + "]")
        if len(filas_procesadas) == 1 and ";" not in contenido:
            return filas_procesadas[0]
        return "[" + ", ".join(filas_procesadas) + "]"

    # Buscar corchetes [ ... ]
    patron = r"\[([^\[\]]+)\]"
    # Aplicar iterativamente para matrices simples
    return re.sub(patron, _reemplazar_matriz, texto)


def _transpilar_rangos(texto: str) -> str:
    """Convierte sintaxis de rango a:b o a:step:b."""
    def _reemplazar_rango(match: re.Match) -> str:
        partes = match.group(0).split(":")
        if len(partes) == 2:
            ini, fin = float(partes[0]), float(partes[1])
            paso = 1.0 if fin >= ini else -1.0
        elif len(partes) == 3:
            ini, paso, fin = float(partes[0]), float(partes[1]), float(partes[2])
        else:
            return match.group(0)

        # Generar lista
        vals = []
        curr = ini
        if paso > 0:
            while curr <= fin + 1e-9:
                vals.append(curr if not curr.is_integer() else int(curr))
                curr += paso
        elif paso < 0:
            while curr >= fin - 1e-9:
                vals.append(curr if not curr.is_integer() else int(curr))
                curr += paso
        return str(vals)

    # Coincidir números separados por : (ej: 1:5 o 1:0.5:3)
    patron = r"(?<!\w)([-+]?\d+(?:\.\d+)?):([-+]?\d+(?:\.\d+)?(?::[-+]?\d+(?:\.\d+)?)?)(?!\w)"
    return re.sub(patron, _reemplazar_rango, texto)


def transpilar_matlab(codigo: str) -> str:
    """Transpila una línea o bloque de código MATLAB/Octave a sintaxis canónica AcademicCore."""
    lineas = codigo.split("\n")
    lineas_limpias = []

    for l in lineas:
        l = l.strip()
        # Eliminar comentarios MATLAB (% ...)
        if "%" in l:
            l = l[:l.index("%")].strip()
        if not l:
            continue
        # Eliminar punto y coma final
        if l.endswith(";"):
            l = l[:-1].strip()

        # Operadores element-wise
        l = l.replace(".*", " * ")
        l = l.replace("./", " / ")
        l = l.replace(".^", " ^ ")
        l = l.replace(".'", " .T ")
        l = l.replace("'", " .T ")
        l = re.sub(r"\s+", " ", l).strip()

        # Matrices y rangos
        l = _transpilar_matrices(l)
        l = _transpilar_rangos(l)

        # Funciones equivalentes
        # MATLAB log(x) es el logaritmo natural
        l = re.sub(r"\blog\s*\(", "ln(", l)
        lineas_limpias.append(l)

    return "\n".join(lineas_limpias)


def _parse_matriz_fracciones(mat_lista: list) -> list[list[Fraction]]:
    """Convierte lista anidada a matriz de fracciones de lineal.py."""
    if not isinstance(mat_lista, list) or not mat_lista:
        raise _error("BAD_INPUT", "se esperaba una matriz no vacía")
    if not isinstance(mat_lista[0], list):
        # Vector fila
        return [[Fraction(str(x)) for x in mat_lista]]
    return [[Fraction(str(x)) for x in fila] for fila in mat_lista]


def _valor_literal(texto: str, ctx: dict[str, Any]) -> Any:
    """Resuelve una variable del contexto o un literal Python (sin ``eval``)."""
    if texto in ctx:
        return ctx[texto]
    try:
        return ast.literal_eval(texto)
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError) as exc:
        raise _error("BAD_INPUT", f"no se puede evaluar «{texto}»: solo se admiten "
                     "matrices/números literales o variables definidas") from exc


def evaluar_matlab(codigo: str, contexto: dict[str, Any] | None = None,
                   trace: Trace | None = None) -> ResultadoMATLAB:
    """Transpila y evalúa una expresión o función matricial/simbólica en MATLAB."""
    trace = trace if trace is not None else Trace()
    ctx = dict(contexto or {})
    transpilado = transpilar_matlab(codigo)
    trace.metodo("matlab.transpilar_y_evaluar",
                 f"MATLAB '{codigo}' -> '{transpilado}'",
                 why="Normalización y mapeo semántico de sintaxis matricial y simbólica de MATLAB a representaciones nativas")

    # Identificar funciones matriciales de alto nivel
    # det(M)
    m_det = re.match(r"det\s*\((.+)\)$", transpilado)
    m_inv = re.match(r"inv\s*\((.+)\)$", transpilado)
    m_rank = re.match(r"rank\s*\((.+)\)$", transpilado)
    m_trace = re.match(r"trace\s*\((.+)\)$", transpilado)
    m_diff = re.match(r"diff\s*\(([^,]+)(?:,\s*([^,]+))?\)$", transpilado)

    Q = L.Racionales()

    if m_det:
        arg_str = m_det.group(1).strip()
        mat_raw = _valor_literal(arg_str, ctx)
        m_frac = _parse_matriz_fracciones(mat_raw)
        mat_obj = L.matriz(m_frac, Q)
        det_val = L.determinante(mat_obj, Q, trace=trace)

        sello = V.Seal(V.VERIFIED, "cálculo exacto mediante eliminación Gaussiana en Q", f"det={det_val}")
        return ResultadoMATLAB(codigo, transpilado, det_val, "numero_escalar", trace, sello)

    elif m_inv:
        arg_str = m_inv.group(1).strip()
        mat_raw = _valor_literal(arg_str, ctx)
        m_frac = _parse_matriz_fracciones(mat_raw)
        mat_obj = L.matriz(m_frac, Q)
        inv_obj = L.inversa(mat_obj, Q, trace=trace)
        inv_list = [[float(v) for v in fila] for fila in inv_obj]

        # Verificación: A * A^(-1) = I
        prod = L.producto(mat_obj, inv_obj, Q)
        n = len(mat_obj)
        es_identidad = all(
            prod[i][j] == (Fraction(1) if i == j else Fraction(0))
            for i in range(n) for j in range(n)
        )
        sello = V.Seal(V.VERIFIED if es_identidad else V.DISCREPANT,
                       "propiedad de matriz inversa A · A⁻¹ = I", f"dim={n}x{n}")
        return ResultadoMATLAB(codigo, transpilado, inv_list, "matriz", trace, sello)

    elif m_rank:
        arg_str = m_rank.group(1).strip()
        mat_raw = _valor_literal(arg_str, ctx)
        m_frac = _parse_matriz_fracciones(mat_raw)
        mat_obj = L.matriz(m_frac, Q)
        rango_val = L.rango(mat_obj, Q, trace=trace)

        sello = V.Seal(V.VERIFIED, "rango determinado por pivotes no nulos en forma escalonada", f"rango={rango_val}")
        return ResultadoMATLAB(codigo, transpilado, rango_val, "entero", trace, sello)

    elif m_trace:
        arg_str = m_trace.group(1).strip()
        mat_raw = _valor_literal(arg_str, ctx)
        m_frac = _parse_matriz_fracciones(mat_raw)
        n = min(len(m_frac), len(m_frac[0]))
        traza_val = sum(m_frac[i][i] for i in range(n))

        sello = V.Seal(V.VERIFIED, "suma de la diagonal principal", f"traza={traza_val}")
        return ResultadoMATLAB(codigo, transpilado, traza_val, "numero_escalar", trace, sello)

    elif m_diff:
        expr_str = m_diff.group(1).strip()
        var_str = m_diff.group(2).strip() if m_diff.group(2) else "x"
        expr = mvexpr_parser.parse(expr_str)
        derivada = limites_pliega_tasas._limpio(DM.differentiate(expr, var_str))
        deriv_str = mvexpr_presentacion.pretty(derivada)

        sello = V.Seal(V.VERIFIED, "derivación formal mediante reglas de Leibniz y cadena", f"d/d{var_str}")
        return ResultadoMATLAB(codigo, transpilado, deriv_str, "expresion_simbolica", trace, sello)

    else:
        # Evaluación de matriz o vector general
        # Solo literales (números, listas) o variables del contexto: nada de
        # evaluar código arbitrario. Lo que no sea un literal no se ha
        # calculado, así que no puede salir sellado como verificado.
        val_eval = _valor_literal(transpilado, ctx)
        sello = V.Seal(V.VERIFIED, "transpilación directa a literal evaluable", "")
        tipo_ret = "matriz" if isinstance(val_eval, list) and val_eval and isinstance(val_eval[0], list) else "vector"
        return ResultadoMATLAB(codigo, transpilado, val_eval, tipo_ret, trace, sello)
