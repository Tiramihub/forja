/** El Bot Legendario (ADR-0022): cinco decisiones, la IA investiga en internet qué funciona, cita
 * sus fuentes y monta el bot. Termina en una estrategia nueva del proyecto, con el grafo como v1.
 * Lo que trae es una idea, no una prueba: se valida en Forja como cualquier otra. */
import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Aviso } from "../diseno";
import { api, type PreguntasLegendario, type ResultadoLegendario } from "./api";
import { documentoInforme, escapar, markdownSeguro, tablaGrafo } from "./informe";
import { VisorInforme } from "./VisorInforme";
import { TIMEFRAMES } from "./modelo";

const ESTILOS: [PreguntasLegendario["estilo"], string][] = [
  ["scalping", "Scalping"],
  ["intradia", "Intradía"],
  ["swing", "Swing"],
];
const TIPOS: [PreguntasLegendario["tipo"], string][] = [
  ["tendencia", "Tendencia"],
  ["reversion", "Reversión a la media"],
  ["ruptura", "Ruptura"],
  ["momentum", "Momentum"],
  ["rango", "Rango"],
];
const RIESGOS: [PreguntasLegendario["riesgo"], string][] = [
  ["conservador", "Conservador (0,5 %)"],
  ["moderado", "Moderado (1 %)"],
  ["agresivo", "Agresivo (2 %)"],
];

/** Solo enlaces web: lo demás (un `javascript:` colado por una página leída) no se enlaza. */
function esWeb(url: string): boolean {
  return /^https?:\/\//i.test(url.trim());
}

function lista(items: string[]): string {
  return items.length ? `<ul>${items.map((x) => `<li>${escapar(x)}</li>`).join("")}</ul>` : "";
}

function informeLegendario(r: ResultadoLegendario, p: PreguntasLegendario): string {
  const i = r.informe;
  const web = i.fuentes.filter((f) => esWeb(f.url));
  const fuentes = web.length
    ? `<ul>${web
        .map(
          (f) =>
            `<li><a href="${escapar(f.url)}">${escapar(f.titulo)}</a>` +
            `${f.aporta ? ` — ${escapar(f.aporta)}` : ""}</li>`,
        )
        .join("")}</ul>`
    : "<p>Sin fuentes consultadas: la idea sale de lo que sabe el modelo.</p>";
  return documentoInforme(
    `Bot Legendario · ${i.titulo}`,
    `${p.mercado.toUpperCase()} · ${p.timeframe} · ${p.estilo} · ${p.tipo} · riesgo ${p.riesgo} · ` +
      `${new Date().toISOString().slice(0, 10)}`,
    [
      { titulo: "La idea", html: `<p>${escapar(r.aviso_idea)}</p>${markdownSeguro(i.idea)}` },
      { titulo: "Reglas", html: lista(i.reglas) },
      { titulo: "Por qué", html: markdownSeguro(i.por_que) },
      { titulo: "Riesgos", html: lista(i.riesgos) },
      { titulo: "Fuentes", html: fuentes },
      { titulo: "El grafo", html: r.grafo ? tablaGrafo(r.grafo.nodos) : "<p>Sin grafo.</p>" },
    ],
  );
}

