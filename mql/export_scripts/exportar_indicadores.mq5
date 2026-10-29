//+------------------------------------------------------------------+
//| exportar_indicadores.mq5 — valores golden para Forja             |
//|                                                                  |
//| Lee velas de Common\Files\Forja\golden_velas.csv                 |
//| (unix_s,open,high,low,close,tick_volume), las carga en un        |
//| símbolo personalizado como barras M1 consecutivas, calcula los   |
//| indicadores nativos de MT5 y escribe                             |
//| Common\Files\Forja\golden_valores.csv.                           |
//| Así MT5 y Forja calculan sobre velas idénticas (plan de la       |
//| Fase 1, §7). Script determinista: sin IA y sin red.              |
//+------------------------------------------------------------------+
#property script_show_inputs
#property strict

input string InpEntrada = "Forja\\golden_velas.csv";
input string InpSalida  = "Forja\\golden_valores.csv";
input string InpPrefijo = "FORJA_G";
input int    InpDigitos = 5;

struct Indicador
  {
   string nombre;
   int    handle;
   int    buffer;
  };

Indicador g_ind[];

void Agregar(const string nombre, const int handle, const int buffer)
  {
   int n = ArraySize(g_ind);
   ArrayResize(g_ind, n + 1);
   g_ind[n].nombre = nombre;
   g_ind[n].handle = handle;
   g_ind[n].buffer = buffer;
  }

int LeerVelas(MqlRates &rates[])
  {
   int f = FileOpen(InpEntrada, FILE_READ | FILE_CSV | FILE_ANSI | FILE_COMMON, ',');
   if(f == INVALID_HANDLE)
     {
      PrintFormat("Forja: no se puede abrir %s (error %d)", InpEntrada, GetLastError());
      return 0;
     }
   int n = 0;
   while(!FileIsEnding(f))
     {
      string t = FileReadString(f);
      if(t == "")
         break;
      ArrayResize(rates, n + 1, 100000);
      rates[n].time        = (datetime)StringToInteger(t);
      rates[n].open        = StringToDouble(FileReadString(f));
      rates[n].high        = StringToDouble(FileReadString(f));
      rates[n].low         = StringToDouble(FileReadString(f));
      rates[n].close       = StringToDouble(FileReadString(f));
      rates[n].tick_volume = (long)StringToDouble(FileReadString(f));
      rates[n].real_volume = 0;
      rates[n].spread      = 0;
      n++;
     }
   FileClose(f);
   return n;
  }

bool EsperarDatos(const string simbolo, const int n)
  {
   for(int k = 0; k < 600; k++)
     {
      if(SeriesInfoInteger(simbolo, PERIOD_M1, SERIES_SYNCHRONIZED) && Bars(simbolo, PERIOD_M1) == n)
         return true;
      Sleep(100);
     }
   PrintFormat("Forja: %s tiene %d barras y se esperaban %d", simbolo, Bars(simbolo, PERIOD_M1), n);
   return false;
  }

