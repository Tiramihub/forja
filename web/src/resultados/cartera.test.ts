import { describe, expect, it } from "vitest";
import { tipoDeCarpeta } from "./datos";
import { pctTexto } from "./PantallaCartera";

describe("pantallas de la fase 6a", () => {
  it("reconoce sus carpetas", () => {
    expect(tipoDeCarpeta("resultados/propfirm-abc")).toBe("propfirm");
    expect(tipoDeCarpeta("resultados/portafolio-abc")).toBe("portafolio");
    expect(tipoDeCarpeta("resultados/vigilancia-ref-1")).toBe("vigilancia");
  });
  it("escribe los porcentajes sin inventar cifras", () => {
    expect(pctTexto(0.123)).toBe("12.3 %");
    expect(pctTexto(null)).toBe("—");
    expect(pctTexto(Number.NaN)).toBe("—");
  });
});
