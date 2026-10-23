# Gate: CI-2 ola 16 — El transformador ideal `T` en el MNA simbólico

Fecha: 2026-10-17 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.11 (cálculo simbólico y
formato de expresiones) y §4.12 (segundo camino independiente) · Código:
`domain/engineering/circuits/mna_simbolico.py` (dos incógnitas de rama para `T` y su
estampado, copiado de `mna/problem.py` §F8-G; `_en_alcance` lo admite) y
`domain/engineering/circuits/simbolico.py` (`_resistivo` conserva el transformador y
`_valores_reales` incluye su razón) · Pruebas:
`tests/test_circuits_mna_transformador.py` (7 nuevas). La UI no cambia: solo viaja el
texto.

Las olas 14 y 15 declaraban el **transformador ideal `T`** fuera del MNA simbólico
(el motor numérico ya lo llevaba, §F8-G; el simbólico no). Era la última pieza que
faltaba del §4.11. Esta ola lo cierra: `T` entra con sus **dos** incógnitas de rama
(una por devanado) y el estampado **copiado** del motor numérico, de modo que la razón
de espiras sale simbólica o numérica y el segundo camino la certifica.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| `T` entra en `Z(s)`/`H(s)` | ✔ | `test_el_transformador_refleja_la_carga_del_secundario`, `test_la_h_de_un_transformador_es_la_razon` |
| **Dos** incógnitas de rama (una por devanado) | ✔ | el paso dice `4 incógnitas (2 nudos + 2 ramas)`; `test_dos_devanados_son_dos_incognitas` |
| Estampado **copiado** del motor numérico | ✔ | misma fila `V(3)-V(4)-n·(V(1)-V(2))=0` y `i1+n·i2=0` que `mna/problem.py` §F8-G |
| Ley de reflexión, en los dos sentidos | ✔ | `R/n²` visto del secundario y `n²·R` visto del primario: `test_el_transformador_refleja_la_carga_del_primario` |
| La razón puede ser un **símbolo** | ✔ | `simbolos={"T1": "n1"}` → `Z = R/n1²`, `test_la_razon_de_espiras_es_un_simbolo` |
| Aritmética **exacta**: nada de `float` | ✔ | la razón es `Fraction` (o el polinomio de un monomio) y las cuentas son de polinomios de Laurent |
| Segundo camino **independiente** y exacto | ✔ | `_resistivo` conserva `T` y Thévenin (`Z`)/`resolver_dc` (`H`) llevan el transformador: coinciden en varios `s` reales |
| Se sigue prefiriendo la forma UPC `//` cuando existe | ✔ | las suites del `simbolico` serie/paralelo siguen verdes sin tocar sus textos |
| Sin aproximar: lo no cubierto se declara | ✔ | un `T` como **corriente de control** de otra fuente → `_Fuera` → no es del módulo: `test_el_transformador_no_puede_llevar_corriente_de_control` |
| Sin Qt en el dominio | ✔ | `mna_simbolico.py`/`simbolico.py` no importan Qt |
| El servicio lo sirve sin recalcular | ✔ | `test_el_servicio_resuelve_el_transformador` (`EngineeringService.equivalente_simbolico`) |

**Pruebas**: 7 en `tests/test_circuits_mna_transformador.py` (la reflexión del
secundario y del primario, la razón simbólica, la H del transformador, las dos
incógnitas de rama, el transformador que **no** puede controlar una fuente —que se
declara— y el servicio). Sin regresiones en el lote del área (simbólico, MNA,
dependientes, barrido, dominio, CI-2/CI-3 y UI).

## 2. Decisiones

1. **El estampado se copia, no se reinventa.** `T` es la única pieza con **dos**
   incógnitas de rama; el estampado es exactamente el del motor numérico
   (`mna/problem.py` §F8-G): fila `k1` → `V(3)-V(4)-n·(V(1)-V(2)) = 0`, fila `k2` →
   `i1 + n·i2 = 0`, con `i1`/`i2` inyectadas en los cuatro nudos de los devanados. Así
   el simbólico y el numérico no pueden divergir.
2. **La razón vive donde el motor la lee.** No hay un campo nuevo: es `c.value`
   (adimensional) y su **símbolo** sale de `simbolos[c.ref]`, igual que una
   resistencia. Reutiliza `_ganancia` tal cual.
3. **El segundo camino se extiende, no se salta.** `_resistivo` (el transformado
   numérico del contraste) **descartaba** el transformador; ahora lo conserva con su
   razón (en su unidad base `1`), de modo que Thévenin (`Z`)/`resolver_dc` (`H`) —que
   ya soportan `T`— lo comprueban de verdad. `_valores_reales` incluye la razón para
   la doble vista numérica.
4. **Un devanado no es una rama de control.** Usar `T` como `control_ref` de H/F no
   tiene sentido en el motor numérico (`dependent.py` lo rechaza): el simbólico lo
   detecta en `control()` y **declara** (`_Fuera` → `UNSUPPORTED`), sin estampar algo
   falso.

## 3. Límites que quedan

- **No lineales fuera.** Diodos, transistores y op-amp con saturación siguen fuera del
  MNA simbólico (requieren punto de trabajo); se declaran.
- **`TOPE_MNA = 8` incógnitas.** Cada transformador suma **dos**; una red con varios
  transformadores o muchos nudos se declara `LIMIT_EXCEEDED` en vez de colgarse.
- **La expresión puede no ser mínima.** Sin GCD polinómico, `Z = 10/n1²` puede
  escribirse `1/(1/10*n1*n1)`; correcta y evaluable, se declara que no es canónica.
- **Sin dibujo del transformador en el simbólico.** El símbolo `T` de la biblioteca y
  el dibujo del circuito transformado (§6.4/CI-3) siguen su propio camino.
