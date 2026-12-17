"""Offline calculations; units for the synthetic controller are model units."""
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
import pandas as pd
from .motor import MOTOR_FIELDS,MotorSimulation
from .session import Recorder,read_session
from .motor_session import read_motor

def load(path):
    header=pd.read_csv(path,nrows=0)
    table=read_motor(path) if "channel" in header else read_session(path)
    # Equal reception times for six separate channels are normal.
    return table.drop_duplicates().sort_values("elapsed_s",kind="stable").reset_index(drop=True)

def demo(path):
    start=datetime(2026,1,1,tzinfo=timezone.utc)
    sim=MotorSimulation(seed=42,start=start)
    recorder=Recorder(path,"SIMULATION",start,MOTOR_FIELDS)
    try:
        for _ in range(480):
            for frame in sim.step(): recorder.append(frame,frame.values["tick_ms"]/1000)
    finally:
        recorder.close()

def response(t,y,baseline,target,hold=.25):
    """Step at t[0]. Linear-interpolated first crossings, 2% sustained settling."""
    t=np.asarray(t,dtype=float)
    y=np.asarray(y,dtype=float)
    result=dict(rise_s=np.nan,settling_s=np.nan,overshoot_pct=np.nan,steady_error=np.nan)
    if (len(t)<2 or len(t)!=len(y) or not np.isfinite(y).all() or not np.isfinite(t).all()
            or np.any(np.diff(t)<=0) or not np.isfinite(baseline+target) or target==baseline):
        return result
    t=t-t[0]
    z=(y-baseline)/(target-baseline)
    def crossing(level):
        ids=np.flatnonzero(z>=level)
        if not len(ids): return np.nan
        i=ids[0]
        return t[i] if not i else np.interp(level,z[i-1:i+1],t[i-1:i+1])
    result["rise_s"]=crossing(.9)-crossing(.1)
    result["overshoot_pct"]=max(0.,float(z.max()-1))*100
    outside=np.flatnonzero(np.abs(z-1)>.02)
    i=outside[-1]+1 if len(outside) else 0
    if i<len(t) and t[-1]-t[i]>=hold: result["settling_s"]=t[i]
    result["steady_error"]=target-y[t>=.9*t[-1]].mean()
    return result

def motor_summary(df):
    result=[]
    for ch,group in df.groupby("channel"):
        step=group[(group.elapsed_s>=1)&(group.elapsed_s<8)]
        prior=group[group.elapsed_s<1]
        if step.empty or prior.empty: continue
        result.append(dict(channel=ch,**response(step.elapsed_s,step.feedback,prior.feedback.iloc[-1],step.target.iloc[0])))
    return pd.DataFrame(result)

def disturbance(df):
    rows=[]
    for ch,g in df.groupby("channel"):
        pre=g[g.elapsed_s.between(7,7.95)]
        loaded=g[(g.elapsed_s>=8)&(g.elapsed_s<12)]
        if not pre.empty and not loaded.empty:
            rows.append(dict(channel=ch,baseline=pre.feedback.mean(),minimum=loaded.feedback.min(),
                             sag=pre.feedback.mean()-loaded.feedback.min(),end_error=loaded.error.iloc[-1]))
    return pd.DataFrame(rows)
