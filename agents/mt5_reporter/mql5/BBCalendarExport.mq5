//+------------------------------------------------------------------+
//| BBCalendarExport.mq5                                             |
//| Brother Bot -- MT5 economic-calendar export (a SERVICE).         |
//|                                                                  |
//| WHAT IT DOES: every InpEveryMinutes minutes it reads the         |
//| terminal's own economic calendar for [now-InpDaysBack days,      |
//| now+InpDaysAhead days] and writes ONE CSV to the COMMON files    |
//| folder, atomically (temp file, then move over the old one).      |
//| mt5_calendar_push.py reads that CSV and sends it to the          |
//| platform. THIS FILE MAKES NO WebRequest, HOLDS NO SECRET, SENDS  |
//| NO ORDER and calls no trade function. It only reads the          |
//| calendar and writes a file.                                      |
//|                                                                  |
//| WHY A SERVICE: it runs on its own, without a chart, starts with  |
//| the terminal and keeps running when nobody is logged in to the   |
//| chart. (A script would have to be dropped on a chart and dies    |
//| with it.) NOT KNOWN: whether the calendar functions behave       |
//| identically in a service on every build; the Experts journal     |
//| line "calendar: N values" is the proof to look for.              |
//|                                                                  |
//| ABSENT IS NOT ZERO: a value MT5 does not have (LONG_MIN) is an   |
//| EMPTY cell, never 0. Present values are written as MT5 reports   |
//| them (already divided by 1e6 by the Get...Value() methods) with  |
//| the event's own digits; `unit` and `multiplier` say what the     |
//| number means (e.g. PERCENT, or K / M / B).                       |
//|                                                                  |
//| A CLOCK NEEDS TWO WITNESSES: calendar times are TRADE-SERVER     |
//| time. The CSV carries the RAW server stamp (time_server) and,    |
//| captured at write time, written_server, written_gmt and          |
//| gmt_offset_s = TimeGMT - TimeTradeServer. This file converts     |
//| NOTHING; the platform checks the offset against its own broker   |
//| calendar and refuses a row it cannot verify. DST CAVEAT:         |
//| gmt_offset_s is the offset NOW; an event on the other side of a  |
//| clock change is converted by the platform's calendar, not by     |
//| this one number.                                                 |
//|                                                                  |
//| NOT COMPILED: written without access to MetaEditor. Compile it   |
//| in MetaEditor and read the errors before trusting it.            |
//+------------------------------------------------------------------+
#property service
#property copyright "Brother Bot"
#property version   "1.00"
#property description "Writes the MT5 economic calendar to a CSV in the Common files folder. No network, no trading."

input int    InpEveryMinutes = 5;                 // write the file every N minutes
input int    InpDaysBack     = 3;                 // window start: now - N days
input int    InpDaysAhead    = 7;                 // window end:   now + N days
input string InpFileName     = "bb_calendar.csv"; // file in the COMMON files folder

// cache of events already looked up in this run (an event has many values)
ulong              g_ev_ids[];
MqlCalendarEvent   g_evs[];
string             g_ev_ccy[];
string             g_ev_country[];

//+------------------------------------------------------------------+
string Q(string s)
  {
   StringReplace(s, "\r", " ");
   StringReplace(s, "\n", " ");
   StringReplace(s, "\"", "\"\"");
   return("\"" + s + "\"");
  }
//+------------------------------------------------------------------+
// "CALENDAR_UNIT_PERCENT" -> "PERCENT"; the enum name is the truth, no list to keep in step
string Tail(string enum_name, string prefix)
  {
   StringReplace(enum_name, prefix, "");
   return(enum_name);
  }
//+------------------------------------------------------------------+
bool LookupEvent(ulong event_id, MqlCalendarEvent &ev, string &ccy, string &country)
  {
   int n = ArraySize(g_ev_ids);
   for(int i = 0; i < n; i++)
      if(g_ev_ids[i] == event_id)
        {
         ev = g_evs[i];
         ccy = g_ev_ccy[i];
         country = g_ev_country[i];
         return(true);
        }
   MqlCalendarCountry c;
   if(!CalendarEventById(event_id, ev))
      return(false);
   if(!CalendarCountryById(ev.country_id, c))
      return(false);
   ccy = c.currency;
   country = c.code;
   ArrayResize(g_ev_ids, n + 1);
   ArrayResize(g_evs, n + 1);
   ArrayResize(g_ev_ccy, n + 1);
   ArrayResize(g_ev_country, n + 1);
   g_ev_ids[n] = event_id;
   g_evs[n] = ev;
   g_ev_ccy[n] = ccy;
   g_ev_country[n] = country;
   return(true);
  }
