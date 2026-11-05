import { useCallback, useEffect, useState } from "react";

export type Tema = "oscuro" | "claro";
const CLAVE = "forja.tema";

export function leerTema(): Tema {
  try {
    return localStorage.getItem(CLAVE) === "claro" ? "claro" : "oscuro";
  } catch {
    return "oscuro";
  }
}

export function guardarTema(tema: Tema): void {
  try {
    localStorage.setItem(CLAVE, tema);
  } catch {
    /* sin almacenamiento: el tema vale solo para esta sesión */
  }
}

export function useTema(): [Tema, () => void] {
  const [tema, setTema] = useState<Tema>(leerTema);
  useEffect(() => {
    document.documentElement.dataset.theme = tema;
  }, [tema]);
  const alternar = useCallback(() => {
    setTema((t) => {
      const nuevo = t === "oscuro" ? "claro" : "oscuro";
      guardarTema(nuevo);
      return nuevo;
    });
  }, []);
  return [tema, alternar];
}
