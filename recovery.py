"""Группировка коротких периодов работы между остановками."""
import numpy as np
import pandas as pd
from config import MERGE_LONG_FACTOR,MERGE_LONG_MIN
from utils import setup_logger

def analyze_recovery(df,well_id="unknown"):
 log=setup_logger(str(well_id),"recovery")
 if df is None or df.empty: return pd.DataFrame()
 req={"stop_start","stop_end"};missing=req-set(df.columns)
 if missing: raise ValueError(f"Отсутствуют столбцы: {sorted(missing)}")
 s=df.copy()
 for c in ("stop_start","stop_end"): s[c]=pd.to_datetime(s[c],errors="coerce",format="mixed")
 bad=s.stop_start.isna()|s.stop_end.isna()|(s.stop_end<s.stop_start)
 if bad.any(): raise ValueError(f"Некорректных интервалов: {int(bad.sum())}")
 s=s.sort_values("stop_start",kind="stable").reset_index(drop=True)
 if len(s)==1:
  s["working_interval_min"]=np.nan;s["recovery_group_id"]=1
  s["recovery_threshold_min"]=np.nan;s["is_recovery_attempt"]=False;return s
 gaps=(s.stop_start.iloc[1:].reset_index(drop=True)-s.stop_end.iloc[:-1].reset_index(drop=True)).dt.total_seconds()/60
 valid=gaps[gaps>=0];median=float(valid.median()) if len(valid) else np.nan
 threshold=max(float(MERGE_LONG_MIN),median*float(MERGE_LONG_FACTOR)) if np.isfinite(median) else np.nan
 ids=[1];current=1
 for gap in gaps.to_numpy():
  if not(np.isfinite(threshold) and 0<=gap<=threshold): current+=1
  ids.append(current)
 s["working_interval_min"]=np.r_[np.nan,gaps.to_numpy()]
 s["recovery_group_id"]=ids;s["recovery_threshold_min"]=threshold
 s["is_recovery_attempt"]=s.groupby("recovery_group_id").recovery_group_id.transform("size").gt(1)
 log.info("Скважина %s: %d остановок, %d групп",well_id,len(s),s.recovery_group_id.nunique())
 return s
