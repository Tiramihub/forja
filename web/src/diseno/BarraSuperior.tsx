import { Logo } from "./Logo";

export interface DatosBarra {
  /** Porcentajes de 0 a 100. */
  salud: number;
  riesgo: number;
  regimen: string;
  estilo: string;
}

/** Nivel de color: la salud alta es buena; el riesgo alto es malo. */
export function nivelIndicador(tipo: "salud" | "riesgo", valor: number): "bien" | "medio" | "mal" {
  const bueno = tipo === "salud" ? valor : 100 - valor;
  if (bueno >= 66) return "bien";
  if (bueno >= 40) return "medio";
  return "mal";
}

export function BarraSuperior({ datos }: { datos: DatosBarra }) {
  return (
    <header className="barra">
      <Logo />
      <div className="barra-salud" aria-label="Estado del flujo">
        <span className="barra-dato">
          SALUD{" "}
          <b className={`cifras nivel-${nivelIndicador("salud", datos.salud)}`}>{datos.salud} %</b>
        </span>
        <span className="barra-dato">
          RIESGO{" "}
          <b className={`cifras nivel-${nivelIndicador("riesgo", datos.riesgo)}`}>
            {datos.riesgo} %
          </b>
        </span>
        <span className="barra-dato">
          RÉGIMEN <b>{datos.regimen}</b>
        </span>
        <span className="barra-dato">
          ESTILO <b>{datos.estilo}</b>
        </span>
      </div>
    </header>
  );
}
