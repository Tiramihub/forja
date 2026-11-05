import type { ReactNode } from "react";

export interface Columna<T> {
  clave: string;
  titulo: string;
  /** Las columnas numéricas van a la derecha y con cifras tabulares. */
  numerica?: boolean;
  celda: (fila: T) => ReactNode;
}

interface Props<T> {
  columnas: Columna<T>[];
  filas: T[];
  vacio?: string;
}

export function Tabla<T>({ columnas, filas, vacio = "Sin datos." }: Props<T>) {
  return (
    <table className="tabla">
      <thead>
        <tr>
          {columnas.map((c) => (
            <th key={c.clave} className={c.numerica ? "num" : undefined}>
              {c.titulo}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {filas.length === 0 ? (
          <tr>
            <td colSpan={columnas.length} className="tabla-vacia">
              {vacio}
            </td>
          </tr>
        ) : (
          filas.map((f, i) => (
            <tr key={i}>
              {columnas.map((c) => (
                <td key={c.clave} className={c.numerica ? "num cifras" : undefined}>
                  {c.celda(f)}
                </td>
              ))}
            </tr>
          ))
        )}
      </tbody>
    </table>
  );
}
