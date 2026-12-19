"""Извлечение только подтверждённых нерабочих интервалов."""
import pandas as pd

def extract_stop_events(timeline,well_id=None,min_event_points=1):
 missing={"dt","state"}-set(timeline.columns)
 if missing: raise ValueError(f"Отсутствуют колонки: {sorted(missing)}")
 if timeline is None or timeline.empty: return pd.DataFrame()
 d=timeline.copy();d["dt"]=pd.to_datetime(d.dt,errors="coerce",format="mixed")
 d=d.dropna(subset=["dt"]).sort_values("dt",kind="stable").reset_index(drop=True)
 stop=d.state.eq("not_working");d["_group"]=(stop&~stop.shift(fill_value=False)).cumsum()
 out=[]
 for _,g in d.loc[stop].groupby("_group",sort=False):
  if len(g)<int(min_event_points): continue
  a,b=g.index[0],g.index[-1];prev=d.iloc[:a];nxt=d.iloc[b+1:]
  lw=prev.loc[prev.state.eq("working"),"dt"];fw=nxt.loc[nxt.state.eq("working"),"dt"]
  start,end=g.dt.iloc[0],g.dt.iloc[-1]
  out.append({"well_id":str(well_id) if well_id is not None else g.get("well_id",pd.Series([None])).iloc[0],
   "stop_start":start,"stop_end":end,"last_confirmed_working":lw.iloc[-1] if len(lw) else pd.NaT,
   "first_confirmed_working_after":fw.iloc[0] if len(fw) else pd.NaT,
   "duration_observed_sec":(end-start).total_seconds(),"observation_count":len(g),
   "event_status":"detected","time_boundary_status":"observed_not_exact_physical_transition"})
 return pd.DataFrame(out)

def extract_events(timeline,well_id=None): return extract_stop_events(timeline,well_id)
