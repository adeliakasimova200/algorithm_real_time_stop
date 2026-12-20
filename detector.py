"""Обнаружение остановок по частоте/нагрузке с дополнительной проверкой."""
from __future__ import annotations
import logging
import numpy as np
import pandas as pd
from config import (TAG_FREQ,TAG_TURBINE_FREQUENCY,TAG_LOAD,TAG_CURRENT,TAG_CURRENT_A,
 TAG_PRESSURE,WORKING_FREQ_MIN,ANCHOR_FREQ_THRESHOLD,ANCHOR_LOAD_THRESHOLD,
 GAP_THRESHOLD_FACTOR,GAP_THRESHOLD_MIN,GAP_THRESHOLD_MAX,GAP_ESTIMATION_MIN_SAMPLES)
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

def _interval(s):
 x=s.dropna().drop_duplicates().sort_values().diff().dt.total_seconds()
 x=x[(x>0)&x.notna()]
 return float(x.median()) if len(x)>=int(GAP_ESTIMATION_MIN_SAMPLES) else float(GAP_THRESHOLD_MIN)

def detect_stops(df,well_id=None):
 if df is None or df.empty: return pd.DataFrame()
 req={"alias","value","dt"};missing=req-set(df.columns)
 if missing: raise ValueError(f"Отсутствуют колонки: {sorted(missing)}")
 d=df.loc[:,["dt","alias","value"]].copy()
 d["dt"]=_naive(d.dt);d["value"]=pd.to_numeric(d.value,errors="coerce")
 d=d.dropna(subset=["dt"]).sort_values("dt",kind="stable")
 d=d.drop_duplicates(["alias","dt"],keep="last")
 tags=list(ANCHORS.values())+[TAG_CURRENT,TAG_CURRENT_A,TAG_PRESSURE]
 d=d[d.alias.isin(tags)]
 if d.empty:return pd.DataFrame()
 t=pd.DataFrame({"dt":pd.Index(d.dt.drop_duplicates()).sort_values()}).reset_index(drop=True)
 for name,alias in {**ANCHORS,"current":TAG_CURRENT,"current_a":TAG_CURRENT_A,"pressure":TAG_PRESSURE}.items():
  p=d.loc[d.alias.eq(alias),["dt","value"]].rename(columns={"dt":f"{name}_source_dt","value":name})
  if p.empty:
   t[name]=np.nan;t[f"{name}_available"]=False;continue
  tol=min(float(GAP_THRESHOLD_MAX),max(1.,_interval(p[f"{name}_source_dt"])*1.5))
  t=pd.merge_asof(t.sort_values("dt"),p.sort_values(f"{name}_source_dt"),left_on="dt",right_on=f"{name}_source_dt",direction="backward",tolerance=pd.Timedelta(seconds=tol))
  t[f"{name}_available"]=t[f"{name}_source_dt"].notna()
  t.drop(columns=[f"{name}_source_dt"],inplace=True)
 # Средние рабочего режима считаются только при частоте >40 Гц.
 freq_cols=["frequency_out","frequency_turbine"]
 fvals=pd.concat([t[c].where(t[c]>float(WORKING_FREQ_MIN)) for c in freq_cols],axis=1)
 fmean=float(fvals.stack().mean()) if fvals.stack().size else np.nan
 lmean=float(t.loc[t[freq_cols].max(axis=1)>float(WORKING_FREQ_MIN),"load"].mean()) if "load" in t else np.nan
 cmean=float(t.loc[t[freq_cols].max(axis=1)>float(WORKING_FREQ_MIN),"current"].mean()) if t.current.notna().any() else np.nan
 if not np.isfinite(cmean) and t.current_a.notna().any():
  cmean=float(t.loc[t[freq_cols].max(axis=1)>float(WORKING_FREQ_MIN),"current_a"].mean())
 f_low=pd.concat([(t[c]<=float(ANCHOR_FREQ_THRESHOLD))&t[f"{c}_available"] for c in freq_cols],axis=1).any(axis=1)
 l_low=(t.load<=float(ANCHOR_LOAD_THRESHOLD))&t.load_available
 f_present=t[[f"{c}_available" for c in freq_cols]].any(axis=1)
 l_present=t.load_available
 both=f_present&l_present
 anchor_stop=(f_low&l_low)&both
 one_anchor=((f_low&~l_present)| (l_low&~f_present))
 # Доп. подтверждение: ток снижен относительно рабочего среднего, давление растёт.
 cur=t.current.combine_first(t.current_a)
 current_drop=cur<(0.9*cmean) if np.isfinite(cmean) and cmean>0 else pd.Series(False,index=t.index)
 pressure_rise=t.pressure.diff()>0
 extra_confirm=current_drop&pressure_rise
 confirmed=anchor_stop|(one_anchor&extra_confirm)
 t["state"]="unknown"
 t.loc[f_present|l_present,"state"]="uncertain"
 t.loc[both&~(f_low|l_low),"state"]="working"
 t.loc[one_anchor,"state"]="candidate"
 t.loc[confirmed,"state"]="not_working"
 # Одновременное отсутствие данных — отдельный пропуск, не автоматическая остановка.
 diff=t.dt.diff().dt.total_seconds();med=_interval(t.dt)
 gap=min(float(GAP_THRESHOLD_MAX),max(float(GAP_THRESHOLD_MIN),med*float(GAP_THRESHOLD_FACTOR)))
 t["telemetry_gap_before"]=diff>gap
 t.loc[t.telemetry_gap_before,"state"]="telemetry_gap"
 t["current_drop_confirm"]=current_drop;t["pressure_rise_confirm"]=pressure_rise.fillna(False)
 t["anchor_single_available"]=one_anchor
 t["frequency_working_mean"]=fmean;t["load_working_mean"]=lmean
 t["frequency_90pct"]=0.9*fmean if np.isfinite(fmean) else np.nan
 t["load_90pct"]=0.9*lmean if np.isfinite(lmean) else np.nan
 t["well_id"]=str(well_id) if well_id is not None else None
 log.info("Скважина %s: точек %d, подтверждено остановок %d",well_id,len(t),int(confirmed.sum()))
 return t

def detect_equipment_state(df,well_id=None):return detect_stops(df,well_id)
