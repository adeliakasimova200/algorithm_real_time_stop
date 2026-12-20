"""Объединение попыток восстановления и фильтрация коротких остановок."""
import numpy as np
import pandas as pd
from config import MERGE_LONG_FACTOR
from utils import setup_logger

def analyze_recovery(df,well_id="unknown"):
 log=setup_logger(str(well_id),"recovery")
 if df is None or df.empty:return pd.DataFrame()
 missing={"stop_start","stop_end"}-set(df.columns)
 if missing:raise ValueError(f"Отсутствуют столбцы: {sorted(missing)}")
 s=df.copy()
 for c in ("stop_start","stop_end"):s[c]=pd.to_datetime(s[c],errors="coerce",format="mixed")
 bad=s.stop_start.isna()|s.stop_end.isna()|(s.stop_end<s.stop_start)
 if bad.any():raise ValueError(f"Некорректных интервалов: {int(bad.sum())}")
 s=s.sort_values("stop_start",kind="stable").reset_index(drop=True)
 if len(s)>1:
  gaps=(s.stop_start.iloc[1:].reset_index(drop=True)-s.stop_end.iloc[:-1].reset_index(drop=True)).dt.total_seconds()/60
  valid=gaps[gaps>=0];med=float(valid.median()) if len(valid) else np.nan
  threshold=med*float(MERGE_LONG_FACTOR) if np.isfinite(med) else np.nan
 else:
  gaps=pd.Series(dtype=float);med=np.nan;threshold=np.nan
 groups=[];gid=0
 for i in range(len(s)):
  if i==0 or not(np.isfinite(threshold) and 0<=float(gaps.iloc[i-1])<threshold):gid+=1
  groups.append(gid)
 s["working_interval_min"]=np.r_[np.nan,gaps.to_numpy()] if len(s)>1 else [np.nan]
 s["recovery_group_id"]=groups
 s["recovery_threshold_min"]=threshold
 s["is_recovery_attempt"]=s.groupby("recovery_group_id").recovery_group_id.transform("size").gt(1)
 # Объединяем цепочки остановок в единое событие; исходные интервалы/попытки сохраняются полями.
 merged=[]
 for group_id,g in s.groupby("recovery_group_id",sort=False):
  row=g.iloc[0].copy();row["stop_start"]=g.stop_start.min();row["stop_end"]=g.stop_end.max()
  row["attempts"]=len(g);row["recovered_normal"]=False
  row["source_stop_starts"]=";".join(x.isoformat() for x in g.stop_start)
  row["source_stop_ends"]=";".join(x.isoformat() for x in g.stop_end)
  merged.append(row)
 out=pd.DataFrame(merged).reset_index(drop=True)
 durations=(out.stop_end-out.stop_start).dt.total_seconds()/60
 median_duration=float(durations.median()) if len(durations) else 0.
 minimum=max(1.,min(15.,0.3*median_duration))
 out["duration_min"]=durations
 out["short_stop_threshold_min"]=minimum
 out=out.loc[durations>=minimum].reset_index(drop=True)
 log.info("Скважина %s: после склейки %d, порог короткой остановки %.2f мин, осталось %d",well_id,len(merged),minimum,len(out))
 return out
