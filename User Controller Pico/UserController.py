from Joystick import Joystick
from OLEDdisplay import OLEDdisplay

class UserController():
    def __init__(self):
        self.oled = OLEDdisplay(w=128, h=64, sdaPinNum=0, slcPinNum=1, f=400000)
        self.joystick = Joystick(x_pin=26, y_pin=27, sw_pin=22)
        
        self.test_number = 0
        
    def read_number_in(self):
        pass
    
    
    