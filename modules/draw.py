import serial
import random
from serial.tools import list_ports
from PIL import Image
from . import tail


def draw_image_to_tail(image_path, connection=None):
    maxx = 300
    pixels = []
    invterted = False
    with Image.open(image_path) as source:
        img = source.convert("RGB")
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

    if connection is None:
        tail.draw_to_tail(pixels)
    else:
        connection.send(pixels)
    return pixels


