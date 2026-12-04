
import argparse
from PIL import Image
import draw
import tail
from pathlib import Path
from tempfile import TemporaryDirectory

DEFAULT_GIF_PATH = "badapple_test_1.gif"


def play_gif(file_path=DEFAULT_GIF_PATH, preview=False, should_quit=None, on_frame=None):
    with Image.open(file_path) as im:
        total_frames = im.n_frames
        print(f"Total frames: {total_frames}")

    with tail.TailConnection(preview=preview) as connection:
        with TemporaryDirectory(prefix="protogen-frames-") as temp_dir:
            while True:
                for frame_number in range(total_frames):
                    if should_quit is not None and should_quit():
                        return

                    frame_path = Path(temp_dir) / f"frame_{frame_number}.bmp"
                    with Image.open(file_path) as im:
                        im.seek(frame_number)
                        im.convert("RGB").save(frame_path, "BMP")
                    try:
                        if should_quit is not None and should_quit():
                            return
                        pixels = draw.draw_image_to_tail(str(frame_path), connection)
                        if on_frame is not None:
                            on_frame(pixels)
                        print(pixels)
                    finally:
                        frame_path.unlink()


def main():
    parser = argparse.ArgumentParser(description="Play the GIF on the LED tail.")
    parser.add_argument(
        "--preview",
        action="store_true",
        help="show the LED output in a pygame window",
    )
    args = parser.parse_args()
    play_gif(preview=args.preview)


if __name__ == "__main__":
    main()
