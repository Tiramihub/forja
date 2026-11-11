"""El importador de EAs (§11; plan de la fase 7, §3): la vuelta completa de las referencias, los
patrones de EAs simples de MQL5 y MQL4, y lo que no entiende con su línea exacta."""

from pathlib import Path

import pytest

from core.graph.hash import hash_logica
from core.graph.migrar import cargar_fichero
from core.graph.validar import validar
from core.mql.generador import generar
from core.mql.importar import importar_ea

REF = Path(__file__).resolve().parents[1] / "paridad" / "estrategias"
REFERENCIAS = sorted(f.stem for f in REF.glob("*.json"))

CRUCE_MQL5 = """\
#include <Trade/Trade.mqh>
input int    FastPeriod = 12;   // media rápida
input int    SlowPeriod = 26;
input double Lots       = 0.05;
input int    StopLoss   = 300;  // en puntos
input int    TakeProfit = 600;
CTrade trade;
int hFast, hSlow;
double fast[], slow[];

int OnInit()
  {
   hFast = iMA(_Symbol, PERIOD_H4, FastPeriod, 0, MODE_EMA, PRICE_CLOSE);
   hSlow = iMA(_Symbol, PERIOD_H4, SlowPeriod, 0, MODE_EMA, PRICE_CLOSE);
   ArraySetAsSeries(fast, true);
   ArraySetAsSeries(slow, true);
   return INIT_SUCCEEDED;
  }

void OnTick()
  {
   if(CopyBuffer(hFast, 0, 0, 3, fast) < 3) return;
   if(CopyBuffer(hSlow, 0, 0, 3, slow) < 3) return;
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   if(fast[1] > slow[1] && fast[2] <= slow[2])
     {
      double sl = ask - StopLoss * _Point;
      double tp = ask + TakeProfit * _Point;
      trade.Buy(Lots, _Symbol, ask, sl, tp);
     }
   if(fast[1] < slow[1] && fast[2] >= slow[2])
     {
      double sl = bid + StopLoss * _Point;
      double tp = bid - TakeProfit * _Point;
      trade.Sell(Lots, _Symbol, bid, sl, tp);
     }
  }
"""

RSI_MQL4 = """\
extern int    RsiPeriod = 14;
extern double Lots      = 0.1;
extern int    SL        = 200;
extern int    TP        = 400;

int start()
  {
   double rsi = iRSI(NULL, 0, RsiPeriod, PRICE_CLOSE, 1);
   if(rsi < 30)
     {
      double sl = Ask - SL * Point;
      double tp = Ask + TP * Point;
      OrderSend(Symbol(), OP_BUY, Lots, Ask, 3, sl, tp, "rsi", 0, 0, clrGreen);
     }
   return(0);
  }
"""


@pytest.mark.parametrize("nombre", REFERENCIAS)
def test_vuelta_completa_de_las_referencias(nombre: str) -> None:
    g = cargar_fichero(REF / f"{nombre}.json")
    r = importar_ea(generar(g))
    assert r.origen == "forja" and r.grafo is not None and not r.avisos
    assert hash_logica(r.grafo) == hash_logica(g)


def test_un_ea_de_forja_editado_a_mano() -> None:
    g = cargar_fichero(REF / "01_cruce_ema.json")
    texto = generar(g).replace(f"// hash_logica: {hash_logica(g)}", "// hash_logica: " + "0" * 64)
    r = importar_ea(texto)
    assert r.grafo is not None and "editó a mano" in r.avisos[0]


def test_cruce_de_medias_en_mql5() -> None:
    r = importar_ea(CRUCE_MQL5, "cruce")
    assert r.origen == "patrones" and r.grafo is not None, r.avisos
    g = r.grafo
    assert validar(g) == [] and g.timeframe == "H4"
    tipos = {n.id: n.tipo for n in g.nodos}
    assert sorted(t for t in tipos.values() if t == "indicador.ema") == ["indicador.ema"] * 2
    assert {"logica.cruza_arriba", "logica.cruza_abajo"} <= set(tipos.values())
    periodos = sorted(int(n.params["periodo"].valor) for n in g.nodos if n.tipo == "indicador.ema")
    assert periodos == [12, 26]
    stop = next(n for n in g.nodos if n.id == "stop_compra")
    assert stop.params["distancia"].valor == 300 and stop.params["unidad"].valor == "puntos"
    assert next(n for n in g.nodos if n.id == "riesgo_venta").params["lotes"].valor == 0.05
    assert not r.no_entendido


def test_rsi_en_mql4() -> None:
    r = importar_ea(RSI_MQL4, "rsi")
    assert r.grafo is not None and validar(r.grafo) == [], r.avisos
    rsi = next(n for n in r.grafo.nodos if n.tipo == "indicador.rsi")
    assert rsi.params["periodo"].valor == 14
    comp = next(n for n in r.grafo.nodos if n.tipo == "logica.comparar")
    assert comp.params["operador"].valor == "<"
    assert (
        next(n for n in r.grafo.nodos if n.id == "objetivo_compra").params["distancia"].valor == 400
    )


def test_lo_que_no_entiende_sale_con_su_linea() -> None:
    texto = CRUCE_MQL5.replace("if(fast[1] < slow[1] && fast[2] >= slow[2])",
                               "if(fast[0] < slow[3] || MathAbs(fast[1]) > 2)")  # fmt: skip
    r = importar_ea(texto)
    assert r.grafo is not None  # la compra sí se entiende
    assert any(x.numero == 32 and "condición" in x.motivo for x in r.no_entendido)


def test_sin_nada_que_entender() -> None:
    r = importar_ea("void OnTick() { Print(1); }")
    assert r.grafo is None and r.origen == "ninguno" and "Copilot" in r.avisos[0]


def test_sin_stop_se_avisa_y_se_puede_completar() -> None:
    texto = RSI_MQL4.replace("Ask - SL * Point", "0").replace("sl, tp", "0, tp")
    r = importar_ea(texto)
    assert r.grafo is not None and any("stop" in a for a in r.avisos)


COMPACTO = """\
input int Rapida = 10;
CTrade trade; int h1, h2; double a[], b[];
int OnInit(){h1=iMA(_Symbol,PERIOD_H1,Rapida,0,MODE_EMA,PRICE_CLOSE);h2=iMA(_Symbol,PERIOD_H1,50,0,MODE_EMA,PRICE_CLOSE);ArraySetAsSeries(a,true);ArraySetAsSeries(b,true);return 0;}
void OnTick(){
 CopyBuffer(h1,0,0,3,a); CopyBuffer(h2,0,0,3,b);
 if(a[1] > b[1] && a[2] <= b[2]) trade.Buy(0.1);
}
"""  # noqa: E501


def test_un_if_de_una_linea_y_varias_llamadas_por_linea() -> None:
    """Revisión del cierre de la 7a: el `if(...) orden;` de una línea y dos indicadores en una."""
    r = importar_ea(COMPACTO)
    assert r.origen == "patrones" and r.grafo is not None and r.no_entendido == []
    tipos = sorted(n.tipo for n in r.grafo.nodos)
    assert tipos.count("indicador.ema") == 2 and "logica.cruza_arriba" in tipos


def test_copybuffer_sin_serie_se_avisa() -> None:
    r = importar_ea(COMPACTO.replace("ArraySetAsSeries(a,true);", ""))
    [x] = r.no_entendido
    assert "ArraySetAsSeries" in x.motivo and x.numero == 5
