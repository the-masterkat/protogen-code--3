import serial
import random
from serial.tools import list_ports
from PIL import Image
import tail
pixels = []
# Open the bitmap file
img = Image.open("test 3 bitmap.bmp")

# View basic metadata
print(f"Format: {img.format}, Size: {img.size}, Mode: {img.mode}")

# Access a specific pixel's RGB value at (x, y)
for x in range(0, img.width,):
    for y in range(0, img.height,):
        pixel = img.getpixel((x, y))
        pixels.append(pixel)
        #print(f"Pixel at ({x}, {y}): {pixel}")
#pixel = img.getpixel((0, 0))
#print(f"Top-left pixel: {pixel}")]
print(f"Total pixels: {len(pixels)}")
tail.draw_to_tail(pixels)



