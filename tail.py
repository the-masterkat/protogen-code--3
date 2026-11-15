import serial
import random
from serial.tools import list_ports






def draw_to_tail(color_list):


    random_num = random.randint(0,1)

    arduino_ports = [
        port
        for port in list_ports.comports()
        if port.device.startswith(("/dev/ttyACM0", "/dev/ttyACM1"))
    ]

    if not arduino_ports:
        raise RuntimeError("No Arduino-style serial ports found. Check the USB connection.")

    for port in arduino_ports:
        print(f"{port.device}: {port.description}")

    if len(arduino_ports) == 1:
        selected_port = arduino_ports[0].device
    else:
        selected_port = input("Type the Arduino port from the list above: ").strip()
        if selected_port not in [port.device for port in arduino_ports]:
            raise ValueError(f"{selected_port!r} is not in the listed serial ports.")

    print(f"Using {selected_port}")
    ser = serial.Serial(port=selected_port, baudrate=115200, timeout=5)
    length = 300

    try:
        ready = ser.readline().decode("ascii").strip()
        if ready != "READY":
            raise RuntimeError(f"Arduino returned {ready or '(no response)'}; expected READY")

        frame = bytearray()
        for location in range(length):
            if random_num == 0:
                red = round(255 * location / (length - 1))
                blue = round(255 * (length - 1 - location) / (length - 1))
            else:
                red = round(255 * (length - 1 - location) / (length - 1))
                blue = round(255 * location / (length - 1))

            color = color_list[location] if location < len(color_list) else (0, 0, 0)
            frame.extend((color[0], color[1], color[2]))

        ser.write(frame)
        ser.flush()
        response = ser.readline().decode("utf-8").strip()
        if response != "OK":
            raise RuntimeError(f"Arduino returned {response or '(no response)'}; expected OK")
        print("All LEDs updated.")
    finally:
        ser.close()
