"""Все совпадения UNITEK с каждой записью АРМИТС в пределах ±24 часов."""
import pandas as pd
from config import MATCH_WINDOW_HOURS,OP_COL_STOP
from utils import setup_logger

def _naive(s):
 p=pd.to_datetime(s,errors="coerce",format="mixed")
 if isinstance(p.dtype,pd.DatetimeTZDtype): return p.dt.tz_localize(None)
 if p.dtype==object:
  def strip(v):
   if pd.isna(v): return pd.NaT
   return v.tz_localize(None) if getattr(v,"tzinfo",None) else v
  return pd.to_datetime(p.map(strip),errors="coerce")
 return p

def match_events(unitek_stops,operator_events,well_id="unknown",timezone_verified=None):
 log=setup_logger(str(well_id),"matcher")
 if operator_events is None or operator_events.empty: return pd.DataFrame()
 if OP_COL_STOP not in operator_events: raise ValueError(f"В АРМИТС нет {OP_COL_STOP!r}")
 op=operator_events.copy().reset_index(drop=True);op["operator_row_id"]=range(len(op));op["_op_dt"]=_naive(op[OP_COL_STOP])
 if unitek_stops is None or unitek_stops.empty:
  op["match_status"]="no_unitek_stops";op["unitek_stop_start"]=pd.NaT;op["time_difference_hours"]=pd.NA
  return op.drop(columns="_op_dt")
 if "stop_start" not in unitek_stops: raise ValueError("В UNITEK нет stop_start")
 st=unitek_stops.copy().reset_index(drop=True);st["_dt"]=_naive(st.stop_start)
 st=st.dropna(subset=["_dt"]).sort_values("_dt").reset_index(drop=True)
 times=st["_dt"];window=pd.Timedelta(hours=float(MATCH_WINDOW_HOURS));rows=[]
 for _,r in op.iterrows():
  base=r.drop(labels=["_op_dt"]).to_dict()
  if pd.isna(r["_op_dt"]):
   base.update(match_status="invalid_operator_datetime",unitek_stop_start=pd.NaT,time_difference_hours=pd.NA);rows.append(base);continue
  left=times.searchsorted(r["_op_dt"]-window,"left");right=times.searchsorted(r["_op_dt"]+window,"right")
  if left==right:
   base.update(match_status="no_match",unitek_stop_start=pd.NaT,time_difference_hours=pd.NA);rows.append(base);continue
  for _,s in st.iloc[left:right].iterrows():
   item=base.copy()
   for col,val in s.items():
    if col!="_dt": item[f"unitek_{col}"]=val
   item.update(unitek_stop_start=s["_dt"],time_difference_hours=(s["_dt"]-r["_op_dt"]).total_seconds()/3600,match_status="matched")
   rows.append(item)
 out=pd.DataFrame(rows)
 log.info("АРМИТС %d, строк результата %d, совпадений %d",len(op),len(out),int(out.match_status.eq("matched").sum()))
 return out

def match_stops_with_operator(unitek_stops,operator_events,well_id="unknown",timezone_verified=None):
 return match_events(unitek_stops,operator_events,well_id,timezone_verified)
