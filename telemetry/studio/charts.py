from collections import deque
import numpy as np
import pyqtgraph as pg

CHANNELS = [("RPM", "RPM", "#ff535a"), ("Hz", "INPUT · Hz", "#4ce0ab"),
            ("DutyPct", "PWM · %", "#eec66b"), ("Enc", "ENCODER", "#91aaff"),
            ("dt_ms", "WINDOW · ms", "#75cbdc")]

class Charts(pg.GraphicsLayoutWidget):
    def __init__(self):
        super().__init__()
        self.setBackground("#14191d")
        self.history = deque(maxlen=3600)
        self.lines = []
        self.span = 60
        self.frozen = False
        self.last = None
        for i, (_, label, color) in enumerate(CHANNELS):
            plot = self.addPlot(row=i, col=0)
            plot.setMenuEnabled(False)
            plot.setMouseEnabled(x=False, y=False)
            plot.hideButtons()
            plot.showGrid(x=True, y=True, alpha=.13)
            plot.setLabel("left", label, color=color, size="8pt")
            plot.getAxis("left").setWidth(80)
            if i < len(CHANNELS)-1:
                plot.getAxis("bottom").setStyle(showValues=False)
            else:
                plot.setLabel("bottom", "Session time", units="s")
            plot.enableAutoRange(axis="y")
            self.lines.append((plot, plot.plot(pen=pg.mkPen(color,width=1.8),
                                                connect="finite", symbol="o", symbolSize=2,
                                                symbolPen=None, symbolBrush=color)))
        self.setMinimumHeight(420)

    def clear_view(self):
        self.history.clear()
        self.last = None
        for _, line in self.lines:
            line.setData([], [])

    def append(self, t, frame):
        if self.last is not None and t-self.last > max(3, 2.5*frame.values["dt_ms"]/1000):
            self.history.append((t-0.001, *([np.nan]*len(CHANNELS))))
        self.history.append((t, *(frame.values[k] if frame.values[k] is not None else np.nan
                                   for k,_,_ in CHANNELS)))
        self.last = t

    def render(self, now):
        if self.frozen:
            return
        left = max(0, now-self.span)
        rows = np.asarray([r for r in self.history if left <= r[0] <= now], dtype=float)
        for i,(plot,line) in enumerate(self.lines):
            plot.setXRange(left, max(self.span, now), padding=0)
            line.setData(rows[:,0], rows[:,i+1]) if rows.size else line.setData([],[])
