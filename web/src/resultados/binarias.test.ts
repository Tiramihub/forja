import { describe, expect, it } from "vitest";
import { NOMBRE_TIPO, tipoDeCarpeta } from "./datos";
import { acierto, ETAPAS_BINARIAS } from "./PantallaBinarias";

describe("binarias", () => {
  it("distingue la campaña binaria de una regla", () => {
    expect(tipoDeCarpeta("resultados/binarias-0123456789abcdef")).toBe("binarias");
    expect(tipoDeCarpeta("resultados/binaria-0123456789abcdef")).toBe("binaria");
    expect(NOMBRE_TIPO.binarias).toBe("Campaña binaria");
  });
  it("da el acierto con un decimal y el embudo completo", () => {
    expect(acierto(0.5556)).toBe("55,6 %");
    expect(acierto(null)).toBe("—");
    expect(ETAPAS_BINARIAS.map(([k]) => k)).toContain("rentables");
  });
});
