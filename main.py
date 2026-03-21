# ============================================================
# Pico 2 - ASL Learning Hand (RECEIVER + HAND CONTROLLER)
# ============================================================
# Responsibilities:
#   - Generate random number (0-9)
#   - Drive 5 servos via PCA9685 to sign the number
#   - Send the number wirelessly to Pico 1
#   - Receive guess from Pico 1 wirelessly
#   - Light green LED (correct) or red LED (incorrect)
#   - Repeat after delay
# ============================================================

import machine
import utime
import urandom
from machine import Pin, SPI, I2C


# ============================================================
# PIN CONFIGURATION — change these to match your wiring
# ============================================================

# PCA9685 servo driver (I2C)
I2C_SDA_PIN = 4        # GP4
I2C_SCL_PIN = 5        # GP5
I2C_FREQ    = 400_000  # 400kHz

# nRF24L01 wireless (SPI)
SPI_BUS     = 0        # SPI0
SPI_SCK     = 2        # GP2
SPI_MOSI    = 3        # GP3
SPI_MISO    = 4        # GP4  ← change if conflicts with I2C
NRF_CSN     = 5        # GP5  ← change if conflicts with I2C
NRF_CE      = 6        # GP6

# LEDs
GREEN_LED_PIN = 14     # GP14
RED_LED_PIN   = 15     # GP15

# ============================================================
# SERVO CHANNEL MAPPING (PCA9685 channels 0-4)
# ============================================================
THUMB  = 0
INDEX  = 1
MIDDLE = 2
RING   = 3
PINKY  = 4

# ============================================================
# SERVO ANGLE DEFINITIONS
# Adjust these after physical calibration
# CURL = finger curled into fist  (~150 degrees)
# OPEN = finger fully extended    (~30 degrees)
# HALF = finger half curled       (~90 degrees)
# ============================================================
CURL = 150
OPEN = 30
HALF = 90

# ============================================================
# ASL NUMBER POSES (0-9)
# Format: [thumb, index, middle, ring, pinky]
#
# NOTE: Numbers 6-9 involve thumb touching specific fingers
# which cant be fully replicated with 2-position servos.
# These are best approximations — tune after physical testing.
# ============================================================
ASL_POSES = {
    # 0 — all fingers curled into O shape
    0: [CURL, CURL, CURL, CURL, CURL],

    # 1 — index finger pointing up
    1: [CURL, OPEN, CURL, CURL, CURL],

    # 2 — index and middle up
    2: [CURL, OPEN, OPEN, CURL, CURL],

    # 3 — thumb, index and middle up
    3: [OPEN, OPEN, OPEN, CURL, CURL],

    # 4 — four fingers up, thumb tucked
    4: [CURL, OPEN, OPEN, OPEN, OPEN],

    # 5 — all fingers open
    5: [OPEN, OPEN, OPEN, OPEN, OPEN],

    # 6 — thumb touches pinky, other fingers open
    # approximated: pinky curls toward thumb
    6: [OPEN, OPEN, OPEN, OPEN, CURL],

    # 7 — thumb touches ring finger, others open
    # approximated: ring curls toward thumb
    7: [OPEN, OPEN, OPEN, CURL, OPEN],

    # 8 — thumb touches middle finger, others open
    # approximated: middle curls toward thumb
    8: [OPEN, OPEN, CURL, OPEN, OPEN],

    # 9 — thumb touches index finger, others curl
    # approximated: index curls toward thumb
    9: [OPEN, CURL, CURL, CURL, CURL],
}

# ============================================================
# TIMING CONFIGURATION
# ============================================================
SIGN_HOLD_MS   = 3000  # how long hand holds the pose (ms)
FEEDBACK_MS    = 2000  # how long LED stays on after guess (ms)
GUESS_TIMEOUT  = 15000 # how long to wait for guess before moving on (ms)

# ============================================================
# PCA9685 DRIVER
# Minimal implementation — no external library needed
# ============================================================
class PCA9685:
    def __init__(self, i2c, address=0x40):
        self.i2c = i2c
        self.address = address
        self._write(0x00, 0x10)       # sleep mode to set frequency
        self._set_pwm_freq(50)        # 50Hz for servos
        self._write(0x00, 0x00)       # wake up
        utime.sleep_ms(5)

    def _write(self, reg, value):
        self.i2c.writeto_mem(self.address, reg, bytes([value]))

    def _read(self, reg):
        return self.i2c.readfrom_mem(self.address, reg, 1)[0]

    def _set_pwm_freq(self, freq_hz):
        prescale = int(25_000_000.0 / (4096 * freq_hz) - 1)
        old_mode = self._read(0x00)
        self._write(0x00, (old_mode & 0x7F) | 0x10)
        self._write(0xFE, prescale)
        self._write(0x00, old_mode)
        utime.sleep_ms(5)
        self._write(0x00, old_mode | 0xa1)

    def set_pwm(self, channel, on, off):
        reg = 0x06 + 4 * channel
        self.i2c.writeto_mem(self.address, reg,
            bytes([on & 0xFF, on >> 8, off & 0xFF, off >> 8]))

    def set_servo_angle(self, channel, angle):
        # Map angle (0-180) to pulse width (150-600 out of 4096)
        pulse = int(150 + (angle / 180.0) * 450)
        self.set_pwm(channel, 0, pulse)


