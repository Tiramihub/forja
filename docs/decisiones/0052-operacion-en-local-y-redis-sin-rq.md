# ADR-0052: la operación de la fase 7b: papel en el PC, interruptor por fichero y Redis sin RQ

**Fecha:** 2026-11-11. **Estado:** aceptada (plan de la fase 7, §5 y §6; respuestas 1 y 2;
concreta ADR-0019 y ADR-0035).

**Contexto.**
- §12 pone el papel propio en el servidor Oracle, y §3 los workers remotos con Redis y RQ. La
  respuesta 1 del plan deja Oracle para cuando Adrián cree la cuenta: primero el PC.
- El plan pide que el interruptor manual deje al EA «una orden de parar por variable global». Una
  variable global del terminal solo la pone algo que corre dentro de MetaTrader: desde fuera no
  hay manera sin un paquete de MetaTrader para Python, que no existe para Python 3.14.
- RQ necesita `fork`, que Windows no tiene (ADR-0035), y la API corre en el PC.

**Decisión.**
- **Papel propio, en el PC y para cripto.** `core/vivo` corre el mismo motor sobre la ventana
  reciente (con su calentamiento) y opera desde el inicio del papel: el estado es el de un
  backtest de esas barras. Las barras vienen de la API pública de datos de Binance
  (`data-api.binance.vision`, sin cuenta). Binance no da ask: spread fijo de 1 punto básico del
  precio de la primera barra, guardado en la sesión. El resto de activos va por el EA en la demo
  y el watchdog, que reportan al mismo panel.
- **Deriva y semáforo** contra el abanico de Monte Carlo de la validación (5 %–95 %): rojo por
  debajo del 5 % o si el watchdog alerta; amarillo entre el 5 % y el 25 %; verde si no. Forja
  **solo propone** el color: no cambia nada en ninguna cuenta.
- **Interruptor del EA por fichero.** El EA generado mira `Common\Files\Forja\parar_<id>.txt`
  una vez por segundo, fuera del tester: mientras exista, cierra lo suyo, borra sus pendientes y
  no abre nada. Es la misma carpeta del volcado del watchdog. El interruptor del papel es un
  fichero `parar` en su sesión. El automático son el Guardian y el kill switch (fase 6).
- **Alertas:** al panel siempre; fuera, un globo de Windows y, solo si Adrián pone
  `FORJA_TELEGRAM_TOKEN` y `FORJA_TELEGRAM_CHAT`, Telegram. Forja nunca pide ni guarda el token.
- **Redis sin RQ.** `workers/cola_redis.py` implementa la misma interfaz de la cola con listas y
  hashes de Redis. Con `FORJA_REDIS_URL`, los trabajos largos de cálculo van a Redis y los toma
  `forja worker` (en el PC o en Linux); los de MT5 siguen en la cola local del PC (ADR-0009).
- **Docker Compose** con la API (y la web compilada), Redis y un worker; la API solo se publica en
  el `127.0.0.1` de la máquina, porque no tiene usuarios.

**Consecuencias.**
- §3 y §12 marcan el cambio. El servidor Oracle queda para cuando exista la cuenta: la misma
  imagen y el mismo worker sirven allí.
- Las instantáneas de los 43 EAs de referencia cambian (el interruptor), y todos compilan sin
  avisos. En el tester el interruptor no actúa: la paridad no cambia.
- Un worker en otra máquina necesita su copia del almacén (los mismos datos y el registro):
  en Docker Compose es un volumen compartido.
