from datetime import datetime, timezone
import pandas as pd
import pytest
from studio.model import Frame
from studio.parser import parse, LineReader
from studio.simulation import Simulation, SCENARIOS
from studio.session import Recorder, read_session
from studio.replay import Replay

M6 = ("RPM=N/A TIM3_ARR=999 Pulse=500 delayPC13=0 param_TEST=0 Peak=N/A Avg=N/A "
      "Hz=100.0 Edges=100 Signal=PULSES DutyPct=50.0 Enc=0 dt_ms=1000 max_dt_ms=1000 PPR=0")
START = datetime(2026,1,1,tzinfo=timezone.utc)

def test_protocol():
    v=parse(M6 + " future=on")
    assert len(v)==15 and v["RPM"] is None and v["Hz"]==100 and v["PPR"]==0

@pytest.mark.parametrize("line",[M6[:-6], M6+" Enc=1", M6.replace("100.0","nan"),
    M6.replace("Pulse=500","Pulse=65536"), M6.replace("N/A","-1",1),
    M6.replace("RPM=N/A","RPM=1"), M6.replace("PULSES","FAULT"), "set> rpm_arr_tim3=4000"])
def test_damage(line):
    with pytest.raises(ValueError): parse(line)

def test_boundaries():
    line=M6.replace("PPR=0","PPR=1").replace("RPM=N/A","RPM=3932100000").replace("Pulse=500","Pulse=65535")
    assert parse(line)["RPM"]==3932100000
    assert parse(M6.replace("Hz=100.0","Hz=N/A").replace("DutyPct=50.0","DutyPct=N/A"))["Hz"] is None

def test_wire_chunks():
    reader=LineReader()
    assert not list(reader.feed(M6[:31].encode()))
    assert len(list(reader.feed((M6[31:]+"\r\n").encode())))==1
    assert not list(reader.feed(b"x"*20000))
    assert len(reader.pending)<=512
    assert len(list(reader.feed(b"\n\xff\n"+M6.encode()+b"\r\n")))==1 and reader.rejected==2

@pytest.mark.parametrize("scenario", SCENARIOS)
def test_simulation(scenario):
    a,b=Simulation(42,START),Simulation(42,START)
    frames=[a.step(scenario) for _ in range(25)]
    assert frames==[b.step(scenario) for _ in range(25)]
    if scenario=="Signal Loss":
        assert all(f is None for f in frames)
        return
    assert all(f.source=="SIMULATION" for f in frames)
    x,y=frames[0].values,frames[-1].values
    if scenario=="Idle": assert y["Signal"]=="NO_PULSES" and y["RPM"]==0
    if scenario=="Uncalibrated Sensor": assert y["RPM"] is y["Avg"] is y["Peak"] is None and y["Hz"]>0
    if scenario=="Acceleration": assert x["RPM"]<y["RPM"]
    if scenario=="Deceleration": assert x["RPM"]>y["RPM"]

def test_csv_replay(tmp_path):
    path=tmp_path/"session.csv"
    r=Recorder(path,"SIMULATION",START)
    s=Simulation(3,START)
    for t in (1,2,8):
        r.append(s.step("Uncalibrated Sensor"),t)
    with pytest.raises(ValueError): r.append(Frame(START,"LIVE",parse(M6)),9)
    r.close()
    with pytest.raises(FileExistsError): Recorder(path,"SIMULATION")
    df=read_session(path)
    assert df.RPM.isna().all() and len(df)==3 and df.Hz.notna().all()
    p=Replay(df)
    assert p.seek(0) is None and not p.advance(1)
    p.playing=True
    assert len(p.advance(2))==2
    p.playing=False
    assert not p.advance(3) and p.position==2
    assert p.seek(5).source=="SIMULATION"
    p.playing=True
    assert len(p.advance(4))==1 and not p.playing
    bad=pd.read_csv(path)
    bad.loc[1,"elapsed_s"]=-1
    bad.to_csv(path,index=False)
    with pytest.raises(ValueError): read_session(path)

def test_loss_and_nonblocking(monkeypatch):
    from studio import connection
    class Port:
        def __init__(self, **kw):
            assert kw["timeout"]==0 and kw["baudrate"]==115200
            self.in_waiting=10000
        def open(self): pass
        def read(self,n):
            assert n==8192
            raise OSError("unplugged")
        def close(self): self.closed=True
    monkeypatch.setattr(connection.serial,"Serial",Port)
    c=connection.Connection("TEST")
    with pytest.raises(OSError): c.poll()
    c.close()
    assert c.port.closed and not c.port.rts and not c.port.dtr

def test_replay_complete_signal_loss(tmp_path):
    path=tmp_path/"quiet.csv"
    Recorder(path,"SIMULATION",START).close(12)
    replay=Replay(read_session(path))
    replay.playing=True
    assert replay.seek(5) is None and replay.advance(3)==[] and replay.playing
    assert replay.advance(5)==[] and not replay.playing and replay.position==12

def test_replay_trailing_gap(tmp_path):
    path=tmp_path/"gap.csv"
    recorder=Recorder(path,"LIVE",START)
    recorder.append(Frame(START,"LIVE",parse(M6)),1)
    recorder.close(10)
    replay=Replay(read_session(path))
    replay.playing=True
    assert len(replay.advance(2))==1 and replay.playing
    assert not replay.advance(8) and not replay.playing
