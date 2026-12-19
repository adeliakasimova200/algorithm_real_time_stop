"""Синтетические проверки алгоритмических инвариантов."""
import unittest
import pandas as pd
from config import TAG_FREQ,TAG_TURBINE_FREQUENCY,TAG_LOAD
from detector import detect_stops
from stop_extractor import extract_events
from matcher import match_events

class PipelineTests(unittest.TestCase):
 def frame(self,tags=(TAG_FREQ,TAG_TURBINE_FREQUENCY,TAG_LOAD)):
  ts=pd.date_range("2025-01-01",periods=30,freq="10s");rows=[]
  for i,t in enumerate(ts):
   stop=10<=i<=14;v={TAG_FREQ:0 if stop else 50,TAG_TURBINE_FREQUENCY:0 if stop else 48,TAG_LOAD:0 if stop else 30}
   for tag in tags: rows.append({"dt":t,"alias":tag,"value":v[tag]})
  return pd.DataFrame(rows)
 def test_two_anchors(self):
  t=detect_stops(self.frame((TAG_TURBINE_FREQUENCY,TAG_LOAD)),"1004")
  self.assertEqual(int(t.state.eq("not_working").sum()),5)
 def test_one_anchor_uncertain(self):
  t=detect_stops(self.frame((TAG_TURBINE_FREQUENCY,)),"1004")
  self.assertFalse(t.state.eq("not_working").any());self.assertTrue(t.state.eq("uncertain").all())
 def test_short_event_retained(self):
  e=extract_events(detect_stops(self.frame(),"1004"),"1004")
  self.assertEqual(len(e),1);self.assertEqual(int(e.iloc[0].observation_count),5)
 def test_all_operator_fields_preserved(self):
  s=pd.DataFrame({"stop_start":[pd.Timestamp("2025-01-01 00:05")],"stop_end":[pd.Timestamp("2025-01-01 00:06")]})
  o=pd.DataFrame({"Дата_остановки":["2025-01-01 00:00"],"Дата_пуска":["2025-01-01 01:00"],"Причина_простоя":["test"],"extra":[17]})
  r=match_events(s,o,"1004");self.assertEqual(r.iloc[0].match_status,"matched")
  self.assertEqual(r.iloc[0]["extra"],17);self.assertEqual(r.iloc[0]["Причина_простоя"],"test")

if __name__=="__main__": unittest.main()
