# ADR-0041: Forja se trabaja en local; GitHub es solo una copia privada

**Fecha:** 2026-11-09. **Estado:** aceptada (Adrián, 2026-11-09).

**Contexto.**
- Forja es para uso personal de Adrián (§1). El repositorio de GitHub es **privado**, pero la CI
  (GitHub Actions) gasta minutos de pago en un repositorio privado. El 2026-11-09 dejó de
  arrancar por la facturación de la cuenta, y con ella se paraban las fusiones.
- Adrián no quiere depender de nada de pago ni de publicar nada: el código es para él.

**Decisión.**
- **La puerta para fusionar es la batería local** (`uv run pytest`, `uv run ruff check .`,
  `uv run mypy core` y las pruebas de la web: `npm run lint`, `npx tsc --noEmit`, `npx vitest run`,
  y Playwright cuando se toca el flujo), con las pruebas `mt5` cuando aplican. Se fusiona en la
  rama `main` local.
- GitHub queda como **copia de seguridad privada**: subir ramas no cuesta nada. No se abren PRs
  ni se espera a la CI.
- Los flujos de `.github/workflows/` solo se lanzan a mano (`workflow_dispatch`): ya no corren
  solos en cada subida ni gastan minutos.

**Consecuencias.**
- El historial de `main` tiene los merges locales; los PR #12 y #13 de GitHub quedan como
  estaban.
- Si algún día se quiere CI, basta con volver a poner `push` y `pull_request` en los flujos.
