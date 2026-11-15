import serial
import random
from serial.tools import list_ports
from PIL import Image
import tail
maxx = 300
pixels = []
invterted = False
# Open the bitmap file
img = Image.open("hewo.bmp")

# View basic metadata
print(f"Format: {img.format}, Size: {img.size}, Mode: {img.mode}")
num = 0
# Read pixels row by row to match a horizontally wired LED matrix.
for y in range(img.height):
    for x in range(img.width):
        if num >= maxx:
            break
        if y % 2 == 0:
            if invterted:
                pixel = img.getpixel((img.width - 1 - x, y))
            else:
                pixel = img.getpixel((x, y))
        else:
            if invterted:
                pixel = img.getpixel((x, y))
            else:
                pixel = img.getpixel((img.width - 1 - x, y))
                
        pixels.append(pixel)
        num += 1


for padding in range(maxx - len(pixels)):
    pixels.append((0, 0, 0))  # Append black pixels to fill the remaining space
        #print(f"Pixel at ({x}, {y}): {pixel}")
#pixel = img.getpixel((0, 0))
#print(f"Top-left pixel: {pixel}")]
print(f"Total pixels: {len(pixels)}")
tail.draw_to_tail(pixels)



