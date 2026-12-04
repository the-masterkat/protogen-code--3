"""Pygame entry point for the LED-tail controller.

Idle UI previews mirror to the LED matrix; activities pause and restore them.
"""

import webbrowser

import cv2
import pygame
import pygame._freetype as freetype

from modules import draw, gif_loader, screencoppy2, tail
from modules.board_mirror import BoardMirror
from modules.file_dialogs import choose_gif_file, choose_image_file
from modules.ui_components import BUTTON_HEIGHT, Button, TextLink, TextPanel


BUTTON_OFFSET_X = 20
BUTTON_OFFSET_Y = 50
BUTTON_WIDTH = 250
BUTTON_GAP = 40
SHOW_BUTTONS = True
RESOLUTION = (640, 480)
TEXT_BOX_CONTENT = "Made by kat with <3"
LINK_URL = "https://katzone.online"


def main():
    pygame.init()
    freetype.init()
    window = pygame.display.set_mode(RESOLUTION)
    pygame.display.set_caption("Tail serial LED controller")
    font = freetype.Font(None, 32)
    text_font = freetype.Font(None, 16)
    show_buttons = SHOW_BUTTONS
    buttons = [
        Button("gif loader", BUTTON_OFFSET_X, BUTTON_OFFSET_Y, BUTTON_WIDTH, font),
        Button(
            "screen copy",
            BUTTON_OFFSET_X,
            BUTTON_OFFSET_Y + BUTTON_HEIGHT + BUTTON_GAP,
            BUTTON_WIDTH,
            font,
        ),
        Button(
            "image loader",
            BUTTON_OFFSET_X,
            BUTTON_OFFSET_Y + 2 * (BUTTON_HEIGHT + BUTTON_GAP),
            BUTTON_WIDTH,
            font,
        ),
    ]
    back_button = Button("back", BUTTON_OFFSET_X, 20, 120, font)
    text_box = TextPanel(
        (RESOLUTION[0] - 320) // 2,
        RESOLUTION[1] - 90,
        320,
        40,
        TEXT_BOX_CONTENT,
        text_font,
    )
    link = TextLink(
        LINK_URL,
        (RESOLUTION[0] // 2, RESOLUTION[1] - 30),
        text_font,
    )
    board_mirror = BoardMirror()
    board_status_font = freetype.Font(None, 14)
    board_status_label = None
    last_board_error = None
    board_frame_dirty = True
    hovered_button = None

    def open_link():
        if not webbrowser.open(LINK_URL, new=2):
            raise RuntimeError(f"Could not open the link: {LINK_URL}")

    def update_board_status():
        nonlocal board_status_label, last_board_error
        if board_mirror.error == last_board_error:
            return

        last_board_error = board_mirror.error
        if last_board_error is None:
            board_status_label = None
            return

        message = f"Board mirror unavailable: {last_board_error}"
        board_status_label, _ = board_status_font.render(
            message[:80] + ("..." if len(message) > 80 else ""),
            (255, 120, 120),
        )

    source_preview = None
    led_preview = None
    preview_x = RESOLUTION[0] // 2
    preview_columns = 20
    preview_rows = 15
    preview_cell_size = 14
    preview_title, _ = font.render("LED output", (255, 255, 255))

    def render_window():
        nonlocal board_frame_dirty, hovered_button
        update_board_status()
        mouse_position = pygame.mouse.get_pos()
        if show_buttons:
            current_hovered_button = next(
                (
                    button
                    for button in buttons
                    if button.rect.collidepoint(mouse_position)
                ),
                None,
            )
        else:
            current_hovered_button = (
                back_button
                if back_button.rect.collidepoint(mouse_position)
                else None
            )
        if current_hovered_button is not hovered_button:
            hovered_button = current_hovered_button
            board_frame_dirty = True

        window.fill((20, 20, 20))
        left_panel = pygame.Rect(0, 0, preview_x, RESOLUTION[1])
        if source_preview is not None:
            window.blit(
                source_preview,
                source_preview.get_rect(center=left_panel.center),
            )

        panel = pygame.Rect(
            preview_x,
            0,
            RESOLUTION[0] - preview_x,
            RESOLUTION[1],
        )
        window.blit(
            preview_title,
            preview_title.get_rect(center=(panel.centerx, 50)),
        )

        if led_preview is not None:
            start_x = panel.x + (panel.width - led_preview.get_width()) // 2
            start_y = panel.y + (panel.height - led_preview.get_height()) // 2
            window.blit(led_preview, (start_x, start_y))

        if show_buttons:
            for button in buttons:
                button.draw(window, hovered=button is hovered_button)
        else:
            back_button.draw(window, hovered=back_button is hovered_button)
        if board_status_label is not None:
            window.blit(
                board_status_label,
                board_status_label.get_rect(center=(RESOLUTION[0] // 2, 14)),
            )
        text_box.draw(window)
        link.draw(window)

        pygame.display.flip()
        if show_buttons and board_frame_dirty:
            board_mirror.show(window)
            board_frame_dirty = False

    def show_source_frame(image):
        nonlocal source_preview
        height, width = image.shape[:2]
        scale = min(preview_x / width, RESOLUTION[1] / height)
        size = (max(1, round(width * scale)), max(1, round(height * scale)))
        image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        source_preview = pygame.surfarray.make_surface(image.swapaxes(0, 1))
        render_window()

    def show_frame(pixels):
        nonlocal led_preview, board_frame_dirty
        led_preview = pygame.Surface(
            (preview_columns * preview_cell_size, preview_rows * preview_cell_size)
        )
        led_preview.fill((20, 20, 20))
        for index, color in enumerate(pixels):
            row, chain_column = divmod(index, preview_columns)
            column = (
                chain_column
                if row % 2 == 0
                else preview_columns - 1 - chain_column
            )
            center = (
                column * preview_cell_size + preview_cell_size // 2,
                row * preview_cell_size + preview_cell_size // 2,
            )
            pygame.draw.circle(led_preview, color, center, 5)
        if show_buttons:
            board_frame_dirty = True
        render_window()

    clock = pygame.time.Clock()
    running = True

    def quit_requested():
        nonlocal running, show_buttons, source_preview, led_preview, board_frame_dirty
        for event in pygame.event.get():
            if (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and link.rect.collidepoint(event.pos)
            ):
                open_link()
                continue
            if event.type == pygame.QUIT:
                running = False
                return True
            if (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and not show_buttons
                and back_button.rect.collidepoint(event.pos)
            ):
                show_buttons = True
                source_preview = None
                led_preview = None
                board_frame_dirty = True
                return True
        return False

    def resume_board_mirror():
        nonlocal board_frame_dirty
        if running:
            board_mirror.connect()
            board_frame_dirty = True

    try:
        board_mirror.connect()
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if link.rect.collidepoint(event.pos):
                        open_link()
                    elif show_buttons:
                        for button in buttons:
                            if button.rect.collidepoint(event.pos):
                                if button.text == "gif loader":
                                    file_path = choose_gif_file()
                                    if file_path is not None:
                                        show_buttons = False
                                        board_mirror.close()
                                        try:
                                            gif_loader.play_gif(
                                                file_path=file_path,
                                                should_quit=quit_requested,
                                                on_frame=show_frame,
                                            )
                                        finally:
                                            resume_board_mirror()
                                elif button.text == "screen copy":
                                    show_buttons = False
                                    board_mirror.close()
                                    try:
                                        screencoppy2.run_screen_copy(
                                            should_quit=quit_requested,
                                            on_frame=show_frame,
                                            on_source_frame=show_source_frame,
                                        )
                                    finally:
                                        resume_board_mirror()
                                elif button.text == "image loader":
                                    file_path = choose_image_file()
                                    if file_path is not None:
                                        board_mirror.close()
                                        try:
                                            with tail.TailConnection() as connection:
                                                pixels = draw.draw_image_to_tail(
                                                    file_path,
                                                    connection,
                                                )
                                            show_frame(pixels)
                                        finally:
                                            resume_board_mirror()
                                else:
                                    print(f"{button.text} button hit")

            render_window()
            clock.tick(60)
    finally:
        try:
            if not running:
                board_mirror.show_goodbye()
        finally:
            try:
                board_mirror.close()
            finally:
                pygame.quit()


if __name__ == "__main__":
    main()