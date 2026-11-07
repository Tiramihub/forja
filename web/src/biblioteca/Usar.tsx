import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Aviso } from "../diseno";
import { api } from "../lienzo/api";

/** Elegir proyecto y nombre, y crear la estrategia con el grafo como v1. */
export function Usar({
  sugerido,
  crear,
}: {
  sugerido: string;
  crear: (proyecto: number, nombre: string) => Promise<{ estrategia: { id: number } }>;
}) {
  const navegar = useNavigate();
  const proyectos = useQuery({ queryKey: ["proyectos"], queryFn: api.proyectos });
  const [proyecto, setProyecto] = useState<number | null>(null);
  const [nombre, setNombre] = useState(sugerido);
  const [error, setError] = useState<string | null>(null);
  const elegido = proyecto ?? proyectos.data?.[0]?.id ?? null;
  if (proyectos.data?.length === 0) {
    return <p className="gestion-suave">Crea antes un proyecto en la pantalla de proyectos.</p>;
  }
  return (
    <div className="gestion-form">
      <select
        className="prop-campo"
        aria-label="Proyecto"
        value={elegido ?? ""}
        onChange={(e) => setProyecto(Number(e.target.value))}
      >
        {proyectos.data?.map((p) => (
          <option key={p.id} value={p.id}>
            {p.nombre}
          </option>
        ))}
      </select>
      <input
        className="prop-campo"
        aria-label="Nombre de la estrategia"
        value={nombre}
        onChange={(e) => setNombre(e.target.value)}
      />
      <button
        type="button"
        className="herramienta herramienta-principal"
        disabled={elegido === null || !nombre.trim()}
        onClick={() => {
          if (elegido === null) return;
          setError(null);
          crear(elegido, nombre.trim())
            .then((r) => navegar(`/lienzo/${r.estrategia.id}`))
            .catch((x: unknown) => setError(x instanceof Error ? x.message : String(x)));
        }}
      >
        Crear y abrir en el lienzo
      </button>
      {error && <Aviso nivel="error">{error}</Aviso>}
    </div>
  );
}
