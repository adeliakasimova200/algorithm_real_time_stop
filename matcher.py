"""Сопоставление без искусственного выбора: неоднозначность сохраняется."""
import pandas as pd
from config import MATCH_WINDOW_HOURS,OP_COL_STOP
from utils import setup_logger

def _naive(s):
 p=pd.to_datetime(s,errors="coerce",format="mixed")
 if isinstance(p.dtype,pd.DatetimeTZDtype):return p.dt.tz_localize(None)
 if p.dtype==object:
  def strip(v):
   if pd.isna(v):return pd.NaT
   return v.tz_localize(None) if getattr(v,"tzinfo",None) else v
  return pd.to_datetime(p.map(strip),errors="coerce")
 return p

def match_events(unitek_stops,operator_events,well_id="unknown",timezone_verified=None):
 log=setup_logger(str(well_id),"matcher")
 if operator_events is None or operator_events.empty:return pd.DataFrame()
 if OP_COL_STOP not in operator_events:raise ValueError(f"В АРМИТС нет {OP_COL_STOP!r}")
 op=operator_events.copy().reset_index(drop=True)
 op["op_id"]=range(1,len(op)+1);op["operator_start"]=_naive(op[OP_COL_STOP])
 if "Дата_пуска" in op:op["operator_end"]=_naive(op["Дата_пуска"])
 op["op_type"]=op.get("Причина_простоя",op.get("Группа_простоя",pd.Series(pd.NA,index=op.index)))
 if unitek_stops is None or unitek_stops.empty:
  op["ambiguous"]=True;op["reason"]="no_unitek_candidate";op["window_start"]=op.operator_start-pd.Timedelta(hours=MATCH_WINDOW_HOURS);op["window_end"]=op.operator_start+pd.Timedelta(hours=MATCH_WINDOW_HOURS)
  return op
 st=unitek_stops.copy().reset_index(drop=True)
 if "stop_start" not in st:raise ValueError("В UNITEK нет stop_start")
 st["_dt"]=_naive(st.stop_start);st=st.dropna(subset=["_dt"]).sort_values("_dt").reset_index(drop=True)
 times=st._dt;window=pd.Timedelta(hours=float(MATCH_WINDOW_HOURS));rows=[]
 for _,r in op.iterrows():
  base=r.to_dict();dt=r.operator_start
  base["window_start"]=dt-window if pd.notna(dt) else pd.NaT;base["window_end"]=dt+window if pd.notna(dt) else pd.NaT
  if pd.isna(dt):
   base.update(ambiguous=True,reason="invalid_operator_datetime",match_status="ambiguous");rows.append(base);continue
  left=times.searchsorted(dt-window,"left");right=times.searchsorted(dt+window,"right");n=right-left
  if n==0:
   base.update(ambiguous=True,reason="no_candidate_within_24h",match_status="ambiguous");rows.append(base);continue
  for _,s in st.iloc[left:right].iterrows():
   item=base.copy()
   for col,val in s.items():
    if col!="_dt":item[f"unitek_{col}"]=val
   item.update(real_start=s.stop_start,real_end=s.get("stop_end",pd.NaT),
    diff_hours=(s._dt-dt).total_seconds()/3600,
    duration_min=s.get("duration_min",(pd.to_datetime(s.get("stop_end"))-pd.to_datetime(s.stop_start)).total_seconds()/60 if pd.notna(s.get("stop_end")) else pd.NA),
    attempts=s.get("attempts",1),recovered_normal=s.get("recovered_normal",False),
    ambiguous=n!=1,reason=("multiple_candidates" if n>1 else "unique_candidate"),
    match_status=("ambiguous" if n!=1 else "matched"))
   rows.append(item)
 out=pd.DataFrame(rows)
 log.info("АРМИТС %d, строк результата %d, неоднозначных %d",len(op),len(out),int(out.ambiguous.sum()))
 return out

def match_stops_with_operator(unitek_stops,operator_events,well_id="unknown",timezone_verified=None):
 return match_events(unitek_stops,operator_events,well_id,timezone_verified)
