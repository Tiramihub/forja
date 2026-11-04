//+------------------------------------------------------------------+
//| exportar_datos.mq5 — vuelca el histórico del bróker para Forja   |
//|                                                                  |
//| Barras (CopyRates) del símbolo y periodo del gráfico, y ticks    |
//| (CopyTicks) si se piden, a Common\Files\Forja\.                  |
//| La hora va en hora del servidor (la de MT5), con el desfase      |
//| actual del servidor en la cabecera; el importador de Forja la    |
//| pasa a UTC con la zona del servidor que se le indique.           |
//| Precios de las barras: bid. spread en puntos.                    |
//+------------------------------------------------------------------+
#property script_show_inputs
#property strict

input int  InpBarras = 100000;  // barras desde la más reciente
input bool InpTicks  = false;   // además, los ticks de las últimas InpDiasTicks
input int  InpDiasTicks = 5;

string NombrePeriodo(const ENUM_TIMEFRAMES p)
  {
   string s = EnumToString(p);
   StringReplace(s, "PERIOD_", "");
   return s;
  }

void OnStart()
  {
   string sim = _Symbol;
   string tf = NombrePeriodo(_Period);
   // Los datos del símbolo (swaps, lotes) deben ser los del servidor, no los de la última sesión.
   for(int i = 0; i < 60 && !TerminalInfoInteger(TERMINAL_CONNECTED); i++)
      Sleep(500);
   if(!TerminalInfoInteger(TERMINAL_CONNECTED))
      Print("Forja: sin conexión con el servidor; los datos del símbolo pueden estar anticuados");
   MqlRates rates[];
   ArraySetAsSeries(rates, false);
   int n = CopyRates(sim, _Period, 0, InpBarras, rates);
   if(n <= 0)
     {
      PrintFormat("Forja: CopyRates falló para %s %s (error %d)", sim, tf, GetLastError());
      return;
     }
   long desfase = (long)(TimeTradeServer() - TimeGMT());
   string ruta = "Forja\\" + sim + "_" + tf + ".csv";
   int f = FileOpen(ruta, FILE_WRITE | FILE_CSV | FILE_ANSI | FILE_COMMON, ',');
   if(f == INVALID_HANDLE)
     {
      PrintFormat("Forja: no se puede escribir %s (error %d)", ruta, GetLastError());
      return;
     }
   FileWriteString(f, "# forja exportar_datos v1\n");
   FileWriteString(f, "# simbolo=" + sim + "\n");
   FileWriteString(f, "# timeframe=" + tf + "\n");
   FileWriteString(f, "# servidor=" + AccountInfoString(ACCOUNT_SERVER) + "\n");
   FileWriteString(f, "# desfase_servidor_actual_s=" + IntegerToString(desfase) + "\n");
   FileWriteString(f, "# digitos=" + IntegerToString((int)SymbolInfoInteger(sim, SYMBOL_DIGITS)) + "\n");
   FileWriteString(f, "# punto=" + DoubleToString(SymbolInfoDouble(sim, SYMBOL_POINT), 10) + "\n");
   FileWriteString(f, "# contrato=" + DoubleToString(SymbolInfoDouble(sim, SYMBOL_TRADE_CONTRACT_SIZE), 2) + "\n");
   FileWriteString(f, "# lote_min=" + DoubleToString(SymbolInfoDouble(sim, SYMBOL_VOLUME_MIN), 4) + "\n");
   FileWriteString(f, "# lote_max=" + DoubleToString(SymbolInfoDouble(sim, SYMBOL_VOLUME_MAX), 4) + "\n");
   FileWriteString(f, "# lote_paso=" + DoubleToString(SymbolInfoDouble(sim, SYMBOL_VOLUME_STEP), 4) + "\n");
   FileWriteString(f, "# stops_nivel=" + IntegerToString(SymbolInfoInteger(sim, SYMBOL_TRADE_STOPS_LEVEL)) + "\n");
   FileWriteString(f, "# swap_modo=" + EnumToString((ENUM_SYMBOL_SWAP_MODE)SymbolInfoInteger(sim, SYMBOL_SWAP_MODE)) + "\n");
   FileWriteString(f, "# swap_largo=" + DoubleToString(SymbolInfoDouble(sim, SYMBOL_SWAP_LONG), 6) + "\n");
   FileWriteString(f, "# swap_corto=" + DoubleToString(SymbolInfoDouble(sim, SYMBOL_SWAP_SHORT), 6) + "\n");
   FileWriteString(f, "# swap_triple=" + IntegerToString(SymbolInfoInteger(sim, SYMBOL_SWAP_ROLLOVER3DAYS)) + "\n");
   string sesiones = "";
   for(int dia = 0; dia < 7; dia++)
     {
      datetime desde, hasta;
      for(int s = 0; SymbolInfoSessionTrade(sim, (ENUM_DAY_OF_WEEK)dia, s, desde, hasta); s++)
         sesiones += StringFormat("%s%d:%d-%d", sesiones == "" ? "" : ";", dia, (long)desde, (long)hasta);
     }
   FileWriteString(f, "# sesiones=" + sesiones + "\n");
   FileWriteString(f, "time_servidor,open,high,low,close,tick_volume,spread,real_volume\n");
   int dig = (int)SymbolInfoInteger(sim, SYMBOL_DIGITS);
   for(int i = 0; i < n; i++)
     {
      FileWriteString(f, IntegerToString((long)rates[i].time) + "," +
                         DoubleToString(rates[i].open, dig) + "," +
                         DoubleToString(rates[i].high, dig) + "," +
                         DoubleToString(rates[i].low, dig) + "," +
                         DoubleToString(rates[i].close, dig) + "," +
                         IntegerToString(rates[i].tick_volume) + "," +
                         IntegerToString(rates[i].spread) + "," +
                         IntegerToString(rates[i].real_volume) + "\n");
     }
   FileClose(f);
   PrintFormat("Forja: %d barras de %s %s escritas en %s", n, sim, tf, ruta);

   if(!InpTicks)
      return;
   MqlTick ticks[];
   ulong desde = (ulong)(TimeCurrent() - InpDiasTicks * 86400) * 1000;
   int m = CopyTicksRange(sim, ticks, COPY_TICKS_ALL, desde, 0);
   if(m <= 0)
     {
      PrintFormat("Forja: CopyTicksRange falló (error %d)", GetLastError());
      return;
     }
   string ruta_t = "Forja\\" + sim + "_ticks.csv";
   int g = FileOpen(ruta_t, FILE_WRITE | FILE_CSV | FILE_ANSI | FILE_COMMON, ',');
   if(g == INVALID_HANDLE)
      return;
   FileWriteString(g, "# desfase_servidor_actual_s=" + IntegerToString(desfase) + "\n");
   FileWriteString(g, "time_msc_servidor,bid,ask,flags\n");
   for(int i = 0; i < m; i++)
      FileWriteString(g, IntegerToString(ticks[i].time_msc) + "," + DoubleToString(ticks[i].bid, dig) +
                         "," + DoubleToString(ticks[i].ask, dig) + "," + IntegerToString(ticks[i].flags) + "\n");
   FileClose(g);
   PrintFormat("Forja: %d ticks escritos en %s", m, ruta_t);
  }
//+------------------------------------------------------------------+
