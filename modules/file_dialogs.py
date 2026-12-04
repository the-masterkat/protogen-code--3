import sys
import subprocess


def choose_file(title, file_filter, tkinter_filetypes):
    if sys.platform == "win32":
        import tkinter
        from tkinter import filedialog

        root = tkinter.Tk()
        root.withdraw()
        try:
            return (
                filedialog.askopenfilename(title=title, filetypes=tkinter_filetypes)
                or None
            )
        finally:
            root.destroy()

    try:
        result = subprocess.run(
            [
                "zenity",
                "--file-selection",
                f"--title={title}",
                f"--file-filter={file_filter}",
            ],
            capture_output=True,
            check=False,
            text=True,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("Selecting a GIF requires Zenity to be installed.") from exc

    if result.returncode == 1:
        return None
    if result.returncode != 0:
        detail = result.stderr.strip() or "unknown error"
        raise RuntimeError(f"GIF file selection failed: {detail}")

    file_path = result.stdout.strip()
    if not file_path:
        raise RuntimeError("The file dialog returned no selected path.")
    return file_path


def choose_gif_file():
    return choose_file(
        "Select a GIF",
        "GIF files | *.gif",
        (("GIF files", "*.gif"),),
    )


def choose_image_file():
    return choose_file(
        "Select an image",
        "Image files | *.png *.jpg *.jpeg *.bmp *.gif *.webp",
        (("Image files", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),),
    )
