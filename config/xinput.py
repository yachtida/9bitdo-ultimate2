"""Read-only XInput state layout. All fields are fixed-width Windows ABI types."""
import ctypes as C
class Gamepad(C.Structure):
    _fields_=[("buttons",C.c_uint16),("lt",C.c_uint8),("rt",C.c_uint8),
              ("lx",C.c_int16),("ly",C.c_int16),("rx",C.c_int16),("ry",C.c_int16)]
class State(C.Structure):
    _fields_=[("packet",C.c_uint32),("gamepad",Gamepad)]
BUTTONS=((1,"Up"),(2,"Down"),(4,"Left"),(8,"Right"),(16,"Start"),(32,"Select"),
         (64,"L3"),(128,"R3"),(256,"LB"),(512,"RB"),(4096,"A"),(8192,"B"),(16384,"X"),(32768,"Y"))
def snapshot(g):
    held=[name for bit,name in BUTTONS if g.buttons&bit]
    if g.lt>=30:held.append("LT")
    if g.rt>=30:held.append("RT")
    return tuple(held)
