import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Aviso, Panel, Tabla } from "../diseno";
import { tiene, useFichero, type Carpeta } from "./datos";
import { pct } from "./quantlab";
import "./estres.css";

/** Lo que leen las pantallas de la fase 12: `fondeo.json` y `cartera.json`. */
export interface Simulado {
  p_pasar: number;
  p_violar: { diaria: number; total: number; tiempo: number };
  factor_riesgo: number;
  pago_medio: number;
  coste_por_pase: number | null;
  dias_pasar: { mediana?: number; p25?: number; p75?: number };
}

interface Criterio {
  apta: boolean;
  motivos: string[];
  explicacion: string[];
  minimos: { p_pasar: number; p_romper: number };
}

interface Perfil {
  nombre: string;
  capital: number;
  fases: { objetivo_pct: number; dias_min: number; dias_max: number }[];
  perdida_diaria_pct: number;
  perdida_total_pct: number;
  tarifa: number;
}

interface DatosFondeo {
  origen: string;
  simbolo: string;
  tf: string;
  perfil: Perfil;
  validacion: { carpeta: string; veredicto: string; reducida: boolean };
  prop: {
    carpeta: string;
    confirmado: Simulado;
    dias: number;
    dias_operados: number;
    fin_de_semana: number;
    noticias: number;
  } | null;
  criterio: Criterio;
  avisos: string[];
}

interface CarteraEvaluada {
  miembros: string[];
  activos: string[];
  dias: number;
  confirmado: Simulado;
  criterio: Criterio;
}

interface DatosCartera {
  perfil: Perfil;
  miembros: { carpeta: string; simbolo: string; tf: string; veredicto: string; dias_operados: number }[];
  correlaciones: { a: string; b: string; correlacion: number | null }[];
  corr_max: number;
  carteras: CarteraEvaluada[];
  aptas: number;
  avisos: string[];
}

/** Romper una regla de pérdida: la diaria o la total. */
export function romper(s: Simulado): number {
  return s.p_violar.diaria + s.p_violar.total;
}

/** El perfil en una línea: «100.000 · 2 fases (8 %, 5 %) · diaria 5 % · total 10 %». */
export function textoPerfil(p: Perfil): string {
  const fases = p.fases.map((f) => `${f.objetivo_pct} %`).join(", ");
  return `${p.capital.toLocaleString("es-ES")} · ${p.fases.length} fases (${fases}) · diaria ${p.perdida_diaria_pct} % · total ${p.perdida_total_pct} %`;
}

function enlace(ruta: string, texto: string) {
  return <Link to={`/resultados?ruta=${encodeURIComponent(ruta)}`}>{texto}</Link>;
}

function Simulacion({ s, perfil }: { s: Simulado; perfil: Perfil }) {
  return (
    <p>
      Con el riesgo ×{s.factor_riesgo} (el que mejor pasa en el ajuste), pasa todas las fases el{" "}
      {pct(s.p_pasar, 1)} de las veces y rompe la regla diaria el {pct(s.p_violar.diaria, 1)} y la
      total el {pct(s.p_violar.total, 1)}.
      {s.dias_pasar.mediana !== undefined &&
        ` Las que pasan tardan una mediana de ${Math.round(s.dias_pasar.mediana)} días del bróker.`}{" "}
      Coste esperado por pase:{" "}
      {s.coste_por_pase === null ? "—" : Math.round(s.coste_por_pase).toLocaleString("es-ES")} (tarifa{" "}
      {perfil.tarifa}); primer pago esperado: {Math.round(s.pago_medio).toLocaleString("es-ES")}.
    </p>
  );
}

/** Pantalla de `forja fondeo`: la validación, el challenge y el veredicto. */
export function PantallaFondeo({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "fondeo.json");
  const datos = useFichero<DatosFondeo>(carpeta.carpeta, "fondeo.json", hay);
  const d = datos.data;
  if (!hay) return <Aviso nivel="error">Este resultado no tiene fondeo.json.</Aviso>;
  if (!d) return <p>Cargando…</p>;
  const c = d.criterio;
  return (
    <>
      <Aviso
        nivel={c.apta ? "info" : "advertencia"}
        titulo={`${d.origen} · ${d.simbolo} ${d.tf}: ${c.apta ? "apta" : "no apta"}`}
      >
        Perfil «{d.perfil.nombre}» ({textoPerfil(d.perfil)}).{" "}
        {c.apta ? "Cumple todos los mínimos de fondeo." : `No es apta porque ${c.explicacion.join("; ")}.`}{" "}
        Antes de pagar un challenge, pásala por la cuenta demo.
      </Aviso>
      <Panel titulo="Validación">
        <p>
          Veredicto {d.validacion.veredicto}
          {d.validacion.reducida ? " (con la configuración reducida: solo orienta)" : ""}:{" "}
          {enlace(d.validacion.carpeta, "ver la validación")}.
        </p>
      </Panel>
      {d.prop ? (
        <Panel titulo="El challenge">
          <Simulacion s={d.prop.confirmado} perfil={d.perfil} />
          <p className="estres-nota">
            Mínimos de apta: pasar al menos el {pct(c.minimos.p_pasar, 0)} de las veces y romper una
            regla de pérdida como mucho el {pct(c.minimos.p_romper, 0)}. Medido en su tramo de
            prueba ({d.prop.dias_operados} días operados de {d.prop.dias}), antes del holdout:{" "}
            {enlace(d.prop.carpeta, "ver el estudio prop firm")}.
          </p>
        </Panel>
      ) : (
        <p className="estres-nota">Sin una validación robusta o moderada, el challenge no se simula.</p>
      )}
      {d.avisos.map((a) => (
        <Aviso key={a} nivel="advertencia">
          {a}
        </Aviso>
      ))}
    </>
  );
}

