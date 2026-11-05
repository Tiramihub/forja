import { useId, useState, type KeyboardEvent, type ReactNode } from "react";

export interface Pestana {
  id: string;
  titulo: string;
  contenido: ReactNode;
}

interface Props {
  pestanas: Pestana[];
  inicial?: string;
}

/** Índice vecino con vuelta al otro extremo; lo usa el teclado. */
export function indiceVecino(actual: number, paso: 1 | -1, total: number): number {
  return (actual + paso + total) % total;
}

export function Pestanas({ pestanas, inicial }: Props) {
  const base = useId();
  const [activa, setActiva] = useState(inicial ?? pestanas[0]?.id);

  function alTeclear(e: KeyboardEvent<HTMLButtonElement>, i: number) {
    const paso = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (paso === 0) return;
    e.preventDefault();
    const siguiente = pestanas[indiceVecino(i, paso, pestanas.length)];
    if (!siguiente) return;
    setActiva(siguiente.id);
    document.getElementById(`${base}-t-${siguiente.id}`)?.focus();
  }

  const actual = pestanas.find((p) => p.id === activa);
  return (
    <div className="pestanas">
      <div className="pestanas-lista" role="tablist">
        {pestanas.map((p, i) => (
          <button
            key={p.id}
            id={`${base}-t-${p.id}`}
            type="button"
            role="tab"
            aria-selected={p.id === activa}
            aria-controls={`${base}-p-${p.id}`}
            tabIndex={p.id === activa ? 0 : -1}
            className="pestana"
            onClick={() => setActiva(p.id)}
            onKeyDown={(e) => alTeclear(e, i)}
          >
            {p.titulo}
          </button>
        ))}
      </div>
      {actual && (
        <div
          role="tabpanel"
          id={`${base}-p-${actual.id}`}
          aria-labelledby={`${base}-t-${actual.id}`}
          className="pestanas-panel"
        >
          {actual.contenido}
        </div>
      )}
    </div>
  );
}
