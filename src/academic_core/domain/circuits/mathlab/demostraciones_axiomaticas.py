# SPDX-License-Identifier: MIT
"""Demostraciones axiomaticas de los teoremas, en el bloque escindido de ``teoremas_calculo.py``.

Procedencia: escisión por tema de ``teoremas_calculo.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``teoremas_calculo_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, teoremas fundamentales del cálculo en Rn (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: DemostracionAxiomatica, demostracion_teorema.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.errors import ValidationError


@dataclass(frozen=True)
class DemostracionAxiomatica:
    id_teorema: str
    nombre: str
    referencia: str
    enunciado: str
    lemas_previos: tuple[str, ...]
    pasos: tuple[str, ...]
    conclusion: str

    def texto(self) -> str:
        lemas_txt = "\n  * " + "\n  * ".join(self.lemas_previos) if self.lemas_previos else " (ninguno)"
        pasos_txt = "\n  " + "\n  ".join(f"{i+1}. {p}" for i, p in enumerate(self.pasos))
        return (f"Demostració formal: {self.nombre}\n"
                f"Referència: {self.referencia}\n"
                f"Enunciat: {self.enunciado}\n"
                f"Lemes previs:{lemas_txt}\n"
                f"Passos axiómatics:{pasos_txt}\n"
                f"Conclusió: {self.conclusion}")


_DEMOSTRACIONES: dict[str, DemostracionAxiomatica] = {
    "prop_3_15": DemostracionAxiomatica(
        id_teorema="prop_3_15",
        nombre="Proposició 3.15 (Derivades parcials contínues impliquen diferenciabilitat)",
        referencia="Càlcul Vectorial (Pau Martín 2022), Capítol 9, pp. 103-105",
        enunciado="Sigui U ⊂ ℝⁿ un obert i f: U → ℝ tal que les derivades parcials ∂f/∂x_i existeixen i són contínues en U. Llavors f és diferenciable en U.",
        lemas_previos=(
            "Teorema del Valor Mitjà en 1 variable (Barrow / Lagrange 1D): si g és contínua en [a,b] i derivable en (a,b), g(b)-g(a) = g'(c)(b-a)",
            "Desigualtat triangular en ℝ i norma euclidiana: |h_i| <= ||h|| per a tot i = 1..n",
        ),
        pasos=(
            "Sigui x ∈ U i triem r > 0 tal que B_r(x) ⊂ U. Per a tot increment h amb ||h|| < r, definim els vèrtexs intermedis v_0 = x, v_i = x + ∑_{j=1}^i h_j e_j.",
            "Descomponem l'increment global com a suma telescòpica: f(x+h) - f(x) = ∑_{i=1}^n [f(v_i) - f(v_{i-1})].",
            "En cada segment rectilini [v_{i-1}, v_i], només varia la coordenada i-èsima des de x_i fins a x_i + h_i. Pel Teorema del Valor Mitjà 1D, existeix c_i ∈ [v_{i-1}, v_i] tal que f(v_i) - f(v_{i-1}) = (∂f/∂x_i)(c_i) · h_i.",
            "Restem l'aplicació lineal candidata L(h) = ∇f(x)·h: el residu és R(h) = f(x+h) - f(x) - ∇f(x)·h = ∑_{i=1}^n [(∂f/∂x_i)(c_i) - (∂f/∂x_i)(x)] · h_i.",
            "Com que cada ∂f/∂x_i és contínua en x, per a tot ε > 0 existeix δ_i > 0 tal que si ||c_i - x|| < δ_i llavors |(∂f/∂x_i)(c_i) - (∂f/∂x_i)(x)| < ε/n.",
            "Prenent δ = min(r, δ_1, ..., δ_n), com que c_i ∈ [v_{i-1}, v_i] implica ||c_i - x|| <= ||h|| < δ, s'obté |R(h)| <= ∑_{i=1}^n (ε/n) |h_i| <= ε ||h||.",
            "Per tant, lím_{h→0} |R(h)| / ||h|| = 0, la qual cosa prova per definició que f és diferenciable en x amb Df(x) = ∇f(x).",
        ),
        conclusion="Q.E.D. Les funcions C¹ són diferenciables (C¹(U) ⊂ Diff(U)).",
    ),
    "schwarz": DemostracionAxiomatica(
        id_teorema="schwarz",
        nombre="Teorema de Schwarz (Simetria de les derivades creuades)",
        referencia="Càlcul Vectorial (Pau Martín 2022), Capítol 9, pp. 105-106",
        enunciado="Sigui U ⊂ ℝ² un obert i f: U → ℝ de classe C²(U). Llavors ∂²f/∂x∂y(x, y) = ∂²f/∂y∂x(x, y) per a tot (x, y) ∈ U.",
        lemas_previos=(
            "Teorema del Valor Mitjà 1D aplicat successivament a dues variables",
            "Continuïtat de les derivades segons d'ordre dos",
        ),
        pasos=(
            "Definim la funció doble increment Δ(h, k) = f(x+h, y+k) - f(x+h, y) - f(x, y+k) + f(x, y) per a h, k prou petits no nuls.",
            "Definim la funció auxiliar g(t) = f(t, y+k) - f(t, y), de manera que Δ(h, k) = g(x+h) - g(x).",
            "Pel TVM 1D en x, existeix θ_1 ∈ (0, 1) tal que Δ(h, k) = g'(x + θ_1 h) · h = [∂f/∂x(x + θ_1 h, y+k) - ∂f/∂x(x + θ_1 h, y)] · h.",
            "Aplicant novament el TVM 1D a la variable y respecte a ∂f/∂x, existeix θ_2 ∈ (0, 1) tal que Δ(h, k) = ∂²f/∂y∂x(x + θ_1 h, y + θ_2 k) · h · k.",
            "Simètricament, definint w(s) = f(x+h, s) - f(x, s), Δ(h, k) = w(y+k) - w(y), i aplicant el TVM dues vegades s'obté l'existència de θ_3, θ_4 ∈ (0, 1) tals que Δ(h, k) = ∂²f/∂x∂y(x + θ_3 h, y + θ_4 k) · h · k.",
            "Dividint per h·k ≠ 0 ambdues expressions de Δ(h, k): ∂²f/∂y∂x(x + θ_1 h, y + θ_2 k) = ∂²f/∂x∂y(x + θ_3 h, y + θ_4 k).",
            "Prenent el límit quan (h, k) → (0, 0), per la continuïtat de les derivades segones en (x, y), el costat esquerre tendeix a ∂²f/∂y∂x(x, y) i el dret a ∂²f/∂x∂y(x, y).",
        ),
        conclusion="Q.E.D. Les derivades creuades coincideixen (f_xy = f_yx).",
    ),
    "funcion_inversa": DemostracionAxiomatica(
        id_teorema="funcion_inversa",
        nombre="Teorema de la Funció Inversa (Invertibilitat local C¹)",
        referencia="Càlcul Vectorial (Pau Martín 2022), Capítol 9, pp. 106-110",
        enunciado="Sigui f: U ⊂ ℝⁿ → ℝⁿ de classe C¹ en un entorn de x_0 tal que det Df(x_0) ≠ 0. Llavors existeix un obert V que conté x_0 i un obert W que conté f(x_0) tals que f: V → W és bijecció, amb inversa g = f⁻¹ de classe C¹(W) i Dg(y) = (Df(g(y)))⁻¹.",
        lemas_previos=(
            "Teorema del Punt Fix de Banach en espais mètrics complets",
            "Reducció canònica: x_0 = 0, f(0) = 0 i Df(0) = Id mitjançant f̃(x) = (Df(x_0))⁻¹(f(x_0 + x) - f(x_0))",
        ),
        pasos=(
            "Reducció: sense pèrdua de generalitat suposem x_0 = 0, f(0) = 0 i Df(0) = Id.",
            "Definim la pertorbació no lineal φ(x) = f(x) - x, la qual compleix φ(0) = 0 i Dφ(0) = 0.",
            "Com que Dφ és contínua, existeix r > 0 tal que ||Dφ(x)|| <= 1/2 per a tot x ∈ B_r(0). Pel teorema del valor mitjà, φ és contractiva amb constant 1/2 a la bola tancada.",
            "Per a cada y donat amb ||y|| <= r/2, definim l'aplicació T_y(x) = y - φ(x). Resoldre f(x) = y és equivalent a trobar el punt fix x = T_y(x).",
            "Comprovem que T_y envia B_r(0) a B_r(0): ||T_y(x)|| <= ||y|| + ||φ(x)|| <= r/2 + (1/2)||x|| <= r/2 + r/2 = r.",
            "A més, ||T_y(x_1) - T_y(x_2)|| = ||φ(x_2) - φ(x_1)|| <= (1/2)||x_1 - x_2||, de manera que T_y és una contracció estricta a la bola completa.",
            "Pel Teorema del Punt Fix de Banach, existeix un únic x ∈ B_r(0) tal que T_y(x) = x, és a dir, f(x) = y. Això defineix la inversa local g = f⁻¹.",
            "Finalment, es demostra la diferenciabilitat de g mitjançant la fórmula d'inversió matricial Dg(y) = (Df(g(y)))⁻¹ aprofitant la continuïtat de Df.",
        ),
        conclusion="Q.E.D. f és un difeomorfisme local C¹ al voltant de x_0.",
    ),
    "funcion_implicita": DemostracionAxiomatica(
        id_teorema="funcion_implicita",
        nombre="Teorema de la Funció Implícita",
        referencia="Càlcul Vectorial (Pau Martín 2022), Capítol 9, pp. 110-112",
        enunciado="Sigui F: U ⊂ ℝⁿ × ℝᵐ → ℝᵐ de classe C¹ en un entorn de (x_0, y_0) amb F(x_0, y_0) = 0 i det D_y F(x_0, y_0) ≠ 0. Llavors existeixen oberts V ⊂ ℝⁿ i W ⊂ ℝᵐ amb x_0 ∈ V, y_0 ∈ W i una única funció g: V → W de classe C¹ tal que F(x, g(x)) = 0 per a tot x ∈ V, amb Dg(x) = -(D_y F(x, g(x)))⁻¹ D_x F(x, g(x)).",
        lemas_previos=(
            "Teorema de la Funció Inversa en dimensió n + m",
            "Determinant d'una matriu triangular per blocs: det([A, 0; C, B]) = det(A) · det(B)",
        ),
        pasos=(
            "Definim la funció augmentada Φ: U → ℝⁿ × ℝᵐ donada per Φ(x, y) = (x, F(x, y)).",
            "La matriu Jacobiana de Φ és una matriu triangular per blocs: DΦ(x, y) = [I_n, 0; D_x F(x, y), D_y F(x, y)].",
            "El seu determinant en (x_0, y_0) és det DΦ(x_0, y_0) = det(I_n) · det(D_y F(x_0, y_0)) = det D_y F(x_0, y_0) ≠ 0 per hipòtesi.",
            "Pel Teorema de la Funció Inversa aplicat a Φ a l'entorn de (x_0, y_0), existeix un entorn i una inversa local Ψ = Φ⁻¹ de classe C¹.",
            "Com que la primera component de Φ és la identitat en x, la inversa té la forma Ψ(u, v) = (u, ψ(u, v)) per a una certa funció ψ de classe C¹.",
            "Definim g(x) = ψ(x, 0). Com que (x, 0) = Φ(Ψ(x, 0)) = Φ(x, g(x)) = (x, F(x, g(x))), es dedueix immediatament que F(x, g(x)) = 0.",
            "Derivant la identitat F(x, g(x)) = 0 respecte a x per la regla de la cadena: D_x F(x, g(x)) + D_y F(x, g(x)) · Dg(x) = 0. Com que D_y F és invertible, aïllem Dg(x) = -(D_y F(x, g(x)))⁻¹ D_x F(x, g(x)).",
        ),
        conclusion="Q.E.D. La funció implícita g(x) existeix, és única, C¹, i la seva derivada compleix la fórmula canònica.",
    ),
    "prop_5_15_hessiana": DemostracionAxiomatica(
        id_teorema="prop_5_15_hessiana",
        nombre="Proposició 5.15 (Classificació d'extrems per la forma quadràtica Hessiana)",
        referencia="Càlcul Vectorial (Pau Martín 2022), Capítol 9, pp. 112-113",
        enunciado="Sigui f: U ⊂ ℝⁿ → ℝ de classe C² i x_0 ∈ U un punt crític (∇f(x_0) = 0). Si Hf(x_0) és definida positiva, f té un mínim relatiu estricte en x_0. Si és definida negativa, un màxim relatiu estricte. Si és indefinida, un punt de sella.",
        lemas_previos=(
            "Fórmula de Taylor d'ordre 2 amb residu de Peano: f(x_0+h) = f(x_0) + ∇f(x_0)·h + (1/2) hᵀ Hf(x_0) h + R_2(h) amb R_2(h)/||h||² → 0",
            "Compacitat de l'esfera unitat Sⁿ⁻¹ i Teorema de Weierstrass: una forma quadràtica definida positiva assoleix un mínim m > 0 a Sⁿ⁻¹",
        ),
        pasos=(
            "Com que ∇f(x_0) = 0, el desenvolupament de Taylor és: f(x_0+h) - f(x_0) = (1/2) hᵀ Hf(x_0) h + R_2(h) amb lím_{h→0} R_2(h)/||h||² = 0.",
            "Escrivim h = ||h|| · u, on u = h/||h|| pertany a l'esfera unitat Sⁿ⁻¹ = {u ∈ ℝⁿ : ||u|| = 1}.",
            "Llavors f(x_0+h) - f(x_0) = ||h||² [ (1/2) uᵀ Hf(x_0) u + R_2(h)/||h||² ].",
            "La forma quadràtica q(u) = uᵀ Hf(x_0) u és una funció contínua a l'esfera Sⁿ⁻¹, que és compacta (Heine-Borel). Com que Hf(x_0) és definida positiva, q(u) > 0 per a tot u ∈ Sⁿ⁻¹. Pel Teorema de Weierstrass, existeix m = min_{u∈Sⁿ⁻¹} q(u) > 0.",
            "Com que R_2(h)/||h||² → 0 quan h → 0, existeix δ > 0 tal que si 0 < ||h|| < δ, llavors |R_2(h)/||h||²| < m/4.",
            "Per tant, f(x_0+h) - f(x_0) >= ||h||² [ m/2 - m/4 ] = (m/4) ||h||² > 0 per a tot 0 < ||h|| < δ.",
            "Això demostra que f(x_0+h) > f(x_0) per a tot h en la bola punxada, és a dir, x_0 és un mínim relatiu estricte.",
        ),
        conclusion="Q.E.D. La Hessiana definida positiva caracteritza un mínim local estricte.",
    ),
    "lagrange_teorema_5_17": DemostracionAxiomatica(
        id_teorema="lagrange_teorema_5_17",
        nombre="Teorema de Lagrange (Multiplicadors de Lagrange, Teorema 5.17)",
        referencia="Càlcul Vectorial (Pau Martín 2022), Capítol 9, pp. 113-114",
        enunciado="Sigui f: U ⊂ ℝⁿ → ℝ i g: U → ℝᵐ (m < n) de classe C¹. Sigui M = {x ∈ U : g(x) = 0} i x_0 ∈ M un extrem relatiu de f condicionat a M. Si rang Dg(x_0) = m (lligadura regular), llavors existeixen λ_1, ..., λ_m ∈ ℝ tals que ∇f(x_0) = ∑_{j=1}^m λ_j ∇g_j(x_0).",
        lemas_previos=(
            "Lema 9.3: Si rang Dg(x_0) = m, existeix un menor m × m de Dg(x_0) amb determinant no nul",
            "Teorema de la Funció Implícita (aplicat a les m lligadures)",
        ),
        pasos=(
            "Pel Lema 9.3, com que rang Dg(x_0) = m, reordenant les variables si convé suposem x = (y, z) amb y ∈ ℝᵐ, z ∈ ℝⁿ⁻ᵐ, de manera que det D_y g(y_0, z_0) ≠ 0.",
            "Pel Teorema de la Funció Implícita, existeix un obert V ⊂ ℝⁿ⁻ᵐ al voltant de z_0 i una funció φ: V → ℝᵐ de classe C¹ tal que g(φ(z), z) = 0 per a tot z ∈ V, amb φ(z_0) = y_0.",
            "La funció f restringida a la lligadura M s'expressa localment com a funció lliure de z: h(z) = f(φ(z), z).",
            "Com que x_0 = (y_0, z_0) és un extrem condicionat de f a M, z_0 és un extrem lliure de h en l'obert V. Per tant, pel criteri de primer ordre d'extrems lliures, ∇h(z_0) = 0.",
            "Per la regla de la cadena: (∂h/∂z_k)(z_0) = ∑_{i=1}^m (∂f/∂y_i)(x_0) · (∂φ_i/∂z_k)(z_0) + (∂f/∂z_k)(x_0) = 0 per a tot k = 1..n-m.",
            "D'altra banda, derivant la identitat g(φ(z), z) = 0 respecte a z_k: D_y g(x_0) · (∂φ/∂z_k)(z_0) + ∂g/∂z_k(x_0) = 0, d'on (∂φ/∂z_k)(z_0) = - (D_y g(x_0))⁻¹ · ∂g/∂z_k(x_0).",
            "Definim el vector fila de multiplicadors λᵀ = (∇_y f(x_0))ᵀ · (D_y g(x_0))⁻¹. Això garanteix per definició que ∇_y f(x_0) = ∑_{j=1}^m λ_j ∇_y g_j(x_0).",
            "Substituint en la condició ∇h(z_0) = 0, s'obté immediatament que ∇_z f(x_0) = ∑_{j=1}^m λ_j ∇_z g_j(x_0), completant ∇f(x_0) = ∑_{j=1}^m λ_j ∇g_j(x_0).",
        ),
        conclusion="Q.E.D. El gradient de f és combinació lineal dels gradients de les lligadures en qualsevol extrem regular.",
    ),
}

_ALIASES_DEMOSTRACIONES = {
    "prop_3_15": "prop_3_15",
    "c1_a_diferenciable": "prop_3_15",
    "parciales_continuas": "prop_3_15",
    "schwarz": "schwarz",
    "clairaut": "schwarz",
    "simetria_creuades": "schwarz",
    "funcion_inversa": "funcion_inversa",
    "inversa": "funcion_inversa",
    "teorema_inversa": "funcion_inversa",
    "funcion_implicita": "funcion_implicita",
    "implicita": "funcion_implicita",
    "teorema_implicita": "funcion_implicita",
    "prop_5_15_hessiana": "prop_5_15_hessiana",
    "hessiana": "prop_5_15_hessiana",
    "extrems_hessiana": "prop_5_15_hessiana",
    "lagrange_teorema_5_17": "lagrange_teorema_5_17",
    "lagrange": "lagrange_teorema_5_17",
    "multiplicadors_lagrange": "lagrange_teorema_5_17",
    "teorema_5_17": "lagrange_teorema_5_17",
}


def demostracion_teorema(id_teorema: str) -> DemostracionAxiomatica:
    """Retorna la traça axiomàtica canònica estructurada del Capítol 9 de Càlcul Vectorial (Pau Martín 2022)."""
    clave = str(id_teorema).strip().lower()
    canonical = _ALIASES_DEMOSTRACIONES.get(clave)
    if canonical is None or canonical not in _DEMOSTRACIONES:
        disponibles = ", ".join(sorted(set(_ALIASES_DEMOSTRACIONES.values())))
        raise ValidationError(f"DEMOSTRACION_DESCONOCIDA: Demostració desconeguda «{id_teorema}». Teoremes disponibles: {disponibles}")
    return _DEMOSTRACIONES[canonical]
