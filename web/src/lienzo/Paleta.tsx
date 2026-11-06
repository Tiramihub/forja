import { useState, type DragEvent } from "react";
import { Icono } from "../diseno";
import { CATEGORIAS, CATEGORIA_FUENTE, iconoDe, nombreCorto, type Catalogo } from "./catalogo";
import type { TipoNodo } from "./modelo";

/** El tipo de dato del arrastre de la paleta al lienzo. */
export const ARRASTRE_TIPO = "application/x-forja-tipo";

export interface FlujoProyecto {
  id: number;
  nombre: string;
  actual: boolean;
}

interface Props {
  catalogo: Catalogo;
  flujos: FlujoProyecto[];
  soloLectura: boolean;
  onAnadir: (tipo: TipoNodo) => void;
  onAbrirFlujo: (id: number) => void;
}

function Elemento({
  tipo,
  soloLectura,
  onAnadir,
}: {
  tipo: TipoNodo;
  soloLectura: boolean;
  onAnadir: (t: TipoNodo) => void;
}) {
  const arrastrar = (e: DragEvent) => {
    e.dataTransfer.setData(ARRASTRE_TIPO, tipo.tipo);
    e.dataTransfer.effectAllowed = "copy";
  };
  return (
    <li>
      <button
        type="button"
        className="paleta-elemento"
        draggable={!soloLectura}
        disabled={soloLectura}
        onDragStart={arrastrar}
        onClick={() => onAnadir(tipo)}
        title={tipo.descripcion}
      >
        <span className="paleta-icono">
          <Icono nombre={iconoDe(tipo.categoria)} tamano={16} />
        </span>
        <span className="paleta-nombre">{nombreCorto(tipo.tipo)}</span>
        {!tipo.exportable && tipo.categoria !== CATEGORIA_FUENTE && (
          <span className="paleta-marca" title="Sin plantilla MQL: no se puede exportar todavía">
            sin MQL
          </span>
        )}
      </button>
    </li>
  );
}

/** Paleta lateral: flujos del proyecto, buscador de nodos y las categorías del catálogo. */
export function Paleta({ catalogo, flujos, soloLectura, onAnadir, onAbrirFlujo }: Props) {
  const [texto, setTexto] = useState("");
  const [abierta, setAbierta] = useState<string | null>("indicador");
  const hallados = catalogo.filtrar(texto);
  const nombreCategoria = (c: string) => CATEGORIAS.find((x) => x.id === c)?.nombre ?? c;
  return (
    <aside className="paleta" aria-label="Paleta de nodos">
      <section className="paleta-seccion">
        <h3 className="paleta-titulo">Flujos del proyecto</h3>
        <ul className="paleta-lista">
          {flujos.map((f) => (
            <li key={f.id}>
              <button
                type="button"
                className={`paleta-flujo${f.actual ? " paleta-flujo-actual" : ""}`}
                onClick={() => onAbrirFlujo(f.id)}
                aria-current={f.actual ? "page" : undefined}
              >
                {f.nombre}
              </button>
            </li>
          ))}
        </ul>
        <p className="paleta-nota">Las plantillas base llegan con la biblioteca.</p>
      </section>
      <section className="paleta-seccion">
        <input
          type="search"
          className="paleta-buscar"
          placeholder="Buscar nodo…"
          aria-label="Buscar nodo"
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
        />
        {texto.trim() ? (
          <ul className="paleta-lista" aria-label="Resultados">
            {hallados.map((t) => (
              <Elemento key={t.tipo} tipo={t} soloLectura={soloLectura} onAnadir={onAnadir} />
            ))}
            {!hallados.length && <li className="paleta-nota">Ningún nodo con «{texto}».</li>}
          </ul>
        ) : (
          catalogo.categorias().map((c) => (
            <div key={c} className="paleta-categoria">
              <button
                type="button"
                className="paleta-cabecera"
                aria-expanded={abierta === c}
                onClick={() => setAbierta(abierta === c ? null : c)}
              >
                <Icono nombre={iconoDe(c)} tamano={16} />
                <span>{nombreCategoria(c)}</span>
                <span className="paleta-cuenta">{catalogo.porCategoria(c).length}</span>
              </button>
              {abierta === c && (
                <ul className="paleta-lista">
                  {catalogo.porCategoria(c).map((t) => (
                    <Elemento
                      key={t.tipo}
                      tipo={t}
                      soloLectura={soloLectura}
                      onAnadir={onAnadir}
                    />
                  ))}
                </ul>
              )}
            </div>
          ))
        )}
      </section>
    </aside>
  );
}
