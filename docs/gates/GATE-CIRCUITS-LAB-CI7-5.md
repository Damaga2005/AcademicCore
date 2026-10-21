# Gate: CI-7 ola 5 — la carta de Smith

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 (Smith con Z y Y,
círculos de ROE y trayectorias) · Código: `src/academic_core/ui/smith.py`
(nuevo), `src/academic_core/ui/engineering.py` · Pruebas:
`tests/test_circuits_ci7_smith.py` (10).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| La carta de Smith | ✅ | `ui/smith.py`: la rejilla, el punto de carga y el círculo de ROE ✓ |
| Las circunferencias de resistencia constante | ✅ | las del motor de RF (`rf.smith.resistance_circle` ✓) ✓ |
| Los arcos de reactancia constante | ✅ | `rf.smith.reactance_circle` ✓ |
| El círculo de ROE | ✅ | el de |Γ| constante que pasa por la carga ✓ |
| Conectado a la interfaz | ✅ | el botón «Carta de Smith…» del panel ✓ |
| La geometría es **pura** y comprobable | ✅ | `layout_smith` (sin Qt ✓) ✓ |

## 2. La geometría, verificada

La carta se construye con la **propiedad del mapa** ✓, comprobada contra el
propio motor de RF ✓:

- el círculo de `R = 1` tiene el centro en `1/2` y el radio `1/2` ✓ (el mapa
  `|Γ − r/(r+1)| = 1/(r+1)` ✓);
- el de `R = 0` **es** la circunferencia unidad ✓ (tangente en el origen ✓);
- una carga puramente resistiva `Z = Z0/3` da `Γ = (1/3−1)/(1/3+1) = −1/2` ✓ —
  el mismo número que da `rf.smith.z_to_gamma_full` ✓ (el oráculo del test ✓).

## 3. Lo declarado

- Se dibuja la **carta de impedancia** (Z ✓); la de admitancia (Y ✓) y las
  **trayectorias** (la rotación a lo largo de la línea de Lossless ✓, que el
  motor tiene ✓: `rf.smith.rotate_along_line` ✓) quedan para la ola
  siguiente ✓.
- La rejilla va en gris y el punto de carga lleva su etiqueta ✓: el color nunca
  es la única señal (§17.7 ✓).

## 4. Lo que queda de CI-7

- Las **asíntotas superpuestas** del Bode ✗ (las tiene que dar el servicio ✓).
- Los gráficos que faltan: **Nyquist**, **lugar de raíces**, **diagrama
  polo-cero**, **trayectorias en la carta de Smith**, **diagrama de ojo**,
  **espectro**, **diagrama de bloques** y **parámetros S** ✓ — el núcleo ya los
  soporta ✓.
- Los instrumentos que faltan: **generador**, **multímetro**, **analizador de
  espectro** y **trazador** ✓.

## 5. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_smith.py` (nuevo) | 10 |
| `tests/ -k circuits` | 1350 |
