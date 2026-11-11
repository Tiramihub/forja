/** El informe dentro de la app, en un iframe: se imprime o se guarda como PDF desde él, sin abrir
 * pestañas (los bloqueadores de ventanas emergentes las paran). También se descarga el HTML. */
import { useRef } from "react";

interface Props {
  html: string;
  nombre: string;
  onCerrar: () => void;
}

export function VisorInforme({ html, nombre, onCerrar }: Props) {
  const marco = useRef<HTMLIFrameElement>(null);
  const descargar = () => {
    const url = URL.createObjectURL(new Blob([html], { type: "text/html;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `${nombre.replace(/[^\w\-áéíóúñ ]+/gi, "").trim() || "informe"}.html`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
  };
  return (
    <div className="visor-informe" role="dialog" aria-modal="true" aria-label="Informe">
      <div className="visor-informe-caja">
        <div className="visor-informe-barra">
          <strong>{nombre}</strong>
          <button
            type="button"
            className="herramienta herramienta-principal"
            onClick={() => marco.current?.contentWindow?.print()}
          >
            Imprimir o guardar como PDF
          </button>
          <button type="button" className="herramienta" onClick={descargar}>
            Descargar HTML
          </button>
          <button type="button" className="herramienta" onClick={onCerrar}>
            Cerrar
          </button>
        </div>
        {/* Sin allow-scripts: nada del informe se ejecuta. Mismo origen para poder imprimirlo. */}
        <iframe
          ref={marco}
          className="visor-informe-marco"
          title={nombre}
          srcDoc={html}
          sandbox="allow-same-origin allow-modals allow-popups allow-popups-to-escape-sandbox"
        />
      </div>
    </div>
  );
}
