import cv2
import pygame
import serial

from . import tail


class BoardMirror:
    COLUMNS = 20
    ROWS = 15

    def __init__(self):
        self._connection = None
        self.error = None
        self._ever_connected = False

    def connect(self):
        if self._connection is not None:
            return

        try:
            self._connection = tail.TailConnection()
        except (
            EOFError,
            OSError,
            RuntimeError,
            UnicodeError,
            ValueError,
            serial.SerialException,
        ) as exc:
            self.error = str(exc)
            print(f"Board mirror unavailable: {self.error}")
        else:
            self.error = None
            self._ever_connected = True

    def close(self):
        if self._connection is not None:
            connection = self._connection
            self._connection = None
            connection.close()

    def show(self, surface):
        if self._connection is None:
            return

        frame = cv2.resize(
            pygame.surfarray.array3d(surface).swapaxes(0, 1),
            (self.COLUMNS, self.ROWS),
            interpolation=cv2.INTER_AREA,
        )
        pixels = [
            tuple(int(channel) for channel in frame[row, column])
            for row in range(self.ROWS)
            for column in (
                range(self.COLUMNS)
                if row % 2 == 0
                else range(self.COLUMNS - 1, -1, -1)
            )
        ]
        self._send_pixels(pixels)

    def show_goodbye(self):
        if self._connection is None:
            if not self._ever_connected:
                return
            self.connect()
        if self._connection is None:
            return

        glyphs = {
            "B": ("110", "101", "110", "101", "110"),
            "Y": ("101", "101", "010", "010", "010"),
            "E": ("111", "100", "110", "100", "111"),
            "!": ("010", "010", "010", "000", "010"),
        }
        matrix = [[False] * self.COLUMNS for _ in range(self.ROWS)]
        x_offset = (self.COLUMNS - 15) // 2
        y_offset = (self.ROWS - 5) // 2
        for character in "BYE!":
            for row, pattern in enumerate(glyphs[character]):
                for column, pixel in enumerate(pattern):
                    if pixel == "1":
                        matrix[y_offset + row][x_offset + column] = True
            x_offset += 4

        pixels = [
            (255, 255, 255) if matrix[row][column] else (0, 0, 0)
            for row in range(self.ROWS)
            for column in (
                range(self.COLUMNS)
                if row % 2 == 0
                else range(self.COLUMNS - 1, -1, -1)
            )
        ]
        self._send_pixels(pixels)

    def _send_pixels(self, pixels):
        if self._connection is None:
            return
        try:
            self._connection.send(pixels)
        except (OSError, RuntimeError, UnicodeError, serial.SerialException) as exc:
            self.error = str(exc)
            print(f"Board mirror unavailable: {self.error}")
            try:
                self.close()
            except (OSError, serial.SerialException) as close_exc:
                self.error = f"{self.error}; could not close the board connection: {close_exc}"
                print(self.error)
