
import time
from machine import Pin, SPI
from nrf24l01 import NRF24L01

from UserController import UserController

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
        """Wait for data from hand unit"""
        start = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), start) < timeout_ms:
            if nrf.any():
                data = nrf.recv()
                return data[0]
            time.sleep(0.1)
        return -1



    # MAIN LOOP
    controller.oled.clear_screen()
    # ── Wait for correct number from hand unit ──
    print("Waiting for hand unit...")
    correct = wait_for_data()

    if correct == -1:
        print("No signal — waiting")
        continue

    print(f"Correct answer is: {correct}")

    # ── Blank screen while player watches hand perform ──