export function BotLegendario({ proyecto }: { proyecto: number | null }) {
  const navegar = useNavigate();
  const simbolos = useQuery({ queryKey: ["simbolos"], queryFn: api.simbolos, staleTime: 60_000 });
  const [p, setP] = useState<PreguntasLegendario>({
    estilo: "intradia",
    mercado: "XAUUSD",
    tipo: "tendencia",
    timeframe: "H1",
    riesgo: "moderado",
  });
  const [pensando, setPensando] = useState(false);
  const [segundos, setSegundos] = useState(0);
  const [r, setR] = useState<ResultadoLegendario | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [verInforme, setVerInforme] = useState(false);
  const peticion = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!pensando) return;
    const inicio = Date.now();
    const t = setInterval(() => setSegundos(Math.round((Date.now() - inicio) / 1000)), 1000);
    return () => clearInterval(t);
  }, [pensando]);
  useEffect(() => () => peticion.current?.abort(), []);

  async function investigar() {
    setError(null);
    setR(null);
    setSegundos(0);
    setPensando(true);
    const c = new AbortController();
    peticion.current = c;
    try {
      setR(await api.legendario(p, c.signal));
    } catch (e) {
      if (!c.signal.aborted) setError(e instanceof Error ? e.message : String(e));
    } finally {
      setPensando(false);
    }
  }

  async function crear() {
    if (!r?.grafo || proyecto === null) return;
    const nombre = r.informe.titulo.slice(0, 120);
    try {
      // Antes de crear nada: una estrategia sin versión se quedaría vacía en el proyecto.
      const v = await api.validar(r.grafo);
      if (!v.valido) {
        setError(`El grafo no valida: ${v.errores.map((x) => x.mensaje).join(" · ")}`);
        return;
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      return;
    }
    let creada: number | null = null;
    try {
      creada = (await api.crearEstrategia(proyecto, nombre)).id;
      await api.guardar(creada, r.grafo, `Bot Legendario: ${r.informe.titulo}`.slice(0, 200));
      navegar(`/lienzo/${creada}`);
    } catch (e) {
      const motivo = e instanceof Error ? e.message : String(e);
      setError(
        creada === null
          ? motivo
          : `Se creó «${nombre}», pero sin versión (${motivo}): ábrela y guarda el grafo.`,
      );
    }
  }

  const fase = segundos < 90 ? "Investigando en internet…" : "Montando el bot en el lienzo…";
  const opcionesMercado = [
    ...new Set([p.mercado, ...(simbolos.data ?? []).map((s) => s.simbolo)]),
  ].sort();

  return (
    <section className="panel legendario" aria-label="Bot Legendario">
      <h2 className="panel-titulo">Bot Legendario</h2>
      <p className="paleta-nota">
        Cinco decisiones: la IA busca en internet qué funciona, cita sus fuentes y monta el bot.
        Trae una idea, no una prueba: luego se valida en Forja.
      </p>
      <div className="legendario-preguntas">
        <label className="prop-fila">
          <span>Estilo</span>
          <select
            className="prop-campo"
            value={p.estilo}
            onChange={(e) => setP({ ...p, estilo: e.target.value as PreguntasLegendario["estilo"] })}
          >
            {ESTILOS.map(([v, n]) => (
              <option key={v} value={v}>
                {n}
              </option>
            ))}
          </select>
        </label>
        <label className="prop-fila">
          <span>Mercado</span>
          <input
            className="prop-campo"
            list="legendario-mercados"
            value={p.mercado}
            onChange={(e) => setP({ ...p, mercado: e.target.value.toUpperCase() })}
          />
          <datalist id="legendario-mercados">
            {opcionesMercado.map((m) => (
              <option key={m} value={m} />
            ))}
          </datalist>
        </label>
        <label className="prop-fila">
          <span>Tipo</span>
          <select
            className="prop-campo"
            value={p.tipo}
            onChange={(e) => setP({ ...p, tipo: e.target.value as PreguntasLegendario["tipo"] })}
          >
            {TIPOS.map(([v, n]) => (
              <option key={v} value={v}>
                {n}
              </option>
            ))}
          </select>
        </label>
        <label className="prop-fila">
          <span>Timeframe</span>
          <select
            className="prop-campo"
            value={p.timeframe}
            onChange={(e) =>
              setP({ ...p, timeframe: e.target.value as PreguntasLegendario["timeframe"] })
            }
          >
            {TIMEFRAMES.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
        </label>
        <label className="prop-fila">
          <span>Riesgo</span>
          <select
            className="prop-campo"
            value={p.riesgo}
            onChange={(e) => setP({ ...p, riesgo: e.target.value as PreguntasLegendario["riesgo"] })}
          >
            {RIESGOS.map(([v, n]) => (
              <option key={v} value={v}>
                {n}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="trabajos-botones">
        <button
          type="button"
          className="herramienta herramienta-principal"
          disabled={pensando || !/^[A-Za-z0-9._-]{1,20}$/.test(p.mercado)}
          onClick={() => void investigar()}
        >
          {pensando ? `${fase} ${segundos} s` : "Crear el bot"}
        </button>
        {pensando && (
          <button type="button" className="herramienta" onClick={() => peticion.current?.abort()}>
            Cancelar
          </button>
        )}
      </div>
      {pensando && (
        <p className="paleta-nota">Suele tardar dos o tres minutos: busca, lee las fuentes y monta.</p>
      )}
      {error && <Aviso nivel="error">{error}</Aviso>}
      {r && (
        <div className="legendario-resultado">
          <h3 className="prop-titulo">{r.informe.titulo}</h3>
          <p className="copiloto-quien">
            {r.local ? `Modelo local (${r.modelo}), de reserva` : `Claude Code (${r.modelo})`} ·{" "}
            {r.segundos} s
          </p>
          <Aviso nivel="info">{r.aviso_idea}</Aviso>
          {r.avisos.map((a) => (
            <Aviso key={a} nivel="advertencia">
              {a}
            </Aviso>
          ))}
          <p className="copiloto-explicacion">{r.informe.idea}</p>
          {r.informe.indicadores.length > 0 && (
            <p className="paleta-nota">Indicadores: {r.informe.indicadores.join(" · ")}</p>
          )}
          {r.informe.fuentes.length > 0 && (
            <ul className="legendario-fuentes">
              {r.informe.fuentes.filter((f) => esWeb(f.url)).map((f) => (
                <li key={f.url}>
                  <a href={f.url} target="_blank" rel="noreferrer noopener">
                    {f.titulo}
                  </a>
                  {f.aporta ? ` — ${f.aporta}` : ""}
                </li>
              ))}
            </ul>
          )}
          {r.errores.length > 0 && (
            <Aviso nivel="error" titulo="No se pudo montar un grafo válido">
              {r.errores.join(" · ")}
            </Aviso>
          )}
          <div className="trabajos-botones">
            <button
              type="button"
              className="herramienta herramienta-principal"
              disabled={!r.grafo || proyecto === null}
              onClick={() => void crear()}
            >
              Crear la estrategia ({r.grafo?.nodos.length ?? 0} nodos)
            </button>
            <button
              type="button"
              className="herramienta"
              onClick={() => setVerInforme(true)}
            >
              Informe
            </button>
            <button type="button" className="herramienta" onClick={() => setR(null)}>
              Descartar
            </button>
          </div>
          {proyecto === null && <p className="paleta-nota">Crea un proyecto para guardarla.</p>}
          {verInforme && (
            <VisorInforme
              html={informeLegendario(r, p)}
              nombre={`Bot Legendario · ${r.informe.titulo}`}
              onCerrar={() => setVerInforme(false)}
            />
          )}
        </div>
      )}
    </section>
  );
}
