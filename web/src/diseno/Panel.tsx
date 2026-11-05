import type { ReactNode } from "react";

interface Props {
  titulo?: string;
  acciones?: ReactNode;
  children: ReactNode;
}

export function Panel({ titulo, acciones, children }: Props) {
  return (
    <section className="panel">
      {(titulo || acciones) && (
        <header className="panel-cabecera">
          {titulo && <h3 className="panel-titulo">{titulo}</h3>}
          {acciones}
        </header>
      )}
      {children}
    </section>
  );
}
