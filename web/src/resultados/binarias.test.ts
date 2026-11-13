import { describe, expect, it } from "vitest";
import { NOMBRE_TIPO, tipoDeCarpeta } from "./datos";
import { acierto, ETAPAS_BINARIAS } from "./PantallaBinarias";
import { avance, textoEstado } from "./PantallaSeguimiento";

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

describe("seguimiento y bróker (fase 11)", () => {
  it("distingue las carpetas", () => {
    expect(tipoDeCarpeta("resultados/seguimiento-0123456789abcdef")).toBe("seguimiento");
    expect(tipoDeCarpeta("resultados/broker-0123456789abcdef")).toBe("broker");
    expect(NOMBRE_TIPO.broker).toBe("Historial del bróker");
  });
  it("cuenta el estado de Wald y su avance", () => {
    const e = { n: 6, aciertos: 4, llr: 0.1, veredicto: "en_curso" as const, decidido_en: null };
    expect(textoEstado(e)).toBe("En curso: 6 contratos, acierto 66,7 %");
    const s = { n: 300, aciertos: 190, llr: 2.8, veredicto: "superado" as const, decidido_en: 280 };
    expect(textoEstado(s)).toContain("decidido en el contrato 280");
    expect(avance(1.386, 2.773, -1.558)).toBeCloseTo(0.5, 2);
    expect(avance(-0.779, 2.773, -1.558)).toBeCloseTo(-0.5, 2);
    expect(avance(10, 2.773, -1.558)).toBe(1);
  });
});
