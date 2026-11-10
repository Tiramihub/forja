# ADR-0044: cómo mide y actúa el Self-Healer

**Fecha:** 2026-11-09. **Estado:** aceptada (concreta ADR-0018; plan de la fase 5, §5).

**Contexto.**
- ADR-0018 dice qué hace el Self-Healer (recortar el lote, ajustar los stops, desactivar la
  condición que más pierde y pasar a coma en papel, sin reoptimizar en vivo), pero no cómo se
  mide la degradación ni qué es «la condición que más pierde» en un grafo.
- Todo lo que haga tiene que dar lo mismo en el motor y en el EA: es parte de la estrategia y
  pasa por la suite (ADR-0018).

**Decisión.**
- **Un nodo por orden**, `guardian.self_healer`, enganchado a su orden como el resto del Guardian
  (regla G13). Mide los últimos «ventana» cierres completos de su orden (los parciales no cuentan),
  como el Kelly.
- **Degradada**, con al menos «minimo» cierres en la ventana, si se cumple cualquiera:
  - el profit factor baja de «pf_min»;
  - el acierto baja de «acierto_min_pct» (0: sin esta regla);
  - la racha de pérdidas llega a «racha_max» (0: sin esta regla).
- **Mientras está degradada:**
  - el lote se multiplica por «factor_lote»;
  - la distancia del stop inicial se multiplica por «factor_stop» (con riesgo por %, el lote se
    ajusta solo a la nueva distancia);
  - **condiciones desactivables:** el nodo tiene hasta tres entradas de señal opcionales
    (`c1` a `c3`), que el autor del grafo marca así como desactivables. De los cierres de la
    ventana, se suma el neto de los que entraron con cada condición activa; la que suma la pérdida
    mayor queda desactivada: no se abre nada nuevo con ella activa. Una condición que no pierde no
    se desactiva.
- **Coma en papel** (con «pf_coma» > 0): si el profit factor baja de «pf_coma», las entradas
  siguen, pero en papel: no mueven el balance ni ocupan margen, y sus cierres cuentan en la
  ventana. Sale de la coma cuando la ventana vuelve a tener un profit factor de «pf_min» o más.
  Solo con órdenes a mercado cuyas salidas sean stop y objetivo: así el EA puede seguir en papel
  las mismas posiciones, con el precio de cada tick.
- **Nada se reoptimiza en vivo:** los umbrales y los factores son parámetros del grafo y se
  optimizan, si se quiere, como cualquier otro, dentro de muestra.
- El estado (los cierres de la ventana, las condiciones de cada cierre y las posiciones en papel)
  persiste en variables globales del terminal, como el del Guardian.

**Consecuencias.**
- El neto de un cierre en papel es el bruto (sin comisión ni swap, que el EA no puede saber sin
  operar); el papel ocupa sitio en el máximo de posiciones de su orden, como una real.
- El backtest incluye las acciones del Self-Healer; los cierres en papel salen como eventos, no
  como operaciones, y no entran en las métricas.
- Llega en dos pasos: primero la medición, el lote, el stop y las condiciones; después la coma en
  papel. Cada uno con su referencia y su paridad real.
