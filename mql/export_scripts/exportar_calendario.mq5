//+------------------------------------------------------------------+
//| exportar_calendario.mq5 — vuelca el calendario económico de MT5   |
//|                                                                  |
//| El calendario de MQL5 solo funciona en línea: en el Strategy     |
//| Tester no hay nada (plan de la fase 8, ADR-0053). Este script lo |
//| escribe en Common\Files\Forja\calendario.csv para que el motor   |
//| de Forja y el EA en el tester lean los mismos eventos.           |
//| Solo la hora programada, la moneda y la importancia: nunca el    |
//| dato publicado. La hora va en hora del servidor, como las barras;|
//| el importador de Forja la pasa a UTC.                            |
//+------------------------------------------------------------------+
#property script_show_inputs
#property strict

input int InpDias = 7300;  // días hacia atrás desde hoy

string Limpio(string s)
  {
   StringReplace(s, ",", ";");
   StringReplace(s, "\n", " ");
   StringReplace(s, "\r", " ");
   return s;
  }

void OnStart()
  {
   for(int i = 0; i < 60 && !TerminalInfoInteger(TERMINAL_CONNECTED); i++)
      Sleep(500);
   if(!TerminalInfoInteger(TERMINAL_CONNECTED))
     {
      Print("Forja: sin conexión con el servidor: el calendario no responde sin conexión");
      return;
     }
   datetime hasta = TimeTradeServer() + 30 * 86400;  // lo ya programado del próximo mes
   datetime desde = TimeTradeServer() - (datetime)InpDias * 86400;
   long desfase = (long)(TimeTradeServer() - TimeGMT());
   string ruta = "Forja\\calendario.csv";
   int f = FileOpen(ruta, FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
   if(f == INVALID_HANDLE)
     {
      PrintFormat("Forja: no se puede escribir %s (error %d)", ruta, GetLastError());
      return;
     }
   FileWriteString(f, "# forja exportar_calendario v1\n");
   FileWriteString(f, "# servidor=" + AccountInfoString(ACCOUNT_SERVER) + "\n");
   FileWriteString(f, "# desfase_servidor_actual_s=" + IntegerToString(desfase) + "\n");
   FileWriteString(f, "time_servidor,moneda,importancia,evento_id,nombre\n");
   int escritos = 0;
   datetime primero = 0;
   // Por tramos: el servidor no da más de cierto número de eventos por petición.
   for(datetime a = desde; a < hasta; a += 30 * 86400)
     {
      datetime b = MathMin(a + 30 * 86400, hasta);
      MqlCalendarValue valores[];
      int n = CalendarValueHistory(valores, a, b, NULL, NULL);
      if(n <= 0)
         continue;
      for(int i = 0; i < n; i++)
        {
         if(valores[i].time < a || valores[i].time >= b)
            continue;  // el borde de dos tramos, una sola vez
         MqlCalendarEvent ev;
         MqlCalendarCountry pais;
         if(!CalendarEventById(valores[i].event_id, ev) || !CalendarCountryById(ev.country_id, pais))
            continue;
         if(ev.time_mode != CALENDAR_TIMEMODE_DATETIME)
            continue;  // sin hora concreta (todo el día, sin fijar): no sirve para una ventana
         if(primero == 0)
            primero = valores[i].time;
         FileWriteString(f, IntegerToString((long)valores[i].time) + "," + pais.currency + "," +
                            IntegerToString((int)ev.importance) + "," + IntegerToString((long)ev.id) + "," +
                            Limpio(ev.name) + "\n");
         escritos++;
        }
     }
   FileClose(f);
   PrintFormat("Forja: %d eventos del calendario desde %s en %s", escritos, TimeToString(primero), ruta);
  }
