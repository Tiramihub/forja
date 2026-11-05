import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import "./diseno";
import { Diseno } from "./paginas/Diseno";

const consultas = new QueryClient();

const raiz = document.getElementById("raiz");
if (!raiz) throw new Error("Falta el elemento #raiz");

createRoot(raiz).render(
  <StrictMode>
    <QueryClientProvider client={consultas}>
      <BrowserRouter>
        <Routes>
          <Route path="/diseno" element={<Diseno />} />
          <Route path="*" element={<Navigate to="/diseno" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
