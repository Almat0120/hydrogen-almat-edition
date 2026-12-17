import binascii
import numpy as np
import pytest
from studio.motor import MotorSimulation, parse_motor, MOTOR_FIELDS
from studio.motor_session import read_motor
from studio.replay import Replay
from studio.session import Recorder
from studio.analysis import demo,load,response,motor_summary,disturbance

def packet(payload):
    return f"${payload}*{binascii.crc_hqx(payload.encode(),65535):04X}"
BASE="100,2,1,2,3,1,1,999,500,10000,500,999,999,0,0,0"
def test_motor_wire():
    body="MC2,"+BASE+",95,3,14,15,0,0,0,0,1,-128,0,200"
    data=parse_motor(packet(body))
    assert data["ADC4"]==14 and data["ADC5"]==15 and data["ADC6"] is None
    assert data["X"]==-128 and data["PSC"]==95 and data["feedback"] is None
    with pytest.raises(ValueError): parse_motor(packet(body).replace("10000","10001"))
    with pytest.raises(ValueError): parse_motor(packet(body+",3"))
    assert parse_motor(packet("MC1,"+BASE))["PSC"] is None

def test_motor_analysis_replay(tmp_path):
    path=tmp_path/"sample.csv";demo(path)
    df=load(path)
    assert len(df)==2880 and df.channel.nunique()==6 and set(df.source)=={"SIMULATION"}
    assert df[df.state==4].feedback.isna().all()
    assert (df[df.state==5].CCR==0).all() and (df.state==5).any()
    stats=motor_summary(df)
    assert stats.settling_s.notna().all() and stats.rise_s.gt(0).all()
    assert disturbance(df).iloc[0].sag>5
    r=Replay(df,MOTOR_FIELDS);r.seek(9);r.playing=True
    assert r.advance(.05) and r.position==9.05
    assert np.isnan(response([0,1],[0,np.nan],0,1)["rise_s"])
    assert response([0,1,2,3],[1,.4,0,0],1,0)["settling_s"]==2

def test_motor_ui(tmp_path):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from studio.__main__ import Studio
    app=QApplication.instance() or QApplication([])
    w=Studio();w.show();w.setCurrentIndex(1)
    m=w.motor;m.toggle()
    for _ in range(40):
        m.clock-=.05;m.tick();app.processEvents()
    m.draw()
    assert len(m.latest)==6 and m.table.item(5,0).text()=="6"
    assert m.latest[0]["target"]==350
    path=tmp_path/"motor.csv";demo(path)
    m.mode.setCurrentText("Replay");assert m.load_path(path)
    m.seek(6000);m.draw()
    assert len(m.latest)==6 and "SIMULATION" in m.source.text()
    w.close()
