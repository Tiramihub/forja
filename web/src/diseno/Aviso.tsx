import type { ReactNode } from "react";
import { Icono } from "./Iconos";

export type NivelAviso = "info" | "advertencia" | "error" | "sinCostes";

interface Props {
  nivel: NivelAviso;
  titulo?: string;
  children: ReactNode;
}

/** `sinCostes` es el rojo permanente de un resultado sin comisión ni spread. */
export function Aviso({ nivel, titulo, children }: Props) {
  const encabezado = titulo ?? (nivel === "sinCostes" ? "Sin costes" : undefined);
  return (
    <div className={`aviso aviso-${nivel}`} role={nivel === "info" ? "status" : "alert"}>
      <span className="aviso-icono">
        <Icono nombre="alerta" tamano={18} />
      </span>
      <div>
        {encabezado && <strong className="aviso-titulo">{encabezado}</strong>}
        <div>{children}</div>
      </div>
    </div>
  );
}
