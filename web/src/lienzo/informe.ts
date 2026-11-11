/** El informe imprimible del Chat Ingeniero y del Bot Legendario (plan de la fase 6, pregunta 7):
 * una página HTML con el estilo de los reportes, y el PDF desde el navegador (Imprimir → Guardar
 * como PDF), sin dependencias nuevas. El texto del modelo se escapa siempre: solo se reconocen
 * títulos (##), listas, **negrita** y `código`. */

export function escapar(texto: string): string {
  return texto
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function enLinea(texto: string): string {
  return escapar(texto)
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>");
}

/** Lo poco de Markdown que escribe el modelo, a HTML seguro. */
export function markdownSeguro(texto: string): string {
  const html: string[] = [];
  let lista: "ul" | "ol" | null = null;
  const cerrar = () => {
    if (lista) html.push(`</${lista}>`);
    lista = null;
  };
  for (const cruda of texto.split("\n")) {
    const linea = cruda.trim();
    const titulo = /^#{1,4}\s+(.*)$/.exec(linea);
    const vineta = /^[-*]\s+(.*)$/.exec(linea);
    const numero = /^\d+[.)]\s+(.*)$/.exec(linea);
    if (titulo) {
      cerrar();
      html.push(`<h3>${enLinea(titulo[1]!)}</h3>`);
    } else if (vineta || numero) {
      const tipo = vineta ? "ul" : "ol";
      if (lista !== tipo) {
        cerrar();
        html.push(`<${tipo}>`);
        lista = tipo;
      }
      html.push(`<li>${enLinea((vineta ?? numero)![1]!)}</li>`);
    } else if (!linea) {
      cerrar();
    } else {
      cerrar();
      html.push(`<p>${enLinea(linea)}</p>`);
    }
  }
  cerrar();
  return html.join("\n");
}

export interface SeccionInforme {
  titulo: string;
  /** HTML ya seguro (de `markdownSeguro` o escapado). */
  html: string;
}

export function documentoInforme(titulo: string, subtitulo: string, secciones: SeccionInforme[]): string {
  const cuerpo = secciones
    .map((s) => `<section><h2>${escapar(s.titulo)}</h2>\n${s.html}</section>`)
    .join("\n");
  return `<!doctype html>
<html lang="es"><head><meta charset="utf-8"><base target="_blank"><title>${escapar(titulo)}</title>
<style>
  body { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; color: #1b1f24;
         max-width: 820px; margin: 32px auto; padding: 0 24px; line-height: 1.5; font-size: 14px; }
  h1 { font-size: 22px; margin: 0; } h2 { font-size: 16px; margin: 28px 0 8px;
       border-bottom: 1px solid #d6dbe1; padding-bottom: 4px; }
  h3 { font-size: 14px; margin: 16px 0 4px; } .sub { color: #5b6570; margin: 4px 0 0; }
  code { font-family: ui-monospace, Consolas, monospace; font-size: 12px; background: #f1f3f5;
         padding: 0 3px; border-radius: 3px; }
  table { border-collapse: collapse; width: 100%; font-size: 12px; }
  td, th { border: 1px solid #d6dbe1; padding: 4px 6px; text-align: left; vertical-align: top; }
  .turno { margin: 8px 0; } .rol { font-weight: 600; } .nota { color: #5b6570; font-size: 12px; }
  @media print { body { margin: 0 auto; } }
</style></head><body>
<h1>${escapar(titulo)}</h1><p class="sub">${escapar(subtitulo)}</p>
${cuerpo}
<p class="nota">Generado por Forja. Resultados sobre datos pasados.</p>
</body></html>`;
}

interface NodoParaTabla {
  id: string;
  tipo: string;
  entradas?: Record<string, string>;
  params?: Record<string, { valor: number | string }>;
}

/** El grafo como tabla: cada nodo con su tipo, sus entradas y sus parámetros. */
export function tablaGrafo(nodos: NodoParaTabla[]): string {
  const filas = nodos.map((n) => {
    const ent = Object.entries(n.entradas ?? {})
      .map(([k, v]) => `${escapar(k)} ← ${escapar(v)}`)
      .join("<br>");
    const par = Object.entries(n.params ?? {})
      .map(([k, p]) => `${escapar(k)} = ${escapar(String(p.valor))}`)
      .join("<br>");
    return (
      `<tr><td><code>${escapar(n.id)}</code></td><td>${escapar(n.tipo)}</td>` +
      `<td>${ent}</td><td>${par}</td></tr>`
    );
  });
  return (
    "<table><thead><tr><th>Nodo</th><th>Tipo</th><th>Entradas</th><th>Parámetros</th></tr>" +
    `</thead><tbody>${filas.join("")}</tbody></table>`
  );
}
