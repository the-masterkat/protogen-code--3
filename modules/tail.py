import sys

import serial
from serial.tools import list_ports


LED_COUNT = 300


class _PygamePreview:
    COLUMNS = 20
    CELL_SIZE = 32
    MARGIN = 20

    def __init__(self):
        try:
            import pygame
        except ImportError as exc:
            raise RuntimeError("The pygame preview requires pygame to be installed.") from exc

        self._pygame = pygame
        pygame.init()
        width = self.COLUMNS * self.CELL_SIZE + self.MARGIN * 2
        height = (LED_COUNT // self.COLUMNS) * self.CELL_SIZE + self.MARGIN * 2
        self._surface = pygame.display.set_mode((width, height))
        pygame.display.set_caption("LED Tail Preview")
        self._closed = False

    def show(self, frame):
        pygame = self._pygame
        if self._closed:
            return

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self._closed = True
                pygame.display.quit()
                return

        self._surface.fill((20, 20, 20))
        radius = self.CELL_SIZE // 3
        for index in range(LED_COUNT):
            row, chain_column = divmod(index, self.COLUMNS)
            column = chain_column if row % 2 == 0 else self.COLUMNS - 1 - chain_column
            color = tuple(frame[index * 3 : index * 3 + 3])
            center = (
                self.MARGIN + column * self.CELL_SIZE + self.CELL_SIZE // 2,
                self.MARGIN + row * self.CELL_SIZE + self.CELL_SIZE // 2,
            )
            pygame.draw.circle(self._surface, color, center, radius)
        pygame.display.flip()

    def close(self):
        self._pygame.quit()


class TailConnection:
    def __init__(self, preview=False):
        available_ports = list_ports.comports()
        if sys.platform == "win32":
            arduino_ports = [
                port for port in available_ports if port.device.upper().startswith("COM")
            ]
        else:
            arduino_ports = [
                port
                for port in available_ports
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
        try:
            self._preview = _PygamePreview() if preview else None
        except Exception:
            ser.close()
            raise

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
        if self._preview is not None:
            self._preview.show(frame)

    def close(self):
        try:
            self._serial.close()
        finally:
            if self._preview is not None:
                self._preview.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False


def draw_to_tail(color_list):
    with TailConnection() as connection:
        connection.send(color_list)
        return color_list
