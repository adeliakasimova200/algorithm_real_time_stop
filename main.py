"""Главный конвейер для тестовой скважины 1004."""
import logging,gc
from config import DETECTED_STOPS_DIR,LOGS_DIR,RESULTS_DIR,SIGNAL_QUALITY_DIR
from data_loader import load_telemetry,load_operator_data,save_results
from preprocessor import preprocess_telemetry
from signal_quality import analyze_signal_quality
from detector import detect_stops
from stop_extractor import extract_events
from recovery import analyze_recovery
from matcher import match_events
from visualizer import plot_signals
from utils import setup_logger,ensure_dir
TEST_WELL_ID="1004"

def _save(df,well,folder,name,log):
 if df is None or df.empty: return
 p=save_results(df,well,ensure_dir(folder),name);log.info("%s: %s (%d строк)",name,p,len(df))

def process_well(well_id=TEST_WELL_ID):
 log=setup_logger(str(well_id),"main")
 result={"well_id":str(well_id),"status":"started","telemetry_rows":0,"timeline_rows":0,"stop_events":0,"operator_rows":0,"match_rows":0,"error":None}
 try:
  telemetry=load_telemetry(str(well_id));result["telemetry_rows"]=len(telemetry)
  if telemetry.empty: result["status"]="no_telemetry";return result
  operator=load_operator_data(str(well_id));result["operator_rows"]=len(operator)
  prepared=preprocess_telemetry(telemetry,str(well_id))
  quality=analyze_signal_quality(prepared,str(well_id));_save(quality,well_id,SIGNAL_QUALITY_DIR,"quality",log)
  del telemetry,quality;gc.collect()
  timeline=detect_stops(prepared,str(well_id));result["timeline_rows"]=len(timeline)
  if timeline.empty: result["status"]="no_anchor_data";return result
  td=ensure_dir(RESULTS_DIR/"detection_timeline");timeline.to_parquet(td/f"{well_id}_timeline.parquet",index=False)
  events=extract_events(timeline,str(well_id));result["stop_events"]=len(events)
  _save(events,well_id,DETECTED_STOPS_DIR,"stops",log)
  recovery=analyze_recovery(events,str(well_id));_save(recovery,well_id,RESULTS_DIR/"recovery","recovery",log)
  matched=match_events(recovery,operator,str(well_id));result["match_rows"]=len(matched)
  _save(matched,well_id,RESULTS_DIR/"matched_events","matched",log)
  plot_signals(timeline,str(well_id),operator_events=operator,stop_events=recovery,
   output_path=ensure_dir(RESULTS_DIR/"plots")/f"{well_id}_signals.html")
  result["status"]="success";log.info("Скважина %s обработана",well_id);return result
 except Exception as e:
  log.exception("Ошибка обработки %s: %s",well_id,e);result["status"]="error";result["error"]=str(e);return result
 finally: gc.collect()

def main():
 for p in (LOGS_DIR,DETECTED_STOPS_DIR,RESULTS_DIR): ensure_dir(p)
 logging.basicConfig(level=logging.INFO);print(process_well(TEST_WELL_ID))
if __name__=="__main__": main()
