import json
from pathlib import Path
import numpy as np
import pandas as pd
from .motor import MOTOR_FIELDS
from .session import META

def read_motor(path):
    df=pd.read_csv(path, dtype={"source":"string"})
    if not set(META+MOTOR_FIELDS).issubset(df.columns):
        raise ValueError("Select a Motor Control CSV")
    side=Path(path).with_suffix(".csv.json")
    info=json.loads(side.read_text(encoding="utf-8")) if side.exists() else {}
    if not isinstance(info,dict): raise ValueError("Invalid metadata")
    for k in ("timestamp_utc","started_utc"): df[k]=pd.to_datetime(df[k],format="mixed",utc=True)
    for k in MOTOR_FIELDS+["elapsed_s"]:
        df[k]=pd.to_numeric(df[k],errors="raise")
        if np.isinf(df[k]).any(): raise ValueError("Infinite value in "+k)
    if df[META+["channel","state","ARR","CCR","target","output","tick_ms"]].isna().any().any():
        raise ValueError("Missing required data")
    if any(df[k].nunique()>1 for k in ("session","source","started_utc")):
        raise ValueError("Mixed sessions")
    if not df.channel.isin(range(1,7)).all() or not df.state.isin(range(6)).all():
        raise ValueError("Invalid motor channel/state")
    if not df.elapsed_s.is_monotonic_increasing or (df.elapsed_s<0).any(): raise ValueError("Invalid timeline")
    source=df.source.iloc[0] if len(df) else info.get("source")
    if source not in ("LIVE","SIMULATION"): raise ValueError("Missing data source")
    df.attrs["source"]=source
    duration=float(df.elapsed_s.iloc[-1]) if len(df) else 0.
    if info.get("frames")==len(df) and info.get("source")==source:
        duration=max(duration,float(info["duration_s"]))
    if not np.isfinite(duration): raise ValueError("Invalid duration")
    df.attrs["duration_s"]=duration
    return df
