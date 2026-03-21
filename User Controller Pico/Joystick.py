from machine import Pin, ADC
import time

class Joystick:
    def __init__(self, x_pin=26, y_pin=27, sw_pin=22):
        # ADC pins (must be ADC-capable pins on Pico)
        self.x_axis = ADC(Pin(x_pin))
        self.y_axis = ADC(Pin(y_pin))
        
        # Button (SW)
        self.button = Pin(sw_pin, Pin.IN, Pin.PULL_UP)
        
        # Deadzone to avoid noise
        self.deadzone = 5000

    # ----------------------------
    # Raw readings
    # ----------------------------
    def read_x(self) -> int:
        return self.x_axis.read_u16()

    def read_y(self) -> int:
        return self.y_axis.read_u16()

    def is_pressed(self) -> bool:
        return self.button.value() == 0  # Active LOW

    # ----------------------------
    # Direction detection
    # ----------------------------
    def get_direction(self) -> str:
        x = self.read_x()
        y = self.read_y()

        if x < 32768 - self.deadzone:
            return "LEFT"
        elif x > 32768 + self.deadzone:
            return "RIGHT"
        elif y < 32768 - self.deadzone:
            return "DOWN"
        elif y > 32768 + self.deadzone:
            return "UP"
        else:
            return "CENTER"

    # ----------------------------
    # High-level helpers (BEST for your use case)
    # ----------------------------
    def moved_up(self) -> bool:
        return self.get_direction() == "UP"

    def moved_down(self) -> bool:
        return self.get_direction() == "DOWN"

    def moved_left(self) -> bool:
        return self.get_direction() == "LEFT"

    def moved_right(self) -> bool:
        return self.get_direction() == "RIGHT"

    # ----------------------------
    # Debounced button press
    # ----------------------------
    def wait_for_press(self) -> None:
        while not self.is_pressed():
            pass
        time.sleep(0.2)  # debounce