from machine import Pin, I2C, ADC, SPI
#import ssd1306
import time
import random
from nrf24l01 import NRF24L01


# Setup I2C
i2c = I2C(0, sda=Pin(0), scl=Pin(1), freq=400000)
addr = 0x3C  # Change if needed

# Send command
def write_cmd(cmd):
    i2c.writeto(addr, bytearray([0x00, cmd]))

# Send data
def write_data(data):
    i2c.writeto(addr, bytearray([0x40]) + data)

# Initialise SSD1306 (basic sequence)
def init_display():
    cmds = [
        0xAE, # display off
        0x20, 0x00, # horizontal addressing mode
        0xB0, # page start
        0xC8, # COM scan direction
        0x00, # low column
        0x10, # high column
        0x40, # start line
        0x81, 0xFF, # contrast
        0xA1, # segment remap
        0xA6, # normal display
        0xA8, 0x3F, # multiplex ratio
        0xA4, # display RAM
        0xD3, 0x00, # offset
        0xD5, 0xF0, # clock
        0xD9, 0x22, # precharge
        0xDA, 0x12, # COM pins
        0xDB, 0x20, # VCOM detect
        0x8D, 0x14, # charge pump
        0xAF # display ON
    ]
    
    for cmd in cmds:
        write_cmd(cmd)

# Clear screen
def clear():
    for page in range(8):  # 64px / 8
        write_cmd(0xB0 + page)
        write_cmd(0x00)
        write_cmd(0x10)
        write_data(bytearray([0x00] * 128))

# Fill screen (test)
def fill():
    for page in range(8):
        write_cmd(0xB0 + page)
        write_cmd(0x00)
        write_cmd(0x10)
        write_data(bytearray([0xFF] * 128))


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




class OLEDdisplay:
    def __init__(self, w=128, h=64, sdaPinNum=0, sclPinNum=1, f=400000):
        self.width = w
        self.height = h
        self.addr = 0x3C
        self.i2c = I2C(0, sda=Pin(sdaPinNum), scl=Pin(sclPinNum), freq=f)

        self.__current_num = 0

        self.init_display()
        self.clear_screen()

    # ----------------------------
    # Low-level communication
    # ----------------------------
    def write_cmd(self, cmd):
        self.i2c.writeto(self.addr, bytearray([0x00, cmd]))

    def write_data(self, data):
        self.i2c.writeto(self.addr, bytearray([0x40]) + data)

    # ----------------------------
    # OLED initialisation
    # ----------------------------
    def init_display(self):
        cmds = [
            0xAE, 0x20, 0x00, 0xB0, 0xC8,
            0x00, 0x10, 0x40, 0x81, 0xFF,
            0xA1, 0xA6, 0xA8, 0x3F, 0xA4,
            0xD3, 0x00, 0xD5, 0xF0, 0xD9,
            0x22, 0xDA, 0x12, 0xDB, 0x20,
            0x8D, 0x14, 0xAF
        ]
        for cmd in cmds:
            self.write_cmd(cmd)

    # ----------------------------
    # Screen control
    # ----------------------------
    def clear_screen(self):
        for page in range(8):
            self.write_cmd(0xB0 + page)
            self.write_cmd(0x00)
            self.write_cmd(0x10)
            self.write_data(bytearray([0x00] * 128))

    # ----------------------------
    # VERY simple number display
    # (no font system, just debug)
    # ----------------------------
    def display_num(self, n: int):
        self.clear_screen()

        # crude representation: fill part of screen
        width = int((n + 1) * 12)  # scale number visually

        for page in range(8):
            self.write_cmd(0xB0 + page)
            self.write_cmd(0x00)
            self.write_cmd(0x10)
            self.write_data(bytearray([0xFF] * width + [0x00] * (128 - width)))

    # ----------------------------
    # Logic (same as before)
    # ----------------------------
    def get_current_num(self) -> int:
        return self.__current_num

    def set_current_num(self, n: int) -> None:
        if 0 <= n <= 9:
            self.__current_num = n
            self.display_num(n)

    def next_num(self) -> int:
        self.__current_num = (self.__current_num + 1) % 10
        self.display_num(self.__current_num)
        return self.__current_num

    def prev_num(self) -> int:
        self.__current_num = (self.__current_num - 1) % 10
        self.display_num(self.__current_num)
        return self.__current_num




