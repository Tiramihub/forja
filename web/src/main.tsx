import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import "./diseno";
import { Diseno } from "./paginas/Diseno";
import { ElegirEstrategia, PaginaLienzo } from "./paginas/Lienzo";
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
          <Route path="/lienzo" element={<ElegirEstrategia />} />
          <Route path="/lienzo/:estrategia" element={<PaginaLienzo />} />
          <Route path="/resultados" element={<PaginaResultado />} />
          <Route path="*" element={<Navigate to="/lienzo" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
