# CI-9 · Ejercicios reales de DE y CA contra el motor

Fecha: 2026-12-07. Objetivo: el criterio §21.3 (b) de CI-9 con ejercicios **reales**
que tengan **solución oficial**, resueltos por el motor del laboratorio.

## Reglas de la validación (AGENTS.md, regla 11)

1. **El motor resuelve; el test solo comprueba.** De la fuente se transcriben solo:
   el enunciado (circuito tal como se dibuja, datos en sus unidades, lo que se pide)
   y la respuesta oficial. Nunca ecuaciones resueltas a mano, valores derivados,
   áreas calculadas, temperaturas deducidas ni la respuesta metida en el netlist.
2. La respuesta esperada sale **de la fuente oficial**, no del motor.
3. Cada caso declara: fuente (documento, página/ejercicio), respuesta oficial,
   llamada al motor, respuesta del motor, tolerancia (y por qué) y estado.
4. Estados: **coincide** · **discrepa** · **parcial** (el test hace parte del trabajo) ·
   **no soportado** (el motor no produce la magnitud) · **excluido** (motivo).
   Solo «coincide» cuenta como resuelto.
5. Prohibido: casos especiales en el motor, reescribir el enunciado para que pase,
   saltar los que fallan. Los fallos se catalogan.
6. Un conjunto que coincide valida solo esos ejercicios, no el motor en general.

## Formato de cada caso

```
### <COLECCION>-<n>
- Fuente: <PDF>, pág. <p>, ejercicio <n>
- Enunciado: <resumen fiel, 1-3 líneas>
- Datos: <los del enunciado, con unidades>
- Se pide: <magnitud>
- Respuesta oficial: <valor y unidad, tal cual>
- Netlist (transcrito): <SPICE o circuits/1>
- Llamada al motor: <import y función exactos>
- Respuesta del motor: <valor>
- Tolerancia: <p.ej. 1 %> porque <...>
- Estado: coincide | discrepa | parcial | no soportado | excluido
- Motivo/nota: <si aplica>
```

Las redes se guardan aparte en `redes/<id>.net` (SPICE) y el catálogo las referencia.
El JSON de ejercicio, si se usa, es `circuits-exercise/1` (Anexo B.2).

## Cómo invocar el motor

No inventar la API: leer primero
- `docs/labs/CIRCUITS_LAB.md` §9 y §10 (dispositivos y analógico),
- `tests/test_circuits_ci9_*.py` (llamadas de ejemplo),
- `src/academic_core/domain/circuits/circuits/` (punto de entrada público).

Anotar siempre el import y la llamada exacta usados.

## Salida

Cada colección escribe **solo** en su carpeta:
- `CATALOGO.md` (todos los casos intentados, uno por uno),
- `redes/` (netlists),
- `INFORME.md` (recuento: en alcance, coincide, discrepa, parcial, no soportado,
  excluido; qué queda pendiente).

No editar código del motor ni ficheros fuera de la carpeta. Si falta una función
general, se anota como carencia en el informe, no se implementa aquí.
