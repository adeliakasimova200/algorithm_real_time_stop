"""Извлечение остановок, сохранение неопределённых границ и расширение до 90%."""
import pandas as pd

def extract_stop_events(timeline,well_id=None,min_event_points=1):
 if timeline is None or timeline.empty:return pd.DataFrame()
 missing={"dt","state"}-set(timeline.columns)
 if missing:raise ValueError(f"Отсутствуют колонки: {sorted(missing)}")
 d=timeline.copy();d["dt"]=pd.to_datetime(d.dt,errors="coerce",format="mixed")
 d=d.dropna(subset=["dt"]).sort_values("dt",kind="stable").reset_index(drop=True)
 stop=d.state.eq("not_working")
 d["_group"]=(stop&~stop.shift(fill_value=False)).cumsum()
 out=[]
 for _,g in d.loc[stop].groupby("_group",sort=False):
  if len(g)<int(min_event_points):continue
  a,b=int(g.index[0]),int(g.index[-1]);start,end=g.dt.iloc[0],g.dt.iloc[-1]
  # Расширение к границе рабочего режима: хотя бы один якорь достигает 90% среднего.
  left=d.iloc[:a];right=d.iloc[b+1:]
  def recovered(x):
   tests=[]
   if "frequency_out" in x and x.frequency_out.notna().any():tests.append(x.frequency_out>=x.frequency_90pct)
   if "frequency_turbine" in x and x.frequency_turbine.notna().any():tests.append(x.frequency_turbine>=x.frequency_90pct)
   if "load" in x and x.load.notna().any():tests.append(x.load>=x.load_90pct)
   if not tests:return pd.Series(False,index=x.index)
   z=pd.concat(tests,axis=1).any(axis=1)
   return z
  lrec=recovered(left);rrec=recovered(right)
  if lrec.any():start=left.loc[lrec,"dt"].iloc[-1]
  if rrec.any():end=right.loc[rrec,"dt"].iloc[0]
  prev=d.iloc[:a];nxt=d.iloc[b+1:]
  lw=prev.loc[prev.state.eq("working"),"dt"];fw=nxt.loc[nxt.state.eq("working"),"dt"]
  out.append({"well_id":str(well_id) if well_id is not None else g.get("well_id",pd.Series([None])).iloc[0],
   "stop_start":start,"stop_end":end,"last_confirmed_working":lw.iloc[-1] if len(lw) else pd.NaT,
   "first_confirmed_working_after":fw.iloc[0] if len(fw) else pd.NaT,
   "duration_observed_sec":max(0.,(end-start).total_seconds()),"observation_count":len(g),
   "event_status":"detected","time_boundary_status":"expanded_to_90pct_threshold"})
 return pd.DataFrame(out)

def extract_events(timeline,well_id=None):return extract_stop_events(timeline,well_id)
