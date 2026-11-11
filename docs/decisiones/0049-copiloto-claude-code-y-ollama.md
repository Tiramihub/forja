# ADR-0049: el Copilot usa Claude Code (sin clave de API) y Ollama solo de reserva

**Fecha:** 2026-11-11. **Estado:** aceptada (cambia la respuesta 1 del plan de la fase 6).

**Contexto.**
- El plan de la fase 6 dejaba el Copilot con la API de Claude por defecto (`claude-opus-5-5`), con
  una clave que Adrián pondría en una variable de entorno, y un modelo local como segunda opción.
- Adrián no va a pagar la API. Sí tiene Claude Code instalado y con la sesión de su suscripción, y
  Ollama instalado (RTX 2070 Max-Q de 8 GB y 16 GB de RAM).
- Claude Code tiene un modo sin interfaz (`claude -p`) con salida estructurada por esquema JSON
  (`--json-schema`), sin herramientas (`--tools ""`) y sin guardar la sesión. Una llamada de prueba
  tardó unos 9 s y devolvió el JSON del esquema en `structured_output`.

**Decisión.**
- **Proveedor por defecto: Claude Code.** Forja lanza `claude -p` como proceso con
  `--output-format json`, `--json-schema` (el de las operaciones sobre el grafo),
  `--no-session-persistence`, `--strict-mcp-config` (sin servidores MCP), `--model` (por defecto
  `claude-opus-5-5`, cambiable en ajustes) y su propio `--system-prompt` con el catálogo.
  - **Sin herramientas** (`--tools ""`): el modelo solo responde, no toca ficheros ni ejecuta
    nada. El Bot Legendario es la única excepción: le deja `WebSearch` y `WebFetch`, que traen
    las fuentes que cita el informe.
  - Corre en una carpeta vacía del almacén y con `--setting-sources ""`: no carga ningún
    `CLAUDE.md` ni ajustes, ni del proyecto ni del usuario. Así el contexto personal de Adrián no
    viaja en cada llamada ni cambia cómo responde (sin esto, la respuesta empezaba con su canario).
  - **Nunca con clave de API:** Forja quita `ANTHROPIC_API_KEY` del entorno del proceso. Así
    usa la sesión de Claude Code (la suscripción de Adrián) y no puede gastar dinero de la API.
    Forja nunca lee, pide ni guarda credenciales.
  - Gasta del límite de uso del plan de Adrián. El coste que informa Claude Code es el de lista
    y se guarda solo como referencia.
- **Ollama, solo de reserva.** Se usa únicamente cuando Claude Code no se puede usar: no está
  instalado, no tiene sesión, no hay conexión, el plan llegó a su límite, o falla o tarda más del
  tiempo máximo. Modelo por defecto `gemma4:12b-it-qat` (7,2 GB, el más fuerte que cabe en la
  GPU), con la salida estructurada de Ollama (`format` con el mismo esquema) y **sin
  razonamiento** (`think: false`): con él tardaba 7 veces más y falló una suma. Recibe el catálogo
  resumido (unos 40 tipos: los imprescindibles, los del grafo y los que nombra el mensaje). Ollama
  se actualizó a la 0.40.16.
- **Medido** con la misma idea en español (RSI 14 que cruza 30, EMA 200, 2 ATR, 2R, 1 %) desde un
  grafo vacío: Claude Code dio un grafo válido a la primera en 18 s; el modelo local, al tercer
  intento y en casi 12 min (un 30 % del modelo va a la CPU). Sirve de reserva, no para el día a
  día. `gemma4:e4b-it-qat` (cabe entero en la GPU) iba a 15-22 s por intento, pero repitió el
  mismo error tres veces y no dio un grafo válido: se descartó.
- **Siempre se ve quién respondió.** Cada respuesta lleva su proveedor y su modelo, y el lienzo
  marca las del modelo local, que es bastante más flojo: más reintentos del validador y
  propuestas más simples.
- **El Bot Legendario sin Claude Code** trabaja sin búsqueda web y lo dice en el informe: sin
  fuentes, la idea sale de lo que el modelo sabe.
- Lo demás del plan no cambia: las operaciones se validan antes de llegar al lienzo, `core/` no
  depende de la IA, el Copilot no exporta ni opera, y cada conversación queda registrada.

**Consecuencias.**
- 0 € de más: sin clave y sin cobro por llamada.
- Cada llamada tarda segundos (unos 9 s la más simple), así que el lienzo muestra que está
  pensando. Sin caché de prompt explícita: Claude Code gestiona la suya.
- El Copilot depende del límite del plan. Si se agota, responde el modelo local, avisando.
- Las pruebas usan un proveedor falso. Las de los proveedores reales (Claude Code y Ollama) llevan
  la marca `ia` y no corren en la batería normal.