# ============================================================
# NRF24L01 WRAPPER
# Uses MicroPython built-in nrf24l01 driver
# ============================================================
try:
    from nrf24l01 import NRF24L01
    NRF_AVAILABLE = True
except ImportError:
    print("WARNING: nrf24l01 module not found — running without wireless")
    NRF_AVAILABLE = False

# Pipe addresses — must match Pico 1 exactly
PIPE_SEND = b"\xe1\xf0\xf0\xf0\xf0"  # Pico 2 sends on this pipe
PIPE_RECV = b"\xd2\xf0\xf0\xf0\xf0"  # Pico 2 receives on this pipe


# ============================================================
# LED HELPERS
# ============================================================
green_led = Pin(GREEN_LED_PIN, Pin.OUT)
red_led   = Pin(RED_LED_PIN,   Pin.OUT)

def leds_off():
    green_led.value(0)
    red_led.value(0)

def show_correct():
    leds_off()
    green_led.value(1)
    utime.sleep_ms(FEEDBACK_MS)
    leds_off()

def show_incorrect():
    leds_off()
    red_led.value(1)
    utime.sleep_ms(FEEDBACK_MS)
    leds_off()


# ============================================================
# HAND CONTROL
# ============================================================
def sign_number(pca, number):
    """Move servos to form ASL pose for given number."""
    if number not in ASL_POSES:
        print(f"Unknown number: {number}")
        return
    angles = ASL_POSES[number]
    print(f"Signing number {number}: {angles}")
    for finger, angle in enumerate(angles):
        pca.set_servo_angle(finger, angle)
    utime.sleep_ms(SIGN_HOLD_MS)

def reset_hand(pca):
    """Return all fingers to resting fist position."""
    for finger in range(5):
        pca.set_servo_angle(finger, CURL)
    utime.sleep_ms(500)


# ============================================================
# WIRELESS HELPERS
# ============================================================
def setup_nrf(role="send"):
    if not NRF_AVAILABLE:
        return None
    spi = SPI(SPI_BUS,
              sck=Pin(SPI_SCK),
              mosi=Pin(SPI_MOSI),
              miso=Pin(SPI_MISO))
    csn = Pin(NRF_CSN, mode=Pin.OUT, value=1)
    ce  = Pin(NRF_CE,  mode=Pin.OUT, value=0)
    nrf = NRF24L01(spi, csn, ce, payload_size=1)
    if role == "send":
        nrf.open_tx_pipe(PIPE_SEND)
        nrf.open_rx_pipe(1, PIPE_RECV)
    else:
        nrf.open_tx_pipe(PIPE_RECV)
        nrf.open_rx_pipe(1, PIPE_SEND)
    return nrf

def send_number(nrf, number):
    """Send the current number to Pico 1."""
    if nrf is None:
        return
    try:
        nrf.stop_listening()
        nrf.send(bytes([number]))
        print(f"Sent number {number} to Pico 1")
    except Exception as e:
        print(f"Send error: {e}")
    finally:
        nrf.start_listening()

def wait_for_guess(nrf):
    """
    Wait for guess from Pico 1.
    Returns the guessed number or None if timeout.
    """
    if nrf is None:
        # Simulate a guess for testing without wireless
        utime.sleep_ms(3000)
        return urandom.randint(0, 9)

    nrf.start_listening()
    start = utime.ticks_ms()
    while utime.ticks_diff(utime.ticks_ms(), start) < GUESS_TIMEOUT:
        if nrf.any():
            buf = nrf.recv()
            guess = buf[0]
            print(f"Received guess: {guess}")
            return guess
        utime.sleep_ms(50)
    print("Guess timeout — moving on")
    return None


# ============================================================
# MAIN LOOP
# ============================================================
def main():
    print("Pico 2 — ASL Hand starting up...")

    # Initialise I2C and PCA9685
    i2c = I2C(0, sda=Pin(I2C_SDA_PIN), scl=Pin(I2C_SCL_PIN), freq=I2C_FREQ)
    pca = PCA9685(i2c)
    print("PCA9685 ready")

    # Initialise wireless
    nrf = setup_nrf(role="send")
    if nrf:
        print("nRF24L01 ready")
    else:
        print("Running in no-wireless mode")

    # Reset hand to fist position on startup
    reset_hand(pca)
    leds_off()

    last_number = -1

    while True:
        # Pick a random number 0-9, avoid repeating the same one twice
        number = last_number
        while number == last_number:
            number = urandom.randint(0, 9)
        last_number = number

        print(f"\n--- Round start: number is {number} ---")

        # Sign the number with the hand
        sign_number(pca, number)

        # Send number wirelessly to Pico 1 so it can run the quiz
        send_number(nrf, number)

        # Wait for Pico 1 to send back the user's guess
        guess = wait_for_guess(nrf)

        if guess is None:
            print("No guess received — skipping feedback")
        elif guess == number:
            print("Correct!")
            show_correct()
        else:
            print(f"Incorrect — was {number}, guessed {guess}")
            show_incorrect()

        # Reset hand before next round
        reset_hand(pca)
        utime.sleep_ms(1000)


# ============================================================
# ENTRY POINT
# ============================================================
if __name__ == "__main__":
    main()
    