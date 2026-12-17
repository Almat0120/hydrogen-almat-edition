from collections import deque
from datetime import datetime,timezone
from pathlib import Path
from time import monotonic
import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore as C, QtWidgets as W
from .connection import Connection,ports
from .model import Frame
from .motor import MOTOR_FIELDS,STATES,SENSORS,MotorSimulation,parse_motor
from .motor_session import read_motor
from .session import Recorder
from .replay import Replay
from .ui import STYLE,label,combo,button,duration

def display(v):
    return "N/A" if v is None else f"{v:.3f}".rstrip("0").rstrip(".") if isinstance(v,float) else str(v)

class MotorWindow(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet(STYLE)
        self.conn=self.rec=self.replay=None
        self.running=False
        self.elapsed=self.credit=self.rec_start=0.
        self.clock=monotonic()
        self.hist=[deque(maxlen=1800) for _ in range(6)]
        self.latest={}
        self.dirty=True
        self.last_wall=None
        self.last_time=None
        root=W.QVBoxLayout(self)
        title=W.QHBoxLayout()
        title.addWidget(label("Motor Control  /  M1–M6","brand"))
        title.addStretch()
        self.source=label("SIMULATION","tag")
        title.addWidget(self.source)
        root.addLayout(title)
        row=W.QHBoxLayout()
        self.mode=combo(["Simulation","Live","Replay"])
        self.ports=combo([])
        self.refresh=button("Refresh ports",self.scan)
        self.open=button("Open CSV…",self.load)
        self.speed=combo(["0.5×","1×","2×","4×","8×"])
        self.speed.setCurrentIndex(1)
        self.play=button("Start",self.toggle)
        self.rec_button=button("Record CSV…",self.record)
        for w in (self.mode,self.ports,self.refresh,self.open,self.speed,self.play,self.rec_button): row.addWidget(w)
        row.addStretch()
        root.addLayout(row)
        self.slider=W.QSlider(C.Qt.Orientation.Horizontal)
        self.slider.setRange(0,10000)
        self.slider.sliderMoved.connect(self.seek)
        root.addWidget(self.slider)
        self.cols=["channel","state","target","output","feedback","error","ARR","CCR","PSC","freq_dHz","duty_permille","flags"]
        self.table=W.QTableWidget(6,len(self.cols))
        self.table.setHorizontalHeaderLabels(["Motor","State","Target","Output","Feedback","Error","ARR","CCR","PSC","Hz","Duty %","Flags"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(W.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(W.QHeaderView.ResizeMode.Stretch)
        self.table.setFixedHeight(220)
        root.addWidget(self.table)
        row=W.QHBoxLayout()
        row.addWidget(label("Channel comparison","section"))
        row.addStretch()
        self.field=combo(["feedback","target","error","output","freq_dHz","duty_permille"])
        self.field.setToolTip("freq_dHz in tenths of Hz; duty_permille in per mille")
        self.field.currentIndexChanged.connect(self.redraw)
        self.channel=combo([f"M{i}" for i in range(1,7)])
        self.channel.currentIndexChanged.connect(self.redraw)
        row.addWidget(self.field);row.addWidget(self.channel)
        root.addLayout(row)
        self.plot=pg.PlotWidget(background="#14191d")
        self.plot.addLegend()
        self.plot.showGrid(x=True,y=True,alpha=.15)
        self.plot.setLabel("bottom","Session time",units="s")
        colors=["#ff525a","#60dcab","#73cdff","#f6bf59","#aba3ff","#eeeef0"]
        self.curves=[self.plot.plot(name=f"M{i+1}",pen=pg.mkPen(c,width=2),connect="finite") for i,c in enumerate(colors)]
        self.detail=label("", "muted");self.detail.setWordWrap(True)
        root.addWidget(self.plot,1);root.addWidget(self.detail)
        self.status=label();self.info=label("","muted")
        root.addWidget(self.status);root.addWidget(self.info)
        root.addWidget(label("HydroGen Almat Edition | STM32 Embedded Telemetry","muted"))
        self.mode.currentIndexChanged.connect(self.change)
        self.change()
        self.timer=C.QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(50)
        self.last_draw=0.

    def reset_view(self):
        self.latest.clear()
        for h in self.hist: h.clear()
        self.table.clearContents()
        self.detail.clear()
        self.last_wall=None
        self.last_time=None
        self.redraw()

    def redraw(self,*args):
        self.dirty=True

    def change(self,*args):
        self.stop();self.replay=None
        self.elapsed=self.credit=0.
        self.reset_view()
        m=self.mode.currentText()
        self.ports.setVisible(m=="Live");self.refresh.setVisible(m=="Live")
        self.open.setVisible(m=="Replay");self.slider.setVisible(m=="Replay");self.slider.setEnabled(False)
        self.rec_button.setEnabled(m!="Replay");self.speed.setVisible(m!="Live")
        self.source.setText(m.upper());self.status.setText("Ready");self.info.clear()
        if m=="Live": self.scan()

    def scan(self):
        self.ports.clear()
        try: self.ports.addItems(ports())
        except OSError as e: self.status.setText(str(e))

    def stop_record(self):
        if self.rec:
            r,self.rec=self.rec,None
            try:
                r.close(self.elapsed-self.rec_start)
                self.info.setText(f"Saved {r.count} channel rows · {r.path.name}")
            except OSError as e: self.info.setText(str(e))
        self.rec_button.setText("Record CSV…")

    def stop(self):
        self.stop_record()
        if self.conn:
            try: self.conn.close()
            except OSError: pass
            self.conn=None
        if self.replay: self.replay.playing=False
        self.running=False
        self.play.setText("Play" if self.mode.currentText()=="Replay" else "Start")

    def toggle(self):
        if self.running:
            self.stop();self.status.setText("Paused / stopped");return
        m=self.mode.currentText()
        if m=="Replay":
            if self.replay is None and not self.load(): return
            if self.replay.position>=self.replay.duration:
                self.seek(0);self.replay.index=0
            self.replay.playing=True
        else:
            if m=="Live":
                if not self.ports.currentText(): self.status.setText("Select a port");return
                try: self.conn=Connection(self.ports.currentText(),parse_motor)
                except OSError as e: self.status.setText(str(e));return
            else: self.sim=MotorSimulation()
            self.elapsed=self.credit=0.;self.reset_view()
        self.running=True;self.clock=monotonic()
        self.play.setText("Pause" if m=="Replay" else "Stop")

    def load(self):
        path,_=W.QFileDialog.getOpenFileName(self,"Motor session","","CSV (*.csv)")
        return bool(path) and self.load_path(path)

    def load_path(self,path):
        try: replay=Replay(read_motor(path),MOTOR_FIELDS)
        except (OSError,ValueError,KeyError,TypeError) as e: self.status.setText(str(e));return False
        self.stop();self.replay=replay
        self.source.setText("REPLAY  /  "+replay.table.attrs["source"])
        self.slider.setEnabled(True);self.slider.setValue(0);self.seek(0)
        self.status.setText(Path(path).name)
        return True

    def seek(self,val):
        if not self.replay: return
        self.replay.seek(self.replay.duration*val/10000)
        self.elapsed=self.replay.position
        self.reset_view()
        # Restore the latest available row for each motor before this instant.
        rows=self.replay.table.iloc[:self.replay.index].groupby("channel").tail(1)
        for i in rows.index: self.receive(self.replay.times[i],self.replay.frame(i))
        self.clock=monotonic()

    def record(self):
        if self.rec: self.stop_record();return
        if not self.running: self.info.setText("Start a source first");return
        path,_=W.QFileDialog.getSaveFileName(self,"Record new Motor CSV",
                    datetime.now().strftime("motor-%Y%m%d-%H%M%S.csv"),"CSV (*.csv)")
        if path:
            try: self.rec=Recorder(path,self.mode.currentText().upper(),fields=MOTOR_FIELDS)
            except (OSError,ValueError) as e: self.info.setText(str(e));return
            self.rec_start=self.elapsed;self.rec_button.setText("Stop recording")

    def receive(self,t,f):
        i=int(f.values["channel"])-1
        if self.hist[i] and t-self.hist[i][-1][0]>3:
            self.hist[i].append((t-.001,dict.fromkeys(MOTOR_FIELDS)))
        self.latest[i]=f.values;self.hist[i].append((t,f.values))
        self.last_wall=f.timestamp;self.last_time=t;self.dirty=True
        if self.rec:
            try: self.rec.append(f,max(0.,t-self.rec_start))
            except (OSError,ValueError) as e: self.stop_record();self.info.setText(str(e))

    def draw(self):
        key=self.field.currentText()
        self.plot.setLabel("left",key)
        for i,h in enumerate(self.hist):
            self.curves[i].setData([t for t,_ in h],[np.nan if v[key] is None else v[key] for _,v in h])
            if i not in self.latest: continue
            v=self.latest[i]
            for j,k in enumerate(self.cols):
                value=v[k]
                if k=="state": value=STATES[int(value)]
                if k in ("freq_dHz","duty_permille"): value=value/10
                text=display(value)
                item=self.table.item(i,j)
                if not item: self.table.setItem(i,j,W.QTableWidgetItem(text))
                elif item.text()!=text: item.setText(text)
        v=self.latest.get(self.channel.currentIndex())
        if v:
            self.detail.setText("   ·   ".join(f"{k} {display(v[k])}" for k in SENSORS+["direction","enabled","mode","Kp","Ki","Kd","P","I","D","load"]))
        self.dirty=False

    def tick(self):
        now=monotonic();dt=now-self.clock;self.clock=now
        if self.running:
            m=self.mode.currentText()
            speed=float(self.speed.currentText()[:-1])
            if m=="Simulation":
                self.credit+=dt*speed
                for _ in range(min(40,int(self.credit/.05))):
                    self.credit-=.05
                    frames=self.sim.step()
                    self.elapsed=frames[0].values["tick_ms"]/1000
                    for f in frames: self.receive(self.elapsed,f)
            elif m=="Live":
                self.elapsed+=dt
                try:
                    for v in self.conn.poll(): self.receive(self.elapsed,Frame(datetime.now(timezone.utc),"LIVE",v))
                except OSError as e: self.stop();self.status.setText(f"Disconnected: {e}")
            else:
                for t,f in self.replay.advance(dt*speed): self.receive(t,f)
                self.elapsed=self.replay.position
                if not self.slider.isSliderDown():
                    self.slider.setValue(int(10000*self.elapsed/max(.000001,self.replay.duration)))
                if not self.replay.playing: self.stop();self.status.setText("Replay finished")
            if self.running:
                stamp=self.last_wall.strftime("%H:%M:%S UTC") if self.last_wall else "—"
                stale = self.elapsed-(self.last_time or 0)>3
                status = "No recent frames" if stale else ("Receiving" if self.last_time is not None else "Waiting")
                rejected = f" · {self.conn.reader.rejected} rejected" if self.conn else ""
                self.status.setText(f"{m} · {status} · {duration(self.elapsed)} · Last frame {stamp}{rejected}")
            if self.rec: self.info.setText(f"Recording {self.rec.count} channel rows")
        if self.dirty and now-self.last_draw>.2:
            self.draw();self.last_draw=now
