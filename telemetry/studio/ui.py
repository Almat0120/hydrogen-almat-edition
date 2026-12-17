from datetime import datetime, timezone
from pathlib import Path
from time import monotonic
import serial
from PySide6 import QtCore as C, QtWidgets as W

from .charts import Charts
from .connection import Connection, ports
from .model import Frame
from .replay import Replay
from .session import Recorder, read_session
from .simulation import Simulation, SCENARIOS

STYLE = """
QWidget {background:#0e1215;color:#e8edef;font:13px 'Segoe UI','Helvetica Neue',sans-serif;}
QFrame#panel {background:#161c20;border:1px solid #2c343a;border-radius:7px;}
QLabel {background:transparent;} QLabel#brand {font-size:27px;font-weight:750;}
QLabel#section {font-size:16px;font-weight:650;} QLabel#muted {color:#9caab3;font-size:12px;}
QLabel#value {font-size:30px;font-weight:650;} QLabel#tag {color:#63e0ad;font-weight:700;}
QPushButton,QComboBox,QSpinBox {background:#222b31;border:1px solid #38444d;border-radius:4px;padding:5px 9px;}
QPushButton:hover,QComboBox:hover {border-color:#92a0a9;} QPushButton:checked {background:#3c464d;}
QPushButton#primary {background:#e54b50;color:white;font-weight:650;border-color:#e54b50;}
QPushButton:disabled {color:#66717a;} QProgressBar {background:#30383e;border:0;border-radius:2px;}
QProgressBar::chunk {background:#ff535a;} QScrollArea {border:0;}
"""

def label(text="", style=""):
    w = W.QLabel(text)
    w.setObjectName(style)
    return w

def combo(items):
    w = W.QComboBox()
    w.addItems(items)
    return w

def button(text, slot):
    w = W.QPushButton(text)
    w.clicked.connect(slot)
    return w

def panel():
    w = W.QFrame()
    w.setObjectName("panel")
    layout = W.QVBoxLayout(w)
    layout.setContentsMargins(14, 10, 14, 10)
    return w, layout

def duration(t):
    n = int(max(0,t))
    return f"{n//3600:02}:{n//60%60:02}:{n%60:02}"

