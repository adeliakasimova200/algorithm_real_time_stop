"""Быстрый детектор состояния УЭЦН по трём якорным тегам."""
from __future__ import annotations
import logging
import numpy as np
import pandas as pd
from config import (TAG_FREQ,TAG_TURBINE_FREQUENCY,TAG_LOAD,WORKING_FREQ_MIN,
 ANCHOR_FREQ_THRESHOLD,ANCHOR_LOAD_THRESHOLD,MIN_ANCHOR_SIGNALS,
 ALLOW_SINGLE_ANCHOR_CLASSIFICATION,GAP_THRESHOLD_FACTOR,GAP_THRESHOLD_MIN,
 GAP_THRESHOLD_MAX,GAP_ESTIMATION_MIN_SAMPLES)
log=logging.getLogger(__name__)
ANCHORS={"frequency_out":TAG_FREQ,"frequency_turbine":TAG_TURBINE_FREQUENCY,"load":TAG_LOAD}

def _naive(s):
 p=pd.to_datetime(s,errors="coerce",format="mixed")
 if isinstance(p.dtype,pd.DatetimeTZDtype): return p.dt.tz_localize(None)
 if p.dtype==object:
  def strip(v):
   if pd.isna(v): return pd.NaT
   return v.tz_localize(None) if getattr(v,"tzinfo",None) else v
  return pd.to_datetime(p.map(strip),errors="coerce")
 return p

def _median_interval(s):
 d=s.sort_values().drop_duplicates().diff().dt.total_seconds()
 d=d[(d>0)&d.notna()]
 return float(d.median()) if len(d) else float(GAP_THRESHOLD_MIN)

def detect_stops(df,well_id=None):
 if df is None: return pd.DataFrame()
 missing={"alias","value","dt"}-set(df.columns)
 if missing: raise ValueError(f"Отсутствуют колонки: {sorted(missing)}")
 if df is None or df.empty: return pd.DataFrame()
 # Фильтруем до сортировки и преобразований: остальные 38 тегов не нужны детектору.
 d=df.loc[df.alias.isin(list(ANCHORS.values())),["dt","alias","value"]].copy()
 if d.empty: return pd.DataFrame()
 d["dt"]=_naive(d.dt); d["value"]=pd.to_numeric(d.value,errors="coerce")
 d=d.dropna(subset=["dt","value"]).sort_values("dt",kind="stable").drop_duplicates(["alias","dt"],keep="last")
 if d.empty: return pd.DataFrame()
 t=pd.DataFrame({"dt":pd.Index(d.dt.drop_duplicates()).sort_values()}).reset_index(drop=True)
 for name,alias in ANCHORS.items():
  p=d.loc[d.alias.eq(alias),["dt","value"]]
  if p.empty:
   t[name]=np.nan;t[f"{name}_available"]=False;t[f"{name}_age_sec"]=np.nan
   continue
  p=p.rename(columns={"dt":f"{name}_source_dt","value":name})
  tol=min(float(GAP_THRESHOLD_MAX),max(1.,_median_interval(p[f"{name}_source_dt"])*1.5))
  t=pd.merge_asof(t.sort_values("dt"),p.sort_values(f"{name}_source_dt"),
   left_on="dt",right_on=f"{name}_source_dt",direction="backward",tolerance=pd.Timedelta(seconds=tol))
  age=(t.dt-t[f"{name}_source_dt"]).dt.total_seconds()
  t[f"{name}_age_sec"]=age;t[f"{name}_available"]=age.notna()
  del p
 avail=[];work=[];stop=[]
 for name in ANCHORS:
  a=t[f"{name}_available"];avail.append(a.astype("int8"))
  if name=="load":
   work.append((t[name]>float(ANCHOR_LOAD_THRESHOLD))&a)
   stop.append((t[name]<=float(ANCHOR_LOAD_THRESHOLD))&a)
  else:
   work.append((t[name]>=float(WORKING_FREQ_MIN))&a)
   stop.append((t[name]<=float(ANCHOR_FREQ_THRESHOLD))&a)
 t["anchor_available_count"]=np.sum(avail,axis=0).astype("int8")
 t["working_votes"]=np.sum([x.astype("int8") for x in work],axis=0).astype("int8")
 t["stop_votes"]=np.sum([x.astype("int8") for x in stop],axis=0).astype("int8")
 votes=1 if ALLOW_SINGLE_ANCHOR_CLASSIFICATION else max(2,int(MIN_ANCHOR_SIGNALS))
 enough=t.anchor_available_count>=votes
 t["state"]="uncertain"
 t.loc[t.anchor_available_count.eq(0),"state"]="unknown"
 t.loc[enough&(t.working_votes>=votes),"state"]="working"
 t.loc[enough&(t.stop_votes>=votes),"state"]="not_working"
 t.loc[(t.anchor_available_count>0)&t.working_votes.eq(0)&t.stop_votes.eq(0),"state"]="candidate"
 diff=t.dt.diff().dt.total_seconds();positive=diff[(diff>0)&diff.notna()]
 expected=float(positive.median()) if len(positive) else float(GAP_THRESHOLD_MIN)
 gap=min(float(GAP_THRESHOLD_MAX),max(float(GAP_THRESHOLD_MIN),expected*float(GAP_THRESHOLD_FACTOR)))
 t["telemetry_gap_before"]=diff>gap;t.loc[t.telemetry_gap_before,"state"]="telemetry_gap"
 t["gap_threshold_sec"]=gap;t["well_id"]=str(well_id) if well_id is not None else None
 log.info("Скважина %s: якорная шкала %d точек; gap %.1f сек",well_id,len(t),gap)
 return t

def detect_equipment_state(df,well_id=None): return detect_stops(df,well_id)
