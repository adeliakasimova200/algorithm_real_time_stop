"""График без интерполяции; прореживание применяется только для отображения."""
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from config import OP_COL_STOP
from utils import setup_logger

def plot_signals(df,well_id="unknown",operator_events=None,stop_events=None,output_path=None,timezone_verified=None,max_points=100000):
 log=setup_logger(str(well_id),"visualizer")
 if df is None or df.empty or "dt" not in df: return None
 d=df.copy();d["dt"]=pd.to_datetime(d.dt,errors="coerce",format="mixed")
 d=d.dropna(subset=["dt"]).sort_values("dt")
 if len(d)>max_points: d=d.iloc[np.linspace(0,len(d)-1,max_points,dtype="int64")]
 panels=[(c,n) for c,n in [("frequency_out","Выходная частота"),("frequency_turbine","Частота турбины"),("load","Нагрузка")] if c in d and d[c].notna().any()]
 if not panels: log.warning("Нет сигналов для графика");return None
 fig=make_subplots(rows=len(panels),cols=1,shared_xaxes=True,subplot_titles=[n for _,n in panels])
 for i,(c,n) in enumerate(panels,1): fig.add_trace(go.Scatter(x=d.dt,y=d[c],name=n,mode="lines",connectgaps=False),row=i,col=1)
 if "state" in d:
  q=d[d.state.eq("not_working")]
  if len(q): fig.add_trace(go.Scatter(x=q.dt,y=q[panels[0][0]],name="Остановка",mode="markers",marker={"symbol":"x","size":7}),row=1,col=1)
 if operator_events is not None and not operator_events.empty and OP_COL_STOP in operator_events:
  for x in pd.to_datetime(operator_events[OP_COL_STOP],errors="coerce",format="mixed").dropna(): fig.add_vline(x=x,line_dash="dash",line_color="orange",opacity=.5)
 fig.update_layout(title=f"УЭЦН — скважина {well_id}",template="plotly_dark",height=max(500,190*len(panels)),hovermode="x unified")
 fig.update_xaxes(rangeslider_visible=True,row=len(panels),col=1)
 if output_path is not None:
  p=Path(output_path);p.parent.mkdir(parents=True,exist_ok=True);fig.write_html(str(p),include_plotlyjs="cdn");log.info("График сохранён: %s",p)
 return fig
