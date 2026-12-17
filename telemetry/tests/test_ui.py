import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6 import QtWidgets as W, QtCore as C
from studio.ui import Window
from studio.session import read_session
from studio.simulation import Simulation
from studio.model import FIELDS

def test_session_stress_and_controls(tmp_path):
    app=W.QApplication.instance() or W.QApplication([])
    w=Window()
    w.show()
    w.timer.stop()
    app.processEvents()
    w.toggle()
    path=tmp_path/"test.csv"
    w.begin_record(path)
    pump=[]
    heartbeat=C.QTimer()
    heartbeat.setInterval(0)
    heartbeat.timeout.connect(lambda:pump.append(1))
    heartbeat.start()
    sim=Simulation(99)
    w.freeze.click()
    for i in range(5000):
        w.elapsed=i+1
        frame=sim.step("Variable Load" if i<4999 else "Uncalibrated Sensor")
        w.receive(w.elapsed,frame)
        if i%100==0: app.processEvents()
    heartbeat.stop()
    assert len(pump)>=45 and w.rec.count==5000 and len(w.charts.history)==3600
    assert w.metrics["RPM"].text()=="N/A"
    w.charts.clear_view()
    assert w.rec.count==5000
    w.toggle()
    assert len(read_session(path))==5000
    w.mode.setCurrentText("Replay")
    assert w.load_csv(path)
    w.toggle()
    w.scrub(5000)
    assert 2499<=w.replay.position<=2501
    w.toggle()
    assert not w.running and not w.replay.playing
    assert "SIMULATION" in w.origin.text()
    w.resize(800,700)
    app.processEvents()
    w.close()

def test_disconnect_in_ui():
    app=W.QApplication.instance() or W.QApplication([])
    w=Window()
    w.mode.setCurrentText("Live")
    class Broken:
        def poll(self): raise OSError("cable disconnected")
        def close(self): self.closed=True
    link=Broken()
    w.conn=link
    w.running=True
    w.tick()
    assert not w.running and link.closed and "lost" in w.status.text()
    w.close()