class Window(W.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Almat Telemetry Studio")
        self.resize(1320, 900)
        self.setStyleSheet(STYLE)
        self.conn = self.rec = self.replay = None
        self.sim = None
        self.running = False
        self.elapsed = self.acc = 0.
        self.last_t = None
        self.rec_start = 0.
        self.clock = monotonic()
        self.draw_clock = 0.
        self.metrics = {}
        scroll = W.QScrollArea()
        scroll.setWidgetResizable(True)
        self.setCentralWidget(scroll)
        page = W.QWidget()
        scroll.setWidget(page)
        root = W.QVBoxLayout(page)
        root.setContentsMargins(20,14,20,10)
        root.setSpacing(10)
        head = W.QHBoxLayout()
        head.addWidget(label("Almat Telemetry Studio", "brand"))
        head.addStretch()
        self.origin = label("", "tag")
        self.origin.setMinimumWidth(190)
        self.origin.setAlignment(C.Qt.AlignmentFlag.AlignRight | C.Qt.AlignmentFlag.AlignVCenter)
        head.addWidget(self.origin)
        root.addLayout(head)

        self.tools = W.QBoxLayout(W.QBoxLayout.Direction.LeftToRight)
        root.addLayout(self.tools)
        self.mode = combo(["Simulation", "Live", "Replay"])
        self.tools.addWidget(self.mode)
        self.stack = W.QStackedWidget()
        self.tools.addWidget(self.stack,1)
        self.scenario = combo(SCENARIOS)
        self.scenario.setCurrentText("Variable Load")
        self.seed = W.QSpinBox()
        self.seed.setRange(0,999999)
        self.seed.setValue(42)
        self.device = combo([])
        self.file_label = label("No session loaded", "muted")
        for widgets in ([self.scenario,label("Seed","muted"),self.seed],
                        [self.device,button("Refresh ports",self.refresh_ports)],
                        [button("Open CSV…",self.open_csv),self.file_label]):
            row = W.QWidget()
            lay = W.QHBoxLayout(row)
            lay.setContentsMargins(0,0,0,0)
            for w in widgets: lay.addWidget(w)
            lay.addStretch()
            self.stack.addWidget(row)
        self.speed = combo(["0.5×","1×","2×","4×","8×"])
        self.speed.setCurrentIndex(1)
        self.tools.addWidget(self.speed)
        self.play = button("Start", self.toggle)
        self.play.setMinimumWidth(96)
        self.play.setObjectName("primary")
        self.tools.addWidget(self.play)
        self.record = button("Record CSV…",self.toggle_record)
        self.tools.addWidget(self.record)
        self.seek = W.QSlider(C.Qt.Orientation.Horizontal)
        self.seek.setRange(0,10000)
        self.seek.sliderMoved.connect(self.scrub)
        root.addWidget(self.seek)

        self.cards = W.QGridLayout()
        self.card_widgets = []
        for key,title,unit in [("RPM","Digital tachometer","RPM"),("Peak","Peak speed","RPM"),
                               ("Avg","Session average","RPM"),("Hz","Input frequency","Hz"),
                               ("DutyPct","PWM duty","%")]:
            box, lay = panel()
            lay.addWidget(label(title,"muted"))
            line = W.QHBoxLayout()
            val = label("—","value")
            self.metrics[key] = val
            line.addWidget(val)
            line.addWidget(label(unit,"muted"),0,C.Qt.AlignmentFlag.AlignBottom)
            line.addStretch()
            lay.addLayout(line)
            if key == "RPM":
                self.bar = W.QProgressBar()
                self.bar.setRange(0,6000)
                self.bar.setTextVisible(False)
                self.bar.setFixedHeight(4)
                self.bar.setToolTip("Display scale 0–6000 RPM")
                lay.addWidget(self.bar)
            self.card_widgets.append(box)
        root.addLayout(self.cards)
        self.middle = W.QBoxLayout(W.QBoxLayout.Direction.LeftToRight)
        root.addLayout(self.middle,1)
        plotbox, pl = panel()
        line = W.QHBoxLayout()
        line.addWidget(label("Signal traces","section"))
        line.addStretch()
        self.range = combo(["30 s","60 s","120 s","300 s"])
        self.range.setCurrentIndex(1)
        self.range.currentTextChanged.connect(lambda s:setattr(self.charts,"span",int(s.split()[0])))
        line.addWidget(self.range)
        self.freeze = button("Freeze", self.freeze_plots)
        self.freeze.setCheckable(True)
        line.addWidget(self.freeze)
        line.addWidget(button("Clear view", lambda:self.charts.clear_view()))
        pl.addLayout(line)
        self.charts = Charts()
        pl.addWidget(self.charts,1)
        self.middle.addWidget(plotbox,4)
        details, dl = panel()
        dl.addWidget(label("Diagnostics","section"))
        for key,title in [("Signal","Input signal"),("Edges","Edges / window"),("TIM3_ARR","TIM3 ARR"),
                          ("Pulse","CCR3"),("Enc","Encoder position"),("PPR","Pulses / rev"),
                          ("dt_ms","Window · ms"),("max_dt_ms","Longest · ms"),
                          ("delayPC13","delayPC13"),("param_TEST","param_TEST")]:
            row = W.QHBoxLayout()
            row.addWidget(label(title,"muted"))
            row.addStretch()
            self.metrics[key] = label("—")
            row.addWidget(self.metrics[key])
            dl.addLayout(row)
        dl.addSpacing(12)
        dl.addWidget(label("Session","section"))
        self.status = label()
        self.status.setWordWrap(True)
        self.last = label("Last frame   —","muted")
        self.elapsed_label = label("", "muted")
        self.record_info = label("Recording off","muted")
        self.record_info.setWordWrap(True)
        for w in (self.status,self.last,self.elapsed_label,self.record_info):
            dl.addWidget(w)
        dl.addStretch()
        self.middle.addWidget(details,1)
        root.addWidget(label("HydroGen Almat Edition | STM32 Embedded Telemetry","muted"))
        self.mode.currentIndexChanged.connect(self.change_mode)
        self.change_mode(0)
        self.arrange()
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(40)

    def arrange(self):
        narrow = self.width() < 960
        for i,w in enumerate(self.card_widgets):
            cols = 2 if narrow else 5
            self.cards.addWidget(w,i//cols,i%cols)
        self.middle.setDirection(W.QBoxLayout.Direction.TopToBottom if narrow else W.QBoxLayout.Direction.LeftToRight)
        self.tools.setDirection(W.QBoxLayout.Direction.TopToBottom if narrow else W.QBoxLayout.Direction.LeftToRight)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"middle"): self.arrange()

    def clear_values(self):
        for w in self.metrics.values(): w.setText("—")
        self.bar.setValue(0)
        self.last.setText("Last frame   —")
        self.last_t = None

    def change_mode(self,index):
        self.stop()
        self.stack.setCurrentIndex(index)
        self.sim = self.replay = None
        self.elapsed = self.acc = 0.
        self.clear_values()
        self.charts.clear_view()
        self.seek.setVisible(index==2)
        self.seek.setEnabled(False)
        self.speed.setVisible(index!=1)
        self.record.setEnabled(index!=2)
        self.origin.setText(self.mode.currentText().upper())
        self.file_label.setText("No session loaded")
        self.status.setText("Disconnected" if index==1 else "Ready")
        self.record_info.setText("Recording off")
        self.play.setText(["Start","Connect","Play"][index])
        if index==1: self.refresh_ports()

    def refresh_ports(self):
        self.device.clear()
        try: self.device.addItems(ports())
        except OSError as exc: self.status.setText(str(exc))

    def stop_record(self):
        if self.rec:
            rec,self.rec = self.rec,None
            self.record.setText("Record CSV…")
            try:
                rec.close(max(0,self.elapsed-self.rec_start))
                self.record_info.setText(f"Saved {rec.count} frames · {duration(self.elapsed-self.rec_start)}")
            except OSError as exc:
                self.record_info.setText(f"CSV close failed: {exc}")

    def stop(self):
        self.stop_record()
        if self.conn:
            try: self.conn.close()
            except OSError: pass
            self.conn = None
        if self.replay: self.replay.playing=False
        self.running=False
        self.seed.setEnabled(True)

    def toggle(self):
        mode = self.mode.currentText()
        if self.running:
            self.stop()
            self.play.setText({"Simulation":"New run","Live":"Connect","Replay":"Resume"}[mode])
            self.status.setText("Paused" if mode=="Replay" else "Stopped")
            return
        if mode=="Replay":
            if self.replay is None and not self.open_csv(): return
            if self.replay.position >= self.replay.duration and self.replay.index==len(self.replay.times):
                self.scrub(0)
                self.replay.index=0
            self.replay.playing=True
        else:
            if mode=="Live":
                if not self.device.currentText():
                    self.status.setText("No serial port selected")
                    return
                try: self.conn=Connection(self.device.currentText())
                except (OSError,serial.SerialException) as exc:
                    self.status.setText(f"Connection failed: {exc}")
                    return
            else:
                self.sim=Simulation(self.seed.value())
                self.seed.setEnabled(False)
            self.elapsed=self.acc=0.
            self.charts.clear_view()
            self.clear_values()
        self.clock=monotonic()
        self.running=True
        self.play.setText({"Simulation":"Stop","Live":"Disconnect","Replay":"Pause"}[mode])
        self.status.setText("Waiting for frame")

    def open_csv(self):
        path,_ = W.QFileDialog.getOpenFileName(self,"Open recorded session","","CSV (*.csv)")
        return bool(path) and self.load_csv(path)

    def load_csv(self,path):
        try: replay=Replay(read_session(path))
        except (OSError,ValueError,OverflowError) as exc:
            self.status.setText(f"CSV error: {exc}")
            return False
        self.stop()
        self.replay=replay
        self.file_label.setText(Path(path).stem)
        self.origin.setText("REPLAY  /  "+replay.table.attrs["source"])
        self.seek.setEnabled(True)
        self.seek.setValue(0)
        self.scrub(0)
        self.play.setText("Play")
        self.status.setText("Session loaded")
        return True

    def scrub(self,value):
        if not self.replay: return
        f=self.replay.seek(value*self.replay.duration/10000)
        self.elapsed=self.replay.position
        self.charts.clear_view()
        self.clear_values()
        if f: self.receive(self.replay.times[self.replay.index-1],f)
        self.clock=monotonic()

    def toggle_record(self):
        if self.rec:
            self.stop_record()
            return
        if not self.running:
            self.status.setText("Start a source before recording")
            return
        name=self.mode.currentText().lower()+datetime.now().strftime("-%Y%m%d-%H%M%S.csv")
        path,_=W.QFileDialog.getSaveFileName(self,"Record to a new CSV",name,"CSV (*.csv)")
        if path: self.begin_record(path)

    def begin_record(self,path):
        if not self.running or self.mode.currentText()=="Replay" or self.rec: return
        try: self.rec=Recorder(path,self.mode.currentText().upper())
        except (OSError,ValueError) as exc:
            self.record_info.setText(f"Recording failed: {exc}")
            return
        self.rec_start=self.elapsed
        self.record.setText("Stop recording")
        self.record_info.setText("Recording · 0 frames")

    def freeze_plots(self,checked):
        self.charts.frozen=checked
        self.freeze.setText("Unfreeze" if checked else "Freeze")

    def receive(self,t,frame):
        self.last_t=t
        self.charts.append(t,frame)
        for key,w in self.metrics.items():
            v=frame.values[key]
            w.setText("N/A" if v is None else (f"{v:.1f}" if key in ("Hz","DutyPct") else
                      (str(int(v)) if key!="Signal" else str(v).replace("_"," "))))
        self.bar.setValue(min(6000,int(frame.values["RPM"] or 0)))
        self.last.setText("Last frame   "+frame.timestamp.strftime("%H:%M:%S UTC"))
        if self.rec:
            try: self.rec.append(frame,max(0,t-self.rec_start))
            except (OSError,ValueError) as exc:
                self.stop_record()
                self.record_info.setText(f"Recording interrupted: {exc}")

    def tick(self):
        now=monotonic()
        delta=now-self.clock
        self.clock=now
        mode=self.mode.currentText()
        if self.running:
            speed=float(self.speed.currentText()[:-1])
            if mode=="Simulation":
                self.elapsed+=delta*speed
                self.acc+=delta*speed
                for _ in range(min(16,int(self.acc))):
                    self.acc-=1
                    frame=self.sim.step(self.scenario.currentText())
                    if frame: self.receive(self.elapsed-self.acc,frame)
            elif mode=="Live":
                self.elapsed+=delta
                try:
                    for values in self.conn.poll():
                        self.receive(self.elapsed,Frame(datetime.now(timezone.utc),"LIVE",values))
                except (serial.SerialException,OSError) as exc:
                    self.stop()
                    self.play.setText("Reconnect")
                    self.status.setText(f"Connection lost: {exc}")
            else:
                for t,frame in self.replay.advance(delta*speed): self.receive(t,frame)
                self.elapsed=self.replay.position
                if not self.seek.isSliderDown():
                    self.seek.setValue(round(10000*self.elapsed/max(.000001,self.replay.duration)))
                if not self.replay.playing:
                    self.running=False
                    self.play.setText("Restart")
                    self.status.setText("Replay finished")
            if self.running:
                status="Receiving" if self.last_t is not None else "Waiting for frame"
                if self.last_t is not None and self.elapsed-self.last_t>3: status="No recent frames"
                if self.conn: status+=f" · {self.conn.reader.rejected} rejected"
                self.status.setText(status)
        self.elapsed_label.setText("Elapsed   "+duration(self.elapsed))
        if self.rec:
            self.record_info.setText(f"Recording · {self.rec.count} frames · {duration(self.elapsed-self.rec_start)}")
        if now-self.draw_clock>=.2:
            self.charts.render(self.elapsed)
            self.draw_clock=now

    def closeEvent(self,event):
        self.timer.stop()
        self.stop()
        super().closeEvent(event)
