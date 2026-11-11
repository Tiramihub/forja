import { describe, expect, it } from "vitest";
import { documentoInforme, markdownSeguro, tablaGrafo } from "./informe";

describe("el informe imprimible", () => {
  it("escapa el texto del modelo y solo reconoce lo poco de Markdown que usa", () => {
    const html = markdownSeguro(
      "## Qué hace\nEntra al **cruce** de `rapida`.\n- uno\n- dos <script>alert(1)</script>\n\n1. a\n2. b",
    );
    expect(html).toContain("<h3>Qué hace</h3>");
    expect(html).toContain("<strong>cruce</strong>");
    expect(html).toContain("<code>rapida</code>");
    expect(html).toContain("<ul>\n<li>uno</li>");
    expect(html).toContain("<ol>");
    expect(html).not.toContain("<script>");
    expect(html).toContain("&lt;script&gt;");
  });

  it("monta la página con su botón de imprimir y la tabla del grafo", () => {
    const tabla = tablaGrafo([
      { id: "rapida", tipo: "indicador.ema", entradas: { serie: "precio.close" },
        params: { periodo: { valor: 20 } } },
    ]);
    const doc = documentoInforme("Informe <x>", "H1", [{ titulo: "El grafo", html: tabla }]);
    expect(doc).toContain('<base target="_blank">');
    expect(doc).toContain("<title>Informe &lt;x&gt;</title>");
    expect(doc).toContain("periodo = 20");
    expect(doc).toContain("Resultados sobre datos pasados.");
  });
});
