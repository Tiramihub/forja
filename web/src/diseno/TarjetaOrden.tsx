/** cable: llega por un cable; nodo: parámetro del nodo; auto: lo fija Forja (p. ej. el
 * exportador); vacio: el grafo no lo tiene. */
export type OrigenValor = "cable" | "nodo" | "auto" | "vacio";

export interface CampoOrden {
  etiqueta: string;
  valor: string;
  origen: OrigenValor;
  detalle?: string;
}

export interface ChipOrden {
  texto: string;
  origen?: "cable" | "nodo";
}

interface Props {
  titulo: string;
  estado: string;
  campos: CampoOrden[];
  chips: ChipOrden[];
  nota?: string;
}

export const MARCA_ORIGEN: Record<OrigenValor, string> = {
  cable: "Cable",
  nodo: "Nodo",
  auto: "Auto",
  vacio: "Vacío",
};

/** Tarjeta de orden: cada valor indica si llega por cable o es parámetro del nodo. */
export function TarjetaOrden({ titulo, estado, campos, chips, nota }: Props) {
  return (
    <section className="orden" aria-label={titulo}>
      <header className="orden-cabecera">
        <span className="orden-titulo">{titulo}</span>
        <span className="orden-estado">{estado}</span>
      </header>
      {campos.map((c) => (
        <div className="orden-campo" key={c.etiqueta}>
          <div className="orden-campo-cabecera">
            <span className="orden-etiqueta">{c.etiqueta}</span>
            <span className={`marca marca-${c.origen}`}>{MARCA_ORIGEN[c.origen]}</span>
          </div>
          <div className="orden-valor cifras">{c.valor}</div>
          {c.detalle && <div className="orden-detalle">{c.detalle}</div>}
        </div>
      ))}
      <div className="orden-chips">
        {chips.map((c) => (
          <span className="chip" key={c.texto}>
            {c.origen && <span className={`chip-punto chip-punto-${c.origen}`} />}
            {c.texto}
          </span>
        ))}
      </div>
      {nota && <p className="orden-nota">{nota}</p>}
    </section>
  );
}