void OnStart()
  {
   MqlRates rates[];
   int n = LeerVelas(rates);
   if(n == 0)
      return;

   // Un símbolo nuevo en cada ejecución: así ningún indicador ve un historial viejo.
   string sim = InpPrefijo + IntegerToString(GetTickCount());
   if(!CustomSymbolCreate(sim, "Forja"))
     {
      PrintFormat("Forja: no se puede crear %s (error %d)", sim, GetLastError());
      return;
     }
   CustomSymbolSetInteger(sim, SYMBOL_DIGITS, InpDigitos);
   if(CustomRatesReplace(sim, rates[0].time, rates[n - 1].time, rates) != n)
     {
      PrintFormat("Forja: CustomRatesReplace no cargó las %d velas (error %d)", n, GetLastError());
      return;
     }
   SymbolSelect(sim, true);
   if(!EsperarDatos(sim, n))
     {
      Print("Forja: el símbolo personalizado no se sincronizó");
      return;
     }

   string s = sim;
   ENUM_TIMEFRAMES p = PERIOD_M1;
   Agregar("sma_20", iMA(s, p, 20, 0, MODE_SMA, PRICE_CLOSE), 0);
   Agregar("ema_20", iMA(s, p, 20, 0, MODE_EMA, PRICE_CLOSE), 0);
   Agregar("ema_50", iMA(s, p, 50, 0, MODE_EMA, PRICE_CLOSE), 0);
   Agregar("smma_20", iMA(s, p, 20, 0, MODE_SMMA, PRICE_CLOSE), 0);
   Agregar("lwma_20", iMA(s, p, 20, 0, MODE_LWMA, PRICE_CLOSE), 0);
   Agregar("dema_20", iDEMA(s, p, 20, 0, PRICE_CLOSE), 0);
   Agregar("tema_20", iTEMA(s, p, 20, 0, PRICE_CLOSE), 0);
   Agregar("rsi_14", iRSI(s, p, 14, PRICE_CLOSE), 0);
   Agregar("rsi_7", iRSI(s, p, 7, PRICE_CLOSE), 0);
   int macd = iMACD(s, p, 12, 26, 9, PRICE_CLOSE);
   Agregar("macd_linea", macd, 0);
   Agregar("macd_senal", macd, 1);
   int sto = iStochastic(s, p, 5, 3, 3, MODE_SMA, STO_LOWHIGH);
   Agregar("estocastico_k", sto, 0);
   Agregar("estocastico_d", sto, 1);
   Agregar("cci_14", iCCI(s, p, 14, PRICE_TYPICAL), 0);
   Agregar("atr_14", iATR(s, p, 14), 0);
   int bb = iBands(s, p, 20, 0, 2.0, PRICE_CLOSE);
   Agregar("bollinger_media", bb, 0);
   Agregar("bollinger_superior", bb, 1);
   Agregar("bollinger_inferior", bb, 2);
   int adx = iADX(s, p, 14);
   Agregar("adx_adx", adx, 0);
   Agregar("adx_mas_di", adx, 1);
   Agregar("adx_menos_di", adx, 2);
   Agregar("sar_002_02", iSAR(s, p, 0.02, 0.2), 0);
   Agregar("desviacion_20", iStdDev(s, p, 20, 0, MODE_SMA, PRICE_CLOSE), 0);

   int m = ArraySize(g_ind);
   double valores[];
   ArrayResize(valores, m * n);
   for(int k = 0; k < m; k++)
     {
      if(g_ind[k].handle == INVALID_HANDLE)
        {
         PrintFormat("Forja: handle inválido para %s", g_ind[k].nombre);
         return;
        }
      for(int w = 0; w < 600 && BarsCalculated(g_ind[k].handle) < n; w++)
         Sleep(100);
      double buf[];
      if(CopyBuffer(g_ind[k].handle, g_ind[k].buffer, 0, n, buf) != n)
        {
         PrintFormat("Forja: CopyBuffer falló para %s (error %d)", g_ind[k].nombre, GetLastError());
         return;
        }
      // CopyBuffer devuelve del más antiguo al más reciente en un array normal.
      for(int i = 0; i < n; i++)
         valores[k * n + i] = buf[i];
     }

   int f = FileOpen(InpSalida, FILE_WRITE | FILE_CSV | FILE_ANSI | FILE_COMMON, ',');
   if(f == INVALID_HANDLE)
     {
      PrintFormat("Forja: no se puede escribir %s (error %d)", InpSalida, GetLastError());
      return;
     }
   string cabecera = "unix_s";
   for(int k = 0; k < m; k++)
      cabecera += "," + g_ind[k].nombre;
   FileWriteString(f, cabecera + "\n");
   for(int i = 0; i < n; i++)
     {
      string linea = IntegerToString((long)rates[i].time);
      for(int k = 0; k < m; k++)
         linea += "," + DoubleToString(valores[k * n + i], 10);
      FileWriteString(f, linea + "\n");
     }
   FileClose(f);
   PrintFormat("Forja: %d velas y %d indicadores escritos en %s", n, m, InpSalida);
   for(int k = 0; k < m; k++)
      IndicatorRelease(g_ind[k].handle);
   SymbolSelect(sim, false);
   CustomSymbolDelete(sim);
  }
//+------------------------------------------------------------------+
