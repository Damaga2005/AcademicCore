# Diseno: asistente de enunciado de Fisica (recomendador + borrador de datos)

Fecha: 2026-12-11. Ambito: `domain/circuits/physics/enunciado.py` y su
gancho en `ui/physics_lab.py`. Corte elegido por el usuario (opcion 1):
dado el texto de un enunciado, proponer la operacion y pre-rellenar el
JSON para que el usuario solo confirme y calcule.

## Contexto

El laboratorio resuelve 198 operaciones registradas, pero el usuario debe
elegir la operacion entre 198 y transcribir los datos con las claves
exactas de la muestra (el motor no inventa datos: `MISSING_INPUT`).
No existe hoy ningun recomendador ni patron equivalente en el repo.

## Diseno

- Determinista, sin LLM, sin red y sin dependencias nuevas.
- Indice por operacion: tokens del identificador, del modulo, del
  docstring y de las claves de su muestra canonica, mas una tabla curada
  de alias ES/CA (frases de examen -> operacion) con peso alto.
- Puntuacion insensible a acentos/mayusculas: alias (10+longitud) +
  coincidencias de tokens ponderadas por fuente (id 3, modulo/claves 2,
  docstring 1). Devuelve top-5 con los terminos que han casado; texto
  sin coincidencias -> sin sugerencia (nunca una operacion al azar).
- Extraccion de datos contra las claves de la muestra de la operacion
  sugerida: numeros con unidad y contexto. Solo se asigna si la unidad
  es compatible con la clave (con conversion corta m/cm/mm/nm/km,
  kg/g, s/min/h, m/s-km/h, eV-J, rad-grados) o si el contexto contiene
  tokens de la clave de forma univoca. Lo ambiguo o sin unidad queda en
  `sin_asignar`; las claves de la muestra no cubiertas, en `faltantes`.
- UI: panel «Enunciado» con boton «Sugerir operacion y datos»; pone el
  bloque y la operacion en los selectores, fusiona lo extraido sobre la
  muestra en el editor JSON y anuncia en la pill los datos que faltan.

## Limites (fuera de este corte)

- No interpreta figuras/dibujos, PDF, fotos ni OCR.
- No descompone ejercicios multiparte: una sugerencia por texto.
- La extraccion no repara redacciones ambiguas: pre-rellena, el usuario
  confirma antes de calcular (el sello del motor no cambia).
- El recomendador no es una operacion del registro: no entra en
  `OPERACIONES` ni en la auditoria 198/198.

## Verificacion

Tests con casos nombrados (cruce de rio, pendulo de Huygens, ciclo Otto,
efecto fotoelectrico, RC, Schrodinger con datos completos) mas bordes:
texto vacio, texto sin coincidencias, datos insuficientes (no inventa)
y navegacion real del panel con qtbot.