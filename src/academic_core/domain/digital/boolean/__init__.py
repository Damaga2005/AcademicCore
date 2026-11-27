# SPDX-License-Identifier: MIT
"""Álgebra de Boole simbólica (DL-0): AST, lector, tabla de verdad y canónicas."""

from academic_core.domain.digital.boolean.canonical import (
    Paso,
    expandir_a_canonica,
    maxterm,
    minterm,
    pi_texto,
    pos_canonica,
    sigma_a_pi,
    sigma_texto,
    sop_canonica,
    tabla_a_funcion_pasos,
)
from academic_core.domain.digital.boolean.expr import (
    And,
    BoolExpr,
    Const,
    Iff,
    Implies,
    Nand,
    Nor,
    Not,
    Or,
    Var,
    Xnor,
    Xor,
    and_,
    evaluate,
    or_,
    to_text,
    variables,
    xor_,
)
from academic_core.domain.digital.boolean.parse import (
    MAX_DEPTH,
    MAX_TEXT,
    BoolParseError,
    FunctionSpec,
    parse_expr,
    parse_function,
)
from academic_core.domain.digital.boolean.truth import (
    MAX_VARIABLES,
    TruthTable,
    gray_order,
    truth_table,
    truth_table_from_indices,
)

__all__ = [
    "MAX_DEPTH", "MAX_TEXT", "MAX_VARIABLES",
    "And", "BoolExpr", "BoolParseError", "Const", "FunctionSpec", "Iff", "Implies",
    "Nand", "Nor", "Not", "Or", "Paso", "TruthTable", "Var", "Xnor", "Xor",
    "and_", "evaluate", "expandir_a_canonica", "gray_order", "maxterm", "minterm",
    "or_", "parse_expr", "parse_function", "pi_texto", "pos_canonica", "sigma_a_pi",
    "sigma_texto", "sop_canonica", "tabla_a_funcion_pasos", "to_text", "truth_table",
    "truth_table_from_indices", "variables", "xor_",
]
