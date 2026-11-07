import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AnilloMetrica, CIRCUNFERENCIA, desplazamientoAnillo } from "./AnilloMetrica";
import { Aviso } from "./Aviso";
import { BarraProgreso } from "./BarraProgreso";
import { nivelIndicador } from "./BarraSuperior";
import { acotar, rutaCable } from "./geometria";
import { InsigniaVeredicto } from "./InsigniaVeredicto";
import { indiceVecino, Pestanas } from "./Pestanas";
import { Tabla } from "./Tabla";
import { TarjetaNodo } from "./TarjetaNodo";
import { TarjetaOrden } from "./TarjetaOrden";
import { colorTipo, TIPOS_PUERTO } from "./tipos";

describe("geometría", () => {
  it("acota y trata NaN como el mínimo", () => {
    expect(acotar(2)).toBe(1);
    expect(acotar(-1)).toBe(0);
    expect(acotar(Number.NaN)).toBe(0);
    expect(acotar(0.4)).toBe(0.4);
  });

  it("el cable parte de la salida y llega a la entrada", () => {
    const ruta = rutaCable({ x: 0, y: 0 }, { x: 200, y: 100 });
    expect(ruta).toBe("M 0 0 C 100 0, 100 100, 200 100");
  });

  it("el cable conserva una holgura mínima si los puntos están cerca", () => {
    expect(rutaCable({ x: 10, y: 10 }, { x: 10, y: 50 })).toBe("M 10 10 C 50 10, -30 50, 10 50");
  });
});

describe("tipos de puerto", () => {
  it("hay un color distinto por cada tipo de core/graph/tipos.py", () => {
    expect(TIPOS_PUERTO).toEqual([
      "serie",
      "senal",
      "evento",
      "precio",
      "tamano",
      "entero",
      "orden",
    ]);
    expect(new Set(TIPOS_PUERTO.map(colorTipo)).size).toBe(7);
  });
});

describe("AnilloMetrica", () => {
  it("el anillo vacío esconde todo el trazo y el lleno, nada", () => {
    expect(desplazamientoAnillo(0)).toBeCloseTo(CIRCUNFERENCIA);
    expect(desplazamientoAnillo(1)).toBeCloseTo(0);
    expect(desplazamientoAnillo(7)).toBeCloseTo(0);
  });

  it("muestra el porcentaje y lo expone como texto accesible", () => {
    render(<AnilloMetrica valor={0.824} etiqueta="Robustez" />);
    expect(screen.getByRole("img", { name: "Robustez: 82 %" })).toBeInTheDocument();
  });
});

describe("BarraProgreso", () => {
  it("expone el valor acotado a 0–100", () => {
    render(<BarraProgreso valor={1.5} etiqueta="Carga" />);
    expect(screen.getByRole("progressbar", { name: "Carga" })).toHaveAttribute(
      "aria-valuenow",
      "100",
    );
  });
});

describe("InsigniaVeredicto", () => {
  it("escribe el veredicto en español", () => {
    render(<InsigniaVeredicto veredicto="fragil" />);
    expect(screen.getByText("Frágil")).toHaveAttribute("data-veredicto", "fragil");
  });
});

describe("Aviso", () => {
  it("«sin costes» lleva título propio y rol de alerta", () => {
    render(<Aviso nivel="sinCostes">No descuenta comisión.</Aviso>);
    expect(screen.getByRole("alert")).toHaveTextContent("Sin costes");
  });

  it("el aviso informativo no es una alerta", () => {
    render(<Aviso nivel="info">Dato.</Aviso>);
    expect(screen.getByRole("status")).toBeInTheDocument();
  });
});

describe("Pestanas", () => {
  const pestanas = [
    { id: "a", titulo: "Uno", contenido: <p>Contenido uno</p> },
    { id: "b", titulo: "Dos", contenido: <p>Contenido dos</p> },
    { id: "c", titulo: "Tres", contenido: <p>Contenido tres</p> },
  ];

  it("da la vuelta en los extremos", () => {
    expect(indiceVecino(2, 1, 3)).toBe(0);
    expect(indiceVecino(0, -1, 3)).toBe(2);
  });

  it("cambia de pestaña con clic y con las flechas", () => {
    render(<Pestanas pestanas={pestanas} />);
    expect(screen.getByText("Contenido uno")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Dos" }));
    expect(screen.getByText("Contenido dos")).toBeInTheDocument();
    fireEvent.keyDown(screen.getByRole("tab", { name: "Dos" }), { key: "ArrowRight" });
    expect(screen.getByRole("tab", { name: "Tres" })).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(screen.getByRole("tab", { name: "Tres" }), { key: "ArrowRight" });
    expect(screen.getByRole("tab", { name: "Uno" })).toHaveAttribute("aria-selected", "true");
  });
});

describe("Tabla", () => {
  it("alinea las cifras a la derecha y avisa si está vacía", () => {
    const columnas = [
      { clave: "n", titulo: "Nombre", celda: (f: { n: string; v: string }) => f.n },
      { clave: "v", titulo: "Valor", numerica: true, celda: (f: { n: string; v: string }) => f.v },
    ];
    const { rerender } = render(<Tabla columnas={columnas} filas={[{ n: "PF", v: "1,34" }]} />);
    expect(screen.getByText("1,34")).toHaveClass("num", "cifras");
    rerender(<Tabla columnas={columnas} filas={[]} vacio="Nada aún." />);
    expect(screen.getByText("Nada aún.")).toBeInTheDocument();
  });
});

describe("TarjetaNodo", () => {
  it("los botones de información y borrar llaman a sus manejadores", () => {
    const info = vi.fn();
    const borrar = vi.fn();
    render(
      <TarjetaNodo
        titulo="EMA(50)"
        subtitulo="Media móvil"
        icono="tendencia"
        onInfo={info}
        onBorrar={borrar}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Información de EMA(50)" }));
    fireEvent.click(screen.getByRole("button", { name: "Borrar EMA(50)" }));
    expect(info).toHaveBeenCalledTimes(1);
    expect(borrar).toHaveBeenCalledTimes(1);
  });
});

describe("TarjetaOrden", () => {
  it("marca cada valor como «Cable» o «Nodo»", () => {
    render(
      <TarjetaOrden
        titulo="Compra a mercado"
        estado="Lista"
        campos={[
          { etiqueta: "Stop", valor: "50 pts", origen: "cable" },
          { etiqueta: "Objetivo", valor: "100 pts", origen: "nodo" },
        ]}
        chips={[{ texto: "Magic 1", origen: "nodo" }]}
      />,
    );
    expect(screen.getByText("Cable")).toHaveClass("marca-cable");
    expect(screen.getByText("Nodo")).toHaveClass("marca-nodo");
  });
});

describe("BarraSuperior", () => {
  it("la salud alta es buena y el riesgo alto es malo", () => {
    expect(nivelIndicador("salud", 74)).toBe("bien");
    expect(nivelIndicador("salud", 50)).toBe("medio");
    expect(nivelIndicador("salud", 10)).toBe("mal");
    expect(nivelIndicador("riesgo", 34)).toBe("bien");
    expect(nivelIndicador("riesgo", 90)).toBe("mal");
  });
});