/** Pantalla de `forja cartera-fondeo`: las carteras poco correlacionadas frente al perfil. */
export function PantallaCarteraFondeo({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "cartera.json");
  const datos = useFichero<DatosCartera>(carpeta.carpeta, "cartera.json", hay);
  const d = datos.data;
  if (!hay) return <Aviso nivel="error">Este resultado no tiene cartera.json.</Aviso>;
  if (!d) return <p>Cargando…</p>;
  return (
    <>
      <Aviso nivel={d.aptas ? "info" : "advertencia"} titulo={`Cartera para «${d.perfil.nombre}»`}>
        {d.miembros.length} estrategias validadas; {d.carteras.length} carteras con todas sus
        correlaciones por debajo de {d.corr_max}; {d.aptas} aptas. Cada cartera evaluada cuenta en el
        registro de pruebas.
      </Aviso>
      <Panel titulo="Carteras">
        <Tabla
          columnas={[
            { clave: "a", titulo: "Estrategias", celda: (c: CarteraEvaluada) => c.activos.join(", ") },
            { clave: "r", titulo: "Riesgo", numerica: true, celda: (c) => `×${c.confirmado.factor_riesgo}` },
            { clave: "p", titulo: "Pasa", numerica: true, celda: (c) => pct(c.confirmado.p_pasar, 1) },
            { clave: "x", titulo: "Rompe", numerica: true, celda: (c) => pct(romper(c.confirmado), 1) },
            { clave: "v", titulo: "", celda: (c) => (c.criterio.apta ? "apta" : "no apta") },
          ]}
          filas={d.carteras}
        />
        {!d.carteras.length && (
          <p className="estres-nota">
            Ninguna combinación tiene las correlaciones lo bastante bajas, o no hay dos estrategias
            validadas.
          </p>
        )}
        <p className="estres-nota">
          Lo peor de cada día se suma como si coincidiera en todas (lo prudente), y el riesgo se ajusta
          escalando los días, sin el redondeo del lote: la demo en MT5 es la que lo confirma.
        </p>
      </Panel>
      {d.avisos.map((a) => (
        <Aviso key={a} nivel="advertencia">
          {a}
        </Aviso>
      ))}
    </>
  );
}

interface ResumenFondeo {
  carpeta: string;
  modo: "fondeo" | "cartera_fondeo";
  perfil: string | null;
  actualizada: string;
  simbolo?: string;
  tf?: string;
  apta?: boolean;
  carteras?: number;
  aptas?: number;
}

/** La lista de estudios de fondeo y carteras, bajo la de campañas. */
export function ListaFondeo() {
  const lista = useQuery({
    queryKey: ["fondeo"],
    queryFn: async () => {
      const r = await fetch("/api/fondeo");
      if (!r.ok) throw new Error(`la API respondió ${r.status}`);
      return (await r.json()) as ResumenFondeo[];
    },
  });
  if (!lista.data?.length) return null;
  return (
    <>
      <h2 className="resultado-subtitulo">Cuentas fondeadas</h2>
      <ul className="resultado-lista">
        {lista.data.map((f) => (
          <li key={f.carpeta}>
            <Link to={`/resultados?ruta=${encodeURIComponent(f.carpeta)}`}>
              <b>{f.modo === "fondeo" ? `${f.simbolo} ${f.tf}` : "Cartera para el challenge"}</b>
            </Link>
            <span>
              {f.modo === "fondeo"
                ? `${f.apta ? "apta" : "no apta"} · ${f.perfil ?? ""}`
                : `${f.aptas ?? 0} aptas de ${f.carteras ?? 0} carteras · ${f.perfil ?? ""}`}
            </span>
            <span className="cifras resultado-fecha">{f.actualizada.slice(0, 16).replace("T", " ")}</span>
          </li>
        ))}
      </ul>
    </>
  );
}
