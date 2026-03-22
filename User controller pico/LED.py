from machine import Pin
import time


green_led = Pin(10, Pin.OUT)
red_led = Pin(11, Pin.OUT)

green_led.off()
red_led.off()

def correct():
    green_led.on()
    red_led.off()
    time.sleep(2)
    green_led.off()

def wrong():
    red_led.on()
    green_led.off()
    time.sleep(2)
    red_led.off()

