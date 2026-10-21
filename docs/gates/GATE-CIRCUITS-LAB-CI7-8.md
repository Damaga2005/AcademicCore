# Gate: CI-7 ola 8 — la trayectoria en la carta de Smith

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 («Smith (Z y Y, con
círculos de VSWR y trayectorias)») · Código:
`src/academic_core/domain/engineering/circuits/smith.py` (nuevo),
`src/academic_core/ui/smith.py`, `src/academic_core/ui/engineering.py` ·
Pruebas: `tests/test_circuits_ci7_trayectoria.py` (8).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| La trayectoria de la carga en la carta | ✅ | `circuits/smith.py::trayectoria_smith` ✓ |
| El círculo de ROE / **VSWR** | ✅ | el que ya se pintaba ✓, con su nombre ✓ (`1/|Γ|` ✓) |
| Conectado | ✅ | el botón de la carta pide la longitud eléctrica ✓ |
| La geometría sigue siendo **pura** | ✅ | `layout_smith` recibe la trayectoria ✓ |

## 2. La física, verificada con dos propiedades

Cuando la carga se mueve a lo largo de una **línea sin pérdidas**, su `Γ` **rota**
sobre el círculo de ROE ✓. Las dos propiedades del giro ✓ (los oráculos ✓):

- **`|Γ|` no cambia** ✓ (el círculo es de `|Γ|` constante ✓) — comprobado sobre
  12 puntos ✓;
- **el ángulo cambia `−2·βl`** ✓ — con `βl = 45°` el `Γ` gira `−90°` ✓: desde el
  eje real negativo, el giro horario lo lleva al eje imaginario **positivo**
  ✓ (comprobado ✓).

El giro lo hace el motor de RF con el **mismo** mapa que el resto ✓
(`rf.smith.rotate_along_line` ✓): aquí solo se le da la longitud eléctrica en
grados ✓.

## 3. Lo declarado

- Se dibuja la carta de **impedancia** (Z ✓); la de **admitancia** (Y ✓) y la
  carta de **potencia** quedan para la ola siguiente ✓.
- La trayectoria se calcula con la línea **sin pérdidas** ✓ (β real ✓); una línea
  con pérdidas daría una espiral ✗ y no se dibuja ✗ → se declara ✓.

## 4. Lo que queda de CI-7

- Los instrumentos: **generador**, **analizador de espectro** y **trazador** ✗.
- Los gráficos: **lugar de raíces**, **diagrama polo-cero**, **diagrama de ojo**,
  **espectro**, **diagrama de bloques** y **parámetros S** ✗ — el núcleo ya los
  soporta ✓.
- Las **asíntotas superpuestas** del Bode ✗ (las tiene que dar el servicio ✓).

## 5. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_trayectoria.py` (nuevo) | 8 |
| `tests/ -k circuits` | 1371 |
