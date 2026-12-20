"""Предобработка телеметрии без заполнения пропусков."""
import pandas as pd
from config import TARGET_TAGS
from utils import setup_logger
REQUIRED_COLUMNS=["device_id","alias","value","dt"]

def _normalize_telemetry_datetime(s):
 p=pd.to_datetime(s,errors="coerce",format="mixed")
 if isinstance(p.dtype,pd.DatetimeTZDtype):return p.dt.tz_localize(None)
 if p.dtype==object:
  def strip(v):
   if pd.isna(v):return pd.NaT
   return v.tz_localize(None) if getattr(v,"tzinfo",None) else v
  return pd.to_datetime(p.map(strip),errors="coerce")
 return p

def preprocess_telemetry(df,well_id="unknown"):
 log=setup_logger(str(well_id),"preprocessor")
 if df is None or df.empty:return pd.DataFrame(columns=REQUIRED_COLUMNS+["is_duplicate","is_invalid_timestamp","is_missing_value","is_invalid_value"])
 missing=set(REQUIRED_COLUMNS)-set(df.columns)
 if missing:raise ValueError(f"Отсутствуют колонки: {sorted(missing)}")
 d=df.loc[df.alias.isin(TARGET_TAGS),REQUIRED_COLUMNS].copy()
 d["dt"]=_normalize_telemetry_datetime(d.dt);d["is_invalid_timestamp"]=d.dt.isna()
 original=d.value;numeric=pd.to_numeric(original,errors="coerce")
 d["is_missing_value"]=original.isna();d["is_invalid_value"]=original.notna()&numeric.isna()
 d["is_negative_value"]=numeric.lt(0)
 d["value"]=numeric.mask(d["is_negative_value"])
 d["is_duplicate"]=d.duplicated(["device_id","alias","dt"],keep=False)
 log.info("Предобработка %s: %d строк, %d тегов; отрицательных удалено %d",well_id,len(d),d.alias.nunique(),int(d.is_negative_value.sum()))
 return d

def preprocess_data(df,well_id="unknown"):return preprocess_telemetry(df,well_id)