class UserController():
    def __init__(self):
        self.oled = OLEDdisplay(w=128, h=64, sdaPinNum=0, slcPinNum=1, f=400000)
        self.joystick = Joystick(x_pin=26, y_pin=27, sw_pin=22)
        
        self.test_number = 0

    




if __name__ == '__main__':
    controller = UserController()


    # NRF24L01 SETUP
    spi = SPI(0,
        baudrate=4000000,
        polarity=0,
        phase=0,
        sck=Pin(18),
        mosi=Pin(19),
        miso=Pin(20))

    csn = Pin(14, mode=Pin.OUT, value=1)
    ce  = Pin(15, mode=Pin.OUT, value=0)

    nrf = NRF24L01(spi, csn, ce, payload_size=4)

    # Must match hand unit pipes but swapped
    HAND_PIPE   = b'\xe1\xf0\xf0\xf0\xf0'
    PLAYER_PIPE = b'\xd2\xf0\xf0\xf0\xf0'

    nrf.open_tx_pipe(PLAYER_PIPE)
    nrf.open_rx_pipe(1, HAND_PIPE)
    nrf.start_listening()


    # ─────────────────────────────────────
    # NRF FUNCTIONS
    # ─────────────────────────────────────
    def send_guess(num):
        """Send player guess to hand unit"""
        nrf.stop_listening()
        try:
            nrf.send(bytes([num, 0, 0, 0]))
            print(f"Sent guess: {num}")
        except Exception as e:
            print("Send failed:", e)
        nrf.start_listening()

    def wait_for_data(timeout_ms=30000):
        """Wait for data from hand unit with error handling"""
        start = time.ticks_ms()
        try:
            while time.ticks_diff(time.ticks_ms(), start) < timeout_ms:
                if nrf.any():
                    data = nrf.recv()
                    return data[0]
                time.sleep(0.1)
        except Exception as e:
            print(f"Error receiving data: {e}")
            return -1
        return -1



    # MAIN LOOP
    controller.oled.clear_screen()


    while True:
        # ── Wait for correct number from hand unit ──
        print("Waiting for hand unit...")
        correct = wait_for_data()

        if correct == -1:
            correct = random.randint(0, 9)
            print(f"[TEST MODE] Generated sample number: {correct}")
            controller.oled.display_message("TEST MODE", x=20, y=10)
            time.sleep(2)

        print(f"Correct answer is: {correct}")

        # ── Blank screen while player watches hand perform ──
        controller.oled.clear_screen()
        time.sleep(5)  # Simulate watching hand perform



        # ── Player scrolls to their guess ──
        current_guess = 0
        controller.oled.display_num(current_guess)
        answered = False
        last_joy = "NONE"

        while not answered:
            joy = controller.joystick.get_direction()

            if joy == "LEFT" and last_joy == "NONE":
                current_guess = (current_guess + 1) % 10
                controller.oled.display_num(current_guess)
                time.sleep(0.15)

            elif joy == "RIGHT" and last_joy == "NONE":
                current_guess = (current_guess - 1) % 10
                controller.oled.display_num(current_guess)
                time.sleep(0.15)

            last_joy = joy

            # Button press to submit guess
            if controller.joystick.is_pressed():
                answered = True
                send_guess(current_guess)
                time.sleep(0.3)  # debounce


        # ── Check if guess is correct ──
        if current_guess == correct:
            controller.oled.display_message("CORRECT!", x=25, y=25)
            print(f"✓ Player guessed correctly: {current_guess}")
            time.sleep(2)
        else:
            msg = f"Wrong! {correct}>"
            controller.oled.display_message(msg, x=20, y=25)
            print(f"✗ Player guessed {current_guess}, correct was {correct}")
            time.sleep(2)

        # ── Ready for next round ──
        controller.oled.clear_screen()
        time.sleep(1)