# ─────────────────────────────────────
# NRF24L01 CONNECTION TEST
# Run this on BOTH Picos
# First run: one as sender, one as receiver
# Second run: swap roles to test both directions
# ─────────────────────────────────────

import time
from machine import Pin, SPI
from nrf24l01 import NRF24L01

# ─────────────────────────────────────
# NRF24L01 SETUP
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

# ─────────────────────────────────────
# PIPE ADDRESSES
# Must be identical on both Picos
# ─────────────────────────────────────
PIPE_A = b'\xe1\xf0\xf0\xf0\xf0'
PIPE_B = b'\xd2\xf0\xf0\xf0\xf0'

# ─────────────────────────────────────
# CHANGE THIS LINE ONLY
# Set to "SENDER" or "RECEIVER"
# ─────────────────────────────────────
ROLE = "SENDER"

# ─────────────────────────────────────
# SETUP BASED ON ROLE
# ─────────────────────────────────────
if ROLE == "SENDER":
    nrf.open_tx_pipe(PIPE_A)
    nrf.open_rx_pipe(1, PIPE_B)
    print("Role: SENDER")
    print("Will send test messages and wait for reply")

elif ROLE == "RECEIVER":
    nrf.open_tx_pipe(PIPE_B)
    nrf.open_rx_pipe(1, PIPE_A)
    print("Role: RECEIVER")
    print("Listening for messages...")

nrf.start_listening()

# ─────────────────────────────────────
# SENDER FUNCTION
# Sends numbers 0-9 one by one
# Waits for acknowledgement after each
# ─────────────────────────────────────
def run_sender():
    for test_num in range(10):
        print(f"\nSending: {test_num}")

        # Stop listening to send
        nrf.stop_listening()

        try:
            nrf.send(bytes([test_num, 0, 0, 0]))
            print(f"Sent {test_num} successfully")
        except Exception as e:
            print(f"FAILED to send {test_num} — {e}")
            nrf.start_listening()
            continue

        # Start listening for reply
        nrf.start_listening()

        # Wait up to 2 seconds for reply
        timeout = time.ticks_ms()
        reply_received = False

        while time.ticks_diff(time.ticks_ms(), timeout) < 2000:
            if nrf.any():
                reply = nrf.recv()
                print(f"Reply received: {reply[0]}")
                reply_received = True
                break
            time.sleep(0.05)

        if not reply_received:
            print(f"No reply for {test_num} — check receiver is running")

        time.sleep(0.5)

    print("\nSender test complete")
    print("Now change ROLE to RECEIVER and swap the other Pico to SENDER")

# ─────────────────────────────────────
# RECEIVER FUNCTION
# Listens for incoming numbers
# Sends back an acknowledgement
# ─────────────────────────────────────
def run_receiver():
    print("Listening — waiting for sender...")
    received_count = 0

    # Listen for 30 seconds
    start = time.ticks_ms()

    while time.ticks_diff(time.ticks_ms(), start) < 30000:
        if nrf.any():
            data = nrf.recv()
            num = data[0]
            received_count += 1
            print(f"Received: {num}  (total received: {received_count})")

            # Send acknowledgement back
            nrf.stop_listening()
            try:
                nrf.send(bytes([num, 0, 0, 0]))
                print(f"Sent acknowledgement: {num}")
            except Exception as e:
                print(f"Acknowledgement failed: {e}")
            nrf.start_listening()

        time.sleep(0.05)

    print(f"\nReceiver test complete")
    print(f"Total messages received: {received_count}/10")

    if received_count == 10:
        print("PASS — all 10 messages received")
    else:
        print(f"FAIL — only got {received_count} out of 10")

# ─────────────────────────────────────
# RUN TEST
# ─────────────────────────────────────
print("\n─────────────────────────────")
print("NRF24L01 CONNECTION TEST")
print("─────────────────────────────")
print(f"Role: {ROLE}")
print("─────────────────────────────\n")

time.sleep(2)  # give both Picos time to start up

if ROLE == "SENDER":
    run_sender()
elif ROLE == "RECEIVER":
    run_receiver()
'''

---

## How to Run the Test

**Step 1 — First direction test:**
```
Pico A: set ROLE = "SENDER"   → upload and run
Pico B: set ROLE = "RECEIVER" → upload and run
```
Watch the output — you should see numbers 0-9 sent and acknowledged.

**Step 2 — Swap directions:**
```
Pico A: set ROLE = "RECEIVER" → upload and run
Pico B: set ROLE = "SENDER"   → upload and run
```
Watch again — same result should appear confirming both directions work.

---

## What Good Output Looks Like

**Sender side:**
```
Role: SENDER
Sending: 0
Sent 0 successfully
Reply received: 0
Sending: 1
Sent 1 successfully
Reply received: 1
...
Sender test complete
```

**Receiver side:**
```
Role: RECEIVER
Listening — waiting for sender...
Received: 0  (total received: 1)
Sent acknowledgement: 0
Received: 1  (total received: 2)
...
PASS — all 10 messages received
'''