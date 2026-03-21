# ─────────────────────────────────────
# ASL PLAYER UNIT — Raspberry Pi Pico 2
# Receives number from hand unit
# Player scrolls joystick to guess
# One guess only — no second chances
# Shows result on screen
# Lights LED if correct
# ─────────────────────────────────────

import time
from machine import Pin, SPI, I2C, ADC
from nrf24l01 import NRF24L01
import ssd1306

# ─────────────────────────────────────
# NRF24L01 SETUP
# CE and CSN moved to avoid I2C clash
# ─────────────────────────────────────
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
# DISPLAY SETUP
# SSD1306 0.96 inch OLED via I2C
# ─────────────────────────────────────
i2c = I2C(0, sda=Pin(16), scl=Pin(17))
display = ssd1306.SSD1306_I2C(128, 64, i2c)

def screen_clear():
    """Blank screen — shown while hand is performing"""
    display.fill(0)
    display.show()

def screen_guess(number):
    """Shows current number as player scrolls"""
    display.fill(0)
    display.text(str(number), 56, 25)
    display.show()

def screen_locked(number):
    """Shown for 1 second after player locks in answer"""
    display.fill(0)
    display.text("Locked in:", 20, 15)
    display.text(str(number), 56, 35)
    display.show()

def screen_correct():
    """Shown when player is correct"""
    display.fill(0)
    display.text("CORRECT!", 25, 25)
    display.show()

def screen_wrong(correct_number):
    """Shown when player is wrong — shows correct answer"""
    display.fill(0)
    display.text("INCORRECT!", 15, 15)
    display.text(f"Answer: {correct_number}", 15, 35)
    display.show()

# ─────────────────────────────────────
# JOYSTICK SETUP
# ─────────────────────────────────────
joy_y   = ADC(Pin(27))
joy_btn = Pin(28, Pin.IN, Pin.PULL_UP)

def read_joystick():
    y = joy_y.read_u16()
    if y < 20000:
        return "UP"
    elif y > 45000:
        return "DOWN"
    return "NONE"

def button_pressed():
    return joy_btn.value() == 0

# ─────────────────────────────────────
# LED SETUP
# Single LED — on = correct, off = wrong
# ─────────────────────────────────────
led = Pin(10, Pin.OUT)
led.off()

def correct_answer():
    """LED on for 2 seconds"""
    led.on()
    time.sleep(2)
    led.off()

def wrong_answer():
    """LED stays off"""
    led.off()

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
    """Wait for data from hand unit"""
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < timeout_ms:
        if nrf.any():
            data = nrf.recv()
            return data[0]
        time.sleep(0.1)
    return -1

# ─────────────────────────────────────
# MAIN GAME LOOP
# ─────────────────────────────────────
screen_clear()
print("Player unit ready")

while True:

    # ── Wait for correct number from hand unit ──
    print("Waiting for hand unit...")
    correct = wait_for_data()

    if correct == -1:
        print("No signal — waiting")
        continue

    print(f"Correct answer is: {correct}")

    # ── Blank screen while player watches hand perform ──
    screen_clear()
    time.sleep(3)

    # ── Player scrolls to their guess ──
    current_guess = 0
    screen_guess(current_guess)
    answered = False
    last_joy = "NONE"

    while not answered:
        joy = read_joystick()

        if joy == "UP" and last_joy == "NONE":
            current_guess = (current_guess + 1) % 10
            screen_guess(current_guess)
            time.sleep(0.15)

        elif joy == "DOWN" and last_joy == "NONE":
            current_guess = (current_guess - 1) % 10
            screen_guess(current_guess)
            time.sleep(0.15)

        last_joy = joy

        # One click locks in — no second chance
        if button_pressed():
            answered = True
            screen_locked(current_guess)
            time.sleep(1)

    # ── Send guess to hand unit ──
    send_guess(current_guess)

    # ── Wait for result from hand unit ──
    result = wait_for_data()

    if result == 1:
        # Correct
        screen_correct()
        correct_answer()
    else:
        # Wrong — wait for correct number to display
        correct_number = wait_for_data()
        screen_wrong(correct_number)
        wrong_answer()

    # ── Hold result then clear for next round ──
    time.sleep(2)
    screen_clear()