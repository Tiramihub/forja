# Fondeo

Material para operar cuentas fondeadas con Forja (fases 6 y 12, ADR-0058).

- [`empresas.json`](empresas.json): catálogo de empresas de fondeo de forex/CFD que permiten EA
  (45 a 2026-11-23), con la plataforma, si tienen MT5, su política de EA, las condiciones, la oferta
  vista y las fuentes. Solo 13 están verificadas en la web de la propia empresa; el resto, en
  comparadores. Las reglas y las ofertas cambian: comprueba antes de comprar.
- [`perfil-generico-2-fases.json`](perfil-generico-2-fases.json): el perfil de challenge que usa
  `forja fondeo` mientras no esté el de tu empresa (no es de ninguna).
- [`perfiles/`](perfiles/README.md): perfiles de challenges reales (FTMO 2-Step y 1-Step, The5ers
  High Stakes, FundedNext Stellar 2-Step 25K y FXIFY Two Phase Standard), leídos el 2026-11-13, con
  sus fuentes y lo que el modelo aproxima.
- [`ideas-de-ventaja.md`](ideas-de-ventaja.md): hipótesis de ventaja para un challenge, ordenadas.
- [`codebase/`](codebase/README.md): 15 EA de la MQL5 Code Base leídos; 4 reconstruidos como grafos
  y medidos con el perfil de FTMO 2-Step (ninguno pasa la validación), y por qué no los otros 11.
- [`bancos-de-estrategias.md`](bancos-de-estrategias.md): dónde buscar reglas candidatas, y qué pasa
  con la biblioteca de StratOS.

## Lo más importante del catálogo

- **«Permite EA» casi nunca es sin condiciones.** FundedNext solo en cuentas de menos de 50 000;
  The5ers pide el código fuente propio y aprobación previa por escrito; FXIFY aprueba cada EA y no
  los deja en financiación instantánea; FTMO limita a 200 órdenes a la vez y 2000 posiciones por día; Alpha
  Capital, For Traders y FTUK solo permiten EA de gestión de riesgo (según Propvator). Goat Funded
  Trader y Blueberry Funded, solo EA propios (Blueberry, además, declarado al soporte antes de
  operar), y Goat no deja usar VPS.
- **Ojo con las trampas:** Top One Trader solo deja EA en el challenge, no en la cuenta financiada
  (la que paga); Maven no permite EA en absoluto, aunque salga en las ofertas.
- **Un EA de Forja es código propio** (se genera desde tu grafo), que es lo que piden las más
  estrictas.
- **Sin MT5 no sirve:** Lark Funding, ThinkCapital, Ment Funding y Nordic Funder no tienen MT5.
- **Las ofertas son del 2026-11-23** (códigos de Prop Firm Match y Propvator) y caducan; las de E8
  Markets y Atmos Funded acaban el 2026-11-26.
