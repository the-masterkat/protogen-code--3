import serial
from serial.tools import list_ports


LED_COUNT = 300


class TailConnection:
    def __init__(self):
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
        ser = serial.Serial(
            port=selected_port,
            baudrate=115200,
            timeout=5,
            write_timeout=5,
        )
        ready = None
        try:
            ready = ser.readline().decode("ascii").strip()
        finally:
            if ready is None:
                ser.close()

        if ready != "READY":
            ser.close()
            raise RuntimeError(f"Arduino returned {ready or '(no response)'}; expected READY")

        self._serial = ser

    def send(self, color_list):
        frame = bytearray()
        for location in range(LED_COUNT):
            color = color_list[location] if location < len(color_list) else (0, 0, 0)
            frame.extend((color[0], color[1], color[2]))

        try:
            written = self._serial.write(frame)
        except serial.SerialTimeoutException as exc:
            raise RuntimeError(
                "Timed out sending a frame to the Arduino; check its USB connection."
            ) from exc
        if written != len(frame):
            raise RuntimeError(f"Sent {written} of {len(frame)} frame bytes.")

        response = self._serial.readline().decode("ascii").strip()
        if response != "OK":
            raise RuntimeError(f"Arduino returned {response or '(no response)'}; expected OK")

    def close(self):
        self._serial.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False


def draw_to_tail(color_list):
    with TailConnection() as connection:
        connection.send(color_list)
