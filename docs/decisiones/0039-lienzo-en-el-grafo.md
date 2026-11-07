# ADR-0039: los grupos y las notas del lienzo van en el grafo, como vista

**Fecha:** 2026-11-07. **Estado:** aceptada (respuesta 9 del plan de la Fase 4: macro-nodos solo en
el lienzo, con el grafo guardado plano). Adrián la revisa al leer el cierre de la fase.

**Contexto.**
- El lienzo necesita guardar dos cosas que no son lógica: los **macro-nodos** (agrupar nodos y
  plegarlos en uno) y las **notas sueltas** sobre el lienzo.
- El grafo JSON es la única fuente de verdad (principio 7). Si esto fuera aparte (en la base de
  proyectos), el JSON descargado o exportado en un ZIP perdería los grupos y las notas.
- La respuesta 9 pide que el motor y el generador no cambien: el grafo debe seguir plano.

**Decisión.**
- El grafo admite un campo opcional `lienzo` con `grupos` (id, nombre, nodos, plegado y posición
  del macro-nodo) y `notas` (id, texto y posición). Sigue siendo el esquema 1.1: un grafo sin
  `lienzo` es exactamente el de antes.
- Los nodos siguen todos en `nodos`, sin anidar. El motor y el generador no leen `lienzo`.
- **Hashes:** `lienzo` nunca entra en el de lógica ni en el de familia (no suma a la N ni cambia
  la identidad en el registro). Entra en el completo solo si existe, así que **ningún grafo ya
  guardado cambia de hash**. Agrupar o escribir una nota crea otra versión, como mover un nodo.
- Pydantic comprueba que cada grupo apunte a nodos que existen, que un nodo no esté en dos grupos
  y que no se repitan ids. El lienzo los mantiene al borrar o renombrar nodos.

**Consecuencias.**
- El EA lleva el grafo completo incrustado, también el lienzo: la vuelta `grafo_de_mq` lo
  recupera. El resto del código del EA no cambia.
- Un Forja anterior a esta versión no leería un grafo con `lienzo` (el esquema prohíbe campos
  desconocidos). No hay copias anteriores fuera de este repositorio.
