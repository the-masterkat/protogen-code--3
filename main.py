
import argparse
from PIL import Image
import draw
import tail
from pathlib import Path
from tempfile import TemporaryDirectory

file_path = "badapple_test_1.gif"


def main():
    parser = argparse.ArgumentParser(description="Play the GIF on the LED tail.")
    parser.add_argument(
        "--preview",
        action="store_true",
        help="show the LED output in a pygame window",
    )
    args = parser.parse_args()

    with Image.open(file_path) as im:
        total_frames = im.n_frames
        print(f"Total frames: {total_frames}")
    with tail.TailConnection(preview=args.preview) as connection:
        with TemporaryDirectory(prefix="protogen-frames-") as temp_dir:
            for frame_number in range(total_frames):
                frame_path = Path(temp_dir) / f"frame_{frame_number}.bmp"
                with Image.open(file_path) as im:
                    im.seek(frame_number)
                    im.convert("RGB").save(frame_path, "BMP")
                try:
                    draw.draw_image_to_tail(str(frame_path), connection)
                finally:
                    frame_path.unlink()


if __name__ == "__main__":
    main()
