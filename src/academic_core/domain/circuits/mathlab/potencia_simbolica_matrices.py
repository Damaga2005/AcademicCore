# SPDX-License-Identifier: MIT
"""Potencia simbolica de matrices, en el bloque escindido de ``matrices_avanzadas.py``.

Procedencia: escisión por tema de ``matrices_avanzadas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``matrices_avanzadas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, operaciones matriciales analíticas avanzadas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: PotenciaSimbolicaResultado, potencia_simbolica.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from academic_core.domain.circuits.mathlab.matrices_operaciones import (
    multiplicar_matrices,
)
from academic_core.domain.circuits.mathlab.matriz_adjunta import inversa_por_adjunta
from academic_core.domain.circuits.mathlab.potencia_matriz import potencia_matriz


@dataclass(frozen=True)
class PotenciaSimbolicaResultado:
    metodo: str                                   # "ciclica", "nilpotente", "diagonalizable"
    periodo: int | None                           # periodo si es cíclica (ej. 4)
    casos: list[tuple[str, list[list[Fraction]]]] # [(condicion, matriz_resultado)]
    formula_general: list[list[str]]              # matriz de expresiones analíticas en función de n
    P: list[list[Fraction]] | None = None
    autovalores: list[Fraction] | None = None
    P_inv: list[list[Fraction]] | None = None
    sello: str = "verificado"

    def evaluar_en(self, n: int) -> list[list[Fraction]]:
        """Evalúa la potencia simbólica en un entero n ≥ 0."""
        if not isinstance(n, int) or n < 0:
            raise ValueError("n debe ser un entero no negativo")
        m = len(self.formula_general)
        if n == 0:
            return [[Fraction(1 if i == j else 0) for j in range(m)] for i in range(m)]

        if self.metodo == "ciclica":
            if self.periodo is None or self.periodo <= 0:
                raise ValueError("periodo no definido")
            idx = n % self.periodo
            for cond, mat in self.casos:
                if f"n ≡ {idx}" in cond or f"n = {idx}" in cond:
                    return mat
            return self.casos[idx][1]

        elif self.metodo == "nilpotente":
            for cond, mat in self.casos:
                if cond == f"n = {n}":
                    return mat
                if "n >=" in cond:
                    k_str = cond.split(">=")[1].strip()
                    if n >= int(k_str):
                        return mat
            return self.casos[-1][1]

        elif self.metodo == "diagonalizable":
            if self.P is None or self.autovalores is None or self.P_inv is None:
                raise ValueError("descomposición espectral no disponible")
            Dn = [self.autovalores[k] ** n for k in range(m)]
            res = []
            for i in range(m):
                fila = []
                for j in range(m):
                    val = sum(self.P[i][k] * Dn[k] * self.P_inv[k][j] for k in range(m))
                    fila.append(val)
                res.append(fila)
            return res
        else:
            raise ValueError(f"método desconocido: {self.metodo}")


def potencia_simbolica(A: Any, trace: Any = None) -> PotenciaSimbolicaResultado:
    """Calcula la potencia simbólica A^n para cualquier exponente natural n.

    Detecta automáticamente la estructura intrínseca del operador:
    1. Cíclica / Periódica: A^p = I (con p minimal) => A^n = A^(n mod p).
    2. Nilpotente: A^k = 0 (con k <= m) => A^n = 0 para n >= k.
    3. Diagonalizable: A = P · D · P^-1 => A^n = P · D^n · P^-1.

    Oráculo dual (Evidence Before Claims):
    Verifica para n ∈ {1, 2, 3, 4, 5} que evaluar_en(n) coincide exactamente
    con la multiplicación directa iterativa potencia_matriz(A, n)."""
    from academic_core.domain.circuits.mathlab import diagonalizacion

    if not isinstance(A, (list, tuple)) or len(A) == 0:
        raise ValueError("la matriz no puede ser vacía")
    m = len(A)
    if any(len(row) != m for row in A):
        raise ValueError("la matriz debe ser cuadrada")

    M = [[Fraction(str(x)) for x in row] for row in A]
    I_mat = [[Fraction(1 if i == j else 0) for j in range(m)] for i in range(m)]

    # 1. Chequeo de nilpotencia (A^k == 0 para k <= m)
    es_nilpotente = False
    indice_k = None
    if all(M[i][j] == 0 for i in range(m) for j in range(m)):
        es_nilpotente = True
        indice_k = 1
        potencias = [I_mat, M]
    else:
        potencias = [I_mat, M]
        actual = M
        for k in range(2, m + 2):
            prod = multiplicar_matrices(actual, M, paso_a_paso=False).resultado
            potencias.append(prod)
            if all(prod[i][j] == 0 for i in range(m) for j in range(m)):
                es_nilpotente = True
                indice_k = k
                break
            actual = prod

    if es_nilpotente:
        casos = []
        for p in range(1, indice_k):
            casos.append((f"n = {p}", potencias[p]))
        casos.append((f"n >= {indice_k}", [[Fraction(0) for _ in range(m)] for _ in range(m)]))
        formula = [[f"0 para n >= {indice_k}" if M[i][j] != 0 else "0" for j in range(m)] for i in range(m)]
        res = PotenciaSimbolicaResultado(
            metodo="nilpotente",
            periodo=None,
            casos=casos,
            formula_general=formula,
        )
    else:
        # 2. Chequeo de ciclicidad (A^p == I para p <= 16)
        periodo_p = None
        if all(M[i][j] == I_mat[i][j] for i in range(m) for j in range(m)):
            periodo_p = 1
            potencias_cic = [I_mat]
        else:
            actual = M
            potencias_cic = [I_mat, M]
            for p in range(2, 17):
                prod = multiplicar_matrices(actual, M, paso_a_paso=False).resultado
                if all(prod[i][j] == I_mat[i][j] for i in range(m) for j in range(m)):
                    periodo_p = p
                    break
                potencias_cic.append(prod)
                actual = prod

        if periodo_p is not None:
            casos = []
            for r in range(periodo_p):
                casos.append((f"n ≡ {r} (mod {periodo_p})", potencias_cic[r]))
            formula = [[f"A^(n mod {periodo_p})[{i}][{j}]" for j in range(m)] for i in range(m)]
            res = PotenciaSimbolicaResultado(
                metodo="ciclica",
                periodo=periodo_p,
                casos=casos,
                formula_general=formula,
            )
        else:
            # 3. Chequeo de diagonalizabilidad sobre Q
            try:
                P_mat, D_vals = diagonalizacion.diagonalizar(M, trace)
                vals = [Fraction(v) for v in D_vals]
                P_mat = [[Fraction(x) for x in row] for row in P_mat]
                P_inv = inversa_por_adjunta(P_mat, paso_a_paso=False).resultado

                # Construir fórmulas término a término
                formula = []
                for i in range(m):
                    fila_f = []
                    for j in range(m):
                        terminos = []
                        for k in range(m):
                            c_k = P_mat[i][k] * P_inv[k][j]
                            lam = vals[k]
                            if c_k == 0:
                                continue
                            if lam == 0:
                                continue
                            elif lam == 1:
                                terminos.append(str(c_k))
                            elif lam == -1:
                                if c_k == 1:
                                    terminos.append("(-1)^n")
                                elif c_k == -1:
                                    terminos.append("-(-1)^n")
                                else:
                                    terminos.append(f"({c_k})·(-1)^n")
                            else:
                                if c_k == 1:
                                    terminos.append(f"({lam})^n")
                                elif c_k == -1:
                                    terminos.append(f"-({lam})^n")
                                else:
                                    terminos.append(f"({c_k})·({lam})^n")
                        texto_f = " + ".join(terminos) if terminos else "0"
                        texto_f = texto_f.replace("+ -", "- ")
                        fila_f.append(texto_f)
                    formula.append(fila_f)

                res = PotenciaSimbolicaResultado(
                    metodo="diagonalizable",
                    periodo=None,
                    casos=[],
                    formula_general=formula,
                    P=P_mat,
                    autovalores=vals,
                    P_inv=P_inv,
                )
            except Exception as exc:
                raise ValueError(f"UNSUPPORTED: la matriz no es cíclica, ni nilpotente, ni diagonalizable sobre ℚ ({exc})")

    # Verificación de camino dual (Evidence Before Claims)
    for n_test in (1, 2, 3, 4, 5):
        eval_mat = res.evaluar_en(n_test)
        dir_mat = potencia_matriz(M, n_test, paso_a_paso=False).resultado
        for i in range(m):
            for j in range(m):
                if eval_mat[i][j] != dir_mat[i][j]:
                    raise ValueError(f"INTERNAL: discrepancia en potencia simbólica n={n_test} en [{i}][{j}]: "
                                     f"fórmula={eval_mat[i][j]} vs directo={dir_mat[i][j]}")

    return res
