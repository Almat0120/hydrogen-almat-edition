import serial
from serial.tools import list_ports
from .parser import LineReader, parse

def ports():
    return sorted(port.device for port in list_ports.comports())

class Connection:
    def __init__(self, device, decode=parse):
        self.reader = LineReader(decode)
        self.port = serial.Serial(port=None, baudrate=115200, bytesize=8,
                                  parity="N", stopbits=1, timeout=0,
                                  rtscts=False, dsrdtr=False)
        self.port.dtr = False
        self.port.rts = False
        self.port.port = device
        self.port.open()

    def poll(self):
        # Nonblocking reads and a fixed per-tick byte budget keep the GUI responsive.
        count = min(self.port.in_waiting, 8192)
        return list(self.reader.feed(self.port.read(count))) if count else []

    def close(self):
        self.port.close()
