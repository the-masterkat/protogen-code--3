# Source - https://stackoverflow.com/a/43778126
# Posted by Elouarn Laine, modified by community. See post 'Timeline' for change history
# Retrieved 2026-11-15, License - CC BY-SA 3.0

from pathlib import Path
import argparse
import sys
import cv2
import pygame

from . import draw, tail

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "images"
OUTPUT_PATH = OUTPUT_DIR / "captured_image.bmp"
LED_SIZE = (20, 15)
PREVIEW_SIZE = (800, 600)
PREVIEW_BY_DEFAULT = True
CONTRAST = 1.5


def parse_args(argv=None):
    parser = argparse.ArgumentParser()
    preview_options = parser.add_mutually_exclusive_group()
    preview_options.add_argument(
        "--preview", dest="show_preview", action="store_true", help="Show the Pygame preview."
    )
    preview_options.add_argument(
        "--no-preview", dest="show_preview", action="store_false", help="Hide the Pygame preview."
    )
    parser.set_defaults(show_preview=PREVIEW_BY_DEFAULT)
    return parser.parse_args(argv).show_preview


def process_image(image):
    height, width = image.shape[:2]
    scale = min(LED_SIZE[0] / width, LED_SIZE[1] / height)
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    return cv2.addWeighted(image, CONTRAST, image, 0, 127.5 * (1 - CONTRAST))


def show_preview(screen, image):
    preview = pygame.Surface(LED_SIZE)
    preview.fill((0, 0, 0))
    rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    image_surface = pygame.surfarray.make_surface(rgb_image.swapaxes(0, 1))
    preview.blit(image_surface, (0, 0))
    screen.blit(pygame.transform.scale(preview, PREVIEW_SIZE), (0, 0))
    pygame.display.flip()


def make_error_frame():
    glyphs = {
        "E": ("111", "100", "110", "100", "111"),
        "R": ("110", "101", "110", "101", "101"),
        "O": ("111", "101", "101", "101", "111"),
    }
    matrix = [[(0, 0, 0) for _ in range(LED_SIZE[0])] for _ in range(LED_SIZE[1])]
    x_offset = 0
    y_offset = (LED_SIZE[1] - 5) // 2
    for letter in "ERROR":
        for y, row in enumerate(glyphs[letter]):
            for x, pixel in enumerate(row):
                if pixel == "1":
                    matrix[y_offset + y][x_offset + x] = (255, 0, 0)
        x_offset += 4

    return [
        matrix[y][x]
        for y in range(LED_SIZE[1])
        for x in (range(LED_SIZE[0]) if y % 2 == 0 else range(LED_SIZE[0] - 1, -1, -1))
    ]


def find_obs_virtual_camera():
    if sys.platform == "win32":
        raise SystemExit(
            "OBS Virtual Camera screen copy currently requires Linux and is "
            "unavailable on Windows."
        )

    video_devices = Path("/sys/class/video4linux")
    for name_file in video_devices.glob("video*/name"):
        if "obs virtual camera" in name_file.read_text(encoding="utf-8").casefold():
            return Path("/dev") / name_file.parent.name
    raise SystemExit(
        "Could not find OBS Virtual Camera. Start OBS and enable Start Virtual Camera, "
        "then check that the OBS camera device is available."
    )


def run_screen_copy(
    should_quit=None,
    on_frame=None,
    on_source_frame=None,
    show_preview_window=False,
):
    cam = None
    if show_preview_window:
        pygame.init()

    try:
        with tail.TailConnection() as connection:
            try:
                camera_path = find_obs_virtual_camera()
                cam = cv2.VideoCapture(str(camera_path), cv2.CAP_V4L2)
                if not cam.isOpened():
                    raise RuntimeError(
                        f"Could not open OBS Virtual Camera at {camera_path}. "
                        "Check that OBS Virtual Camera is enabled and not in use by another application."
                    )

                OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
                if show_preview_window:
                    screen = pygame.display.set_mode(PREVIEW_SIZE)
                    pygame.display.set_caption("OBS Virtual Camera Preview")
                    clock = pygame.time.Clock()

                running = True
                while running:
                    if should_quit is not None and should_quit():
                        break

                    if show_preview_window:
                        for event in pygame.event.get():
                            if event.type == pygame.QUIT:
                                running = False
                    if not running:
                        break

                    ret, img = cam.read()
                    if not ret or img is None:
                        raise RuntimeError("The camera opened but did not provide a frame.")

                    if on_source_frame is not None:
                        on_source_frame(img)
                    image = process_image(img)
                    if show_preview_window:
                        show_preview(screen, image)
                    if not cv2.imwrite(str(OUTPUT_PATH), image):
                        raise RuntimeError(f"Could not save camera frame to {OUTPUT_PATH}.")
                    pixels = draw.draw_image_to_tail(str(OUTPUT_PATH), connection)
                    if on_frame is not None:
                        on_frame(pixels)
                    if show_preview_window:
                        clock.tick(30)

                connection.send([(0, 0, 0)] * tail.LED_COUNT)
            except KeyboardInterrupt:
                connection.send([(0, 0, 0)] * tail.LED_COUNT)
            except (RuntimeError, SystemExit, cv2.error):
                connection.send(make_error_frame())
                raise
    finally:
        if cam is not None:
            cam.release()
        if show_preview_window:
            pygame.quit()


if __name__ == "__main__":
    run_screen_copy(show_preview_window=parse_args())
