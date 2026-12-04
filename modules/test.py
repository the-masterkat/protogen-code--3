import serial
import random
from serial.tools import list_ports
from PIL import Image
from . import tail

pixels = []
for y in range(5):
    for x in range(20):
            pixels.append((255, 0, 0))  # Red\
    for x in range(20):
            pixels.append((0, 255, 0))  # Green
    for x in range(20):
            pixels.append((0, 0, 255))  # Blue
    




tail.draw_to_tail(pixels)