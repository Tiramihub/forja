import type { Veredicto } from "./tipos";

export const ETIQUETA_VEREDICTO: Record<Veredicto, string> = {
  robusto: "Robusto",
  moderado: "Moderado",
  fragil: "Frágil",
  rechazado: "Rechazado",
};

export function InsigniaVeredicto({ veredicto }: { veredicto: Veredicto }) {
  return (
    <span className={`veredicto veredicto-${veredicto}`} data-veredicto={veredicto}>
      {ETIQUETA_VEREDICTO[veredicto]}
    </span>
  );
}