//+------------------------------------------------------------------+
// empty string when MT5 has no such value -- never "0"
string Num(bool has, double v, int digits)
  {
   if(!has)
      return("");
   return(DoubleToString(v, digits));
  }
//+------------------------------------------------------------------+
bool ExportOnce()
  {
   datetime srv = TimeTradeServer();
   MqlCalendarValue values[];
   ResetLastError();
   if(!CalendarValueHistory(values, srv - InpDaysBack * 86400, srv + InpDaysAhead * 86400))
     {
      PrintFormat("BBCalendarExport: CalendarValueHistory failed, error %d. File NOT touched.", GetLastError());
      return(false);
     }
   int total = ArraySize(values);
   if(total <= 0)
     {
      // an empty answer is far more likely 'calendar not synced yet' than 'no events in ten days'.
      // Keep the old file: it ages, and the push tool refuses an old file.
      Print("BBCalendarExport: calendar returned 0 values (not synced yet?). File NOT touched.");
      return(false);
     }

   // the two clock readings, taken together, at write time
   long written_server = (long)TimeTradeServer();
   long written_gmt    = (long)TimeGMT();
   long gmt_offset_s   = written_gmt - written_server;

   string tmp = InpFileName + ".tmp";
   int h = FileOpen(tmp, FILE_WRITE | FILE_TXT | FILE_UNICODE | FILE_COMMON);
   if(h == INVALID_HANDLE)
     {
      PrintFormat("BBCalendarExport: cannot open %s, error %d", tmp, GetLastError());
      return(false);
     }
   FileWriteString(h, "value_id,event_id,time_server,written_server,written_gmt,gmt_offset_s,country,currency,"
                      "event,importance,unit,multiplier,actual,forecast,previous,revised_previous\r\n");
   int written = 0, skipped = 0;
   for(int i = 0; i < total; i++)
     {
      MqlCalendarEvent ev;
      string ccy, country;
      if(!LookupEvent(values[i].event_id, ev, ccy, country))
        {
         skipped++;               // never write a row whose event we could not name
         continue;
        }
      int d = (int)ev.digits;
      string line = StringFormat("%I64u,%I64u,%I64d,%I64d,%I64d,%I64d,",
                                 values[i].id, values[i].event_id, (long)values[i].time,
                                 written_server, written_gmt, gmt_offset_s);
      line += country + "," + ccy + "," + Q(ev.name) + ","
              + Tail(EnumToString(ev.importance), "CALENDAR_IMPORTANCE_") + ","
              + Tail(EnumToString(ev.unit), "CALENDAR_UNIT_") + ","
              + Tail(EnumToString(ev.multiplier), "CALENDAR_MULTIPLIER_") + ","
              + Num(values[i].HasActualValue(),   values[i].GetActualValue(),   d) + ","
              + Num(values[i].HasForecastValue(), values[i].GetForecastValue(), d) + ","
              + Num(values[i].HasPreviousValue(), values[i].GetPreviousValue(), d) + ","
              + Num(values[i].HasRevisedValue(),  values[i].GetRevisedValue(),  d) + "\r\n";
      FileWriteString(h, line);
      written++;
     }
   FileClose(h);

   // atomic: the finished temp file replaces the old one in one step
   ResetLastError();
   if(!FileMove(tmp, FILE_COMMON, InpFileName, FILE_REWRITE | FILE_COMMON))
     {
      PrintFormat("BBCalendarExport: FileMove failed, error %d. Old file kept.", GetLastError());
      FileDelete(tmp, FILE_COMMON);
      return(false);
     }
   PrintFormat("BBCalendarExport: calendar: %d values written, %d skipped, gmt_offset_s=%I64d -> %s (Common\\Files)",
               written, skipped, gmt_offset_s, InpFileName);
   return(true);
  }
//+------------------------------------------------------------------+
void OnStart()
  {
   Print("BBCalendarExport started: read-only, no network, no trading.");
   int wait_s = MathMax(1, InpEveryMinutes) * 60;
   while(!IsStopped())
     {
      ExportOnce();
      for(int s = 0; s < wait_s && !IsStopped(); s++)
         Sleep(1000);
     }
   Print("BBCalendarExport stopped.");
  }
//+------------------------------------------------------------------+
