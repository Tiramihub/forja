import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { PaginaBiblioteca } from "./biblioteca/PaginaBiblioteca";
import { PaginaBlueprint } from "./biblioteca/PaginaBlueprint";
import "./diseno";
import { PaginaAjustes } from "./gestion/PaginaAjustes";
import { PaginaDatos } from "./gestion/PaginaDatos";
import { PaginaProyectos } from "./gestion/PaginaProyectos";
import { Diseno } from "./paginas/Diseno";
import { ElegirEstrategia, PaginaLienzo } from "./paginas/Lienzo";
import { PaginaOperacion } from "./operacion/PaginaOperacion";
import { PaginaReplay } from "./replay/PaginaReplay";
import { PaginaResultado } from "./resultados/PaginaResultado";

const consultas = new QueryClient();

const raiz = document.getElementById("raiz");
if (!raiz) throw new Error("Falta el elemento #raiz");

createRoot(raiz).render(
  <StrictMode>
    <QueryClientProvider client={consultas}>
      <BrowserRouter>
        <Routes>
          <Route path="/diseno" element={<Diseno />} />
          <Route path="/proyectos" element={<PaginaProyectos />} />
          <Route path="/biblioteca" element={<PaginaBiblioteca />} />
          <Route path="/blueprint" element={<PaginaBlueprint />} />
          <Route path="/datos" element={<PaginaDatos />} />
          <Route path="/ajustes" element={<PaginaAjustes />} />
          <Route path="/lienzo" element={<ElegirEstrategia />} />
          <Route path="/lienzo/:estrategia" element={<PaginaLienzo />} />
          <Route path="/resultados" element={<PaginaResultado />} />
          <Route path="/replay" element={<PaginaReplay />} />
          <Route path="/operacion" element={<PaginaOperacion />} />
          <Route path="*" element={<Navigate to="/proyectos" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
