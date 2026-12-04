

import select
import sys

from modules import draw, gif_loader, screencoppy2, tail
from modules.file_dialogs import choose_gif_file, choose_image_file


def poll_for_back():
    """Return True when the user types 0 and presses Enter during playback."""
    readable, _, _ = select.select([sys.stdin], [], [], 0)
    if not readable:
        return False

    choice = sys.stdin.readline().strip()
    if choice in ("", "0"):
        return True

    print("Enter 0 and press Enter to return to the menu.")
    return False


def run_gif():
    file_path = choose_gif_file()
    if file_path is None:
        return

    print("Playing GIF. Type 0 and press Enter to return to the menu.")
    gif_loader.play_gif(file_path=file_path, should_quit=poll_for_back)


def run_screen_copy():
    print("Screen copy is running. Type 0 and press Enter to return to the menu.")
    screencoppy2.run_screen_copy(should_quit=poll_for_back)


def run_image_loader():
    file_path = choose_image_file()
    if file_path is None:
        return

    with tail.TailConnection() as connection:
        draw.draw_image_to_tail(file_path, connection)


def main():
    options = {
        "1": ("GIF loader", run_gif),
        "2": ("Screen copy", run_screen_copy),
        "3": ("Image loader", run_image_loader),
    }

    while True:
        print("\nLED tail controller")
        for number, (label, _) in options.items():
            print(f"{number}. {label}")
        print("0. Quit")

        try:
            choice = input("Choose an option: ").strip()
        except EOFError:
            return

        if choice == "0":
            return

        selected_option = options.get(choice)
        if selected_option is None:
            print("Choose 1, 2, 3, or 0.")
            continue

        _, action = selected_option
        action()


if __name__ == "__main__":
    main()
