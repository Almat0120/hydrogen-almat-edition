"""F411 diagnostics. MC1 is the legacy standalone encoder; MC2 carries sensors."""
import binascii
import math
import re
from datetime import datetime, timezone, timedelta
import numpy as np
from .model import Frame

BASE = "tick_ms seq channel mode state direction enabled ARR CCR freq_dHz duty_permille target output feedback error flags".split()
SENSORS = ["ADC"+str(i) for i in range(4,10)] + ["X","Y","Z"]
MODEL = "Kp Ki Kd P I D load".split()
MOTOR_FIELDS = BASE + ["PSC"] + SENSORS + MODEL
STATES = ("INIT","IDLE","RAMP","RUN","FAULT","ESTOP")

def parse_motor(line):
    # Legacy UART text can precede the diagnostic marker after a command echo.
    pos=line.rfind("$MC")
    if pos<0: raise ValueError("Not a motor diagnostic")
    body,star,crc=line[pos+1:].strip().partition("*")
    if not star or not re.fullmatch("[0-9A-Fa-f]{4}",crc) or binascii.crc_hqx(body.encode("ascii"),65535)!=int(crc,16):
        raise ValueError("Invalid motor CRC")
    version,*raw=body.split(",")
    if version not in ("MC1","MC2") or len(raw)!=(16 if version=="MC1" else 28):
        raise ValueError("Unknown motor schema")
    if any(not re.fullmatch("-?[0-9]{1,10}",x) for x in raw): raise ValueError("Invalid integer")
    a=list(map(int,raw))
    limits=[(0,2**32-1)]*2+[(1,6),(0,3),(0,5),(-1,1),(0,1),(0,65535),(0,65535),
        (0,2**32-1),(0,1000)]+[(-2**31,2**31-1)]*4+[(0,2**32-1)]
    if version=="MC2": limits += [(0,65535),(0,63)]+[(0,4095)]*6+[(0,1)]+[(-32768,32767)]*3
    if any(not lo<=x<=hi for x,(lo,hi) in zip(a,limits)): raise ValueError("Motor value outside schema")
    data=dict.fromkeys(MOTOR_FIELDS)
    data.update(zip(BASE,a))
    if version=="MC2":
        data["PSC"]=a[16]
        for i,k in enumerate(SENSORS[:6]): data[k]=a[18+i] if a[17] & (1<<i) else None
        for i,k in enumerate(SENSORS[6:]): data[k]=a[25+i] if a[24] else None
    # Neither legacy HW snapshot nor MC2 contains measured motor feedback.
    if version=="MC2" or data["mode"]!=3: data["feedback"]=data["error"]=None
    return data

class MotorSimulation:
    """Six independent first-order plants; all values are educational model units."""
    def __init__(self,seed=42,start=None):
        rng=np.random.default_rng(seed)
        self.start=start or datetime.now(timezone.utc)
        self.tau=np.linspace(.18,.42,6)*rng.uniform(.97,1.03,6)
        self.y=np.zeros(6)
        self.integral=np.zeros(6)
        self.prev=[None]*6
        self.tick=0

    def step(self):
        dt=.05
        t=self.tick*dt
        self.tick+=1
        phase=t%24
        frames=[]
        for i in range(6):
            ref=0 if phase<1 or phase>=19 else (350+45*i if phase<16 else 150+10*i)
            load=110 if 8<=phase<12 and i==0 else 0
            valid=not (13<=phase<15 and i==2)
            estop=21<=phase<22 and i==5
            y=float(self.y[i])
            error=ref-y
            kp,ki,kd=1.4,3.0,.014
            p=kp*error
            d=0 if self.prev[i] is None else kd*(error-self.prev[i])/dt
            if valid and not estop:
                self.integral[i]=float(np.clip(self.integral[i]+ki*error*dt,-1000,1000))
                output=float(np.clip(p+self.integral[i]+d,-1000,1000))
                self.prev[i]=error
            else:
                self.integral[i]=output=p=d=0.
                self.prev[i]=None
            self.y[i]+= (output-load-y)*(1-math.exp(-dt/self.tau[i]))
            ccr=min(999,round(abs(output)))
            state=5 if estop else (4 if not valid else (1 if not ref and abs(output)<1 else 3))
            data=dict.fromkeys(MOTOR_FIELDS)
            data.update(tick_ms=round(t*1000),seq=self.tick,channel=i+1,mode=3,state=state,
                direction=int(np.sign(output)), enabled=int(valid and not estop),ARR=999,CCR=ccr,
                PSC=47 if i in (0,5) else 95, freq_dHz=10000 if ccr else 0,
                duty_permille=ccr,target=ref,output=output,feedback=y if valid else None,
                error=error if valid else None,flags=32 if estop else (16 if not valid else 0),
                Kp=kp,Ki=ki,Kd=kd,P=p,I=float(self.integral[i]),D=d,load=load)
            frames.append(Frame(self.start+timedelta(seconds=t),"SIMULATION",data))
        return frames
