import { describe, expect, it } from "vitest";
import { NOMBRE_TIPO, tipoDeCarpeta } from "./datos";
import { acierto, ETAPAS_BINARIAS } from "./PantallaBinarias";
import { avance, textoEstado } from "./PantallaSeguimiento";
import { romper, textoPerfil } from "./PantallaFondeo";
import { lista, patronConHorizonte } from "./PantallaCampana";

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

describe("fondeo (fase 12)", () => {
  it("distingue las carpetas y pone el horizonte", () => {
    expect(tipoDeCarpeta("resultados/fondeo-0123456789abcdef")).toBe("fondeo");
    expect(tipoDeCarpeta("resultados/cartera-0123456789abcdef")).toBe("cartera_fondeo");
    expect(patronConHorizonte({ seccion: "hora", patron: "10:00", horizonte: 6 })).toBe(
      "hora · 10:00 · a 6 barras",
    );
    expect(patronConHorizonte({ seccion: "hora", patron: "10:00" })).toBe("hora · 10:00");
    expect(lista(["H1", "H4", "D1"])).toBe("H1, H4 y D1");
    expect(lista(["H1"])).toBe("H1");
  });
  it("suma las reglas rotas y resume el perfil", () => {
    const s = {
      p_pasar: 0.5,
      p_violar: { diaria: 0.1, total: 0.05, tiempo: 0.2 },
      factor_riesgo: 1,
      pago_medio: 800,
      coste_por_pase: 200,
      dias_pasar: {},
    };
    expect(romper(s)).toBeCloseTo(0.15);
    const p = {
      nombre: "g",
      capital: 100000,
      fases: [
        { objetivo_pct: 8, dias_min: 4, dias_max: 0 },
        { objetivo_pct: 5, dias_min: 4, dias_max: 0 },
      ],
      perdida_diaria_pct: 5,
      perdida_total_pct: 10,
      tarifa: 500,
    };
    expect(textoPerfil(p)).toContain("2 fases (8 %, 5 %)");
  });
});
