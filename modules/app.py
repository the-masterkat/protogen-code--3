"""Pygame entry point for the LED-tail controller.

Idle UI previews mirror to the LED matrix; activities pause and restore them.
"""

# Opens the clickable footer link in the user's default browser.
import webbrowser

# OpenCV handles camera-frame resizing and color conversion for the preview.
import cv2
# Pygame manages the app window, drawing surfaces, mouse, and window events.
import pygame
# Use Pygame's FreeType API for rendering the UI text.
import pygame._freetype as freetype

# Convert images, play GIFs, capture camera frames, and send data over serial.
from modules import draw, gif_loader, screencoppy2, tail
# Keep the idle menu mirrored on the LED board.
from modules.board_mirror import BoardMirror
# Open file dialogs for choosing GIFs and still images.
from modules.file_dialogs import choose_gif_file, choose_image_file
# Reusable Pygame controls and the height used to position menu buttons.
from modules.ui_components import BUTTON_HEIGHT, Button, TextLink, TextPanel


# Menu layout is measured in pixels from the window's top-left corner.
BUTTON_OFFSET_X = 20
BUTTON_OFFSET_Y = 50
BUTTON_WIDTH = 250
BUTTON_GAP = 40
# Keep the menu visible at startup, with fixed-size preview space beside it.
SHOW_BUTTONS = True
# The 640x480 window is split into input-preview and LED-preview halves.
RESOLUTION = (640, 480)
# These footer values are drawn in the menu and remain visible during activities.
TEXT_BOX_CONTENT = "Made by kat with <3"
LINK_URL = "https://katzone.online"


def main():
    # Initialize Pygame before creating its display, fonts, or drawable controls.
    pygame.init()
    freetype.init()
    window = pygame.display.set_mode(RESOLUTION)
    pygame.display.set_caption("Tail serial LED controller")
    # Use a larger font for controls and smaller fonts for supporting messages.
    font = freetype.Font(None, 32)
    text_font = freetype.Font(None, 16)
    show_buttons = SHOW_BUTTONS
    # The button labels are also used below to choose which activity to start.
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
    # Keep the signature and link centered at the bottom of the app window.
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
    # BoardMirror owns the serial connection used only for the idle UI preview.
    board_mirror = BoardMirror()
    # The warning is cached and replaced only when the connection error changes.
    board_status_font = freetype.Font(None, 14)
    board_status_label = None
    last_board_error = None
    # A dirty frame is sent once after a visual change, not on every 60 Hz redraw.
    board_frame_dirty = True
    hovered_button = None

    def open_link():
        # Report browser-launch failures rather than silently ignoring the click.
        if not webbrowser.open(LINK_URL, new=2):
            raise RuntimeError(f"Could not open the link: {LINK_URL}")

    def update_board_status():
        # Cache the warning surface so a persistent error is not rerendered each frame.
        nonlocal board_status_label, last_board_error
        if board_mirror.error == last_board_error:
            return

        last_board_error = board_mirror.error
        if last_board_error is None:
            board_status_label = None
            return

        message = f"Board mirror unavailable: {last_board_error}"
        # Keep the error on one line so it fits above the menu.
        board_status_label, _ = board_status_font.render(
            message[:80] + ("..." if len(message) > 80 else ""),
            (255, 120, 120),
        )

    # These hold the latest camera image and LED frame for redraws.
    source_preview = None
    led_preview = None
    # Preview geometry matches the physical board's 20 columns by 15 rows.
    preview_x = RESOLUTION[0] // 2
    preview_columns = 20
    preview_rows = 15
    preview_cell_size = 14
    preview_title, _ = font.render("LED output", (255, 255, 255))

    def render_window():
        # Rebuild the app window from its current previews, controls, and footer.
        nonlocal board_frame_dirty, hovered_button
        update_board_status()
        mouse_position = pygame.mouse.get_pos()

        # Find the hovered menu option (or Back) to highlight it on screen and LEDs.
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
            # Hover color changes the rendered screen, so refresh its board mirror.
            board_frame_dirty = True

        # Redraw from a clean background so old preview pixels do not remain visible.
        window.fill((20, 20, 20))
        # The left half is reserved for the live camera preview.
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
        # The right half displays the latest LED frame in a 20-by-15 grid.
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
            # Place connection warnings above the controls without covering previews.
            window.blit(
                board_status_label,
                board_status_label.get_rect(center=(RESOLUTION[0] // 2, 14)),
            )
        text_box.draw(window)
        link.draw(window)

        # Present this completed frame in the desktop window.
        pygame.display.flip()
        if show_buttons and board_frame_dirty:
            # Activities send their own LED frames; mirror only the idle menu.
            board_mirror.show(window)
            board_frame_dirty = False

    def show_source_frame(image):
        # Fit each OpenCV BGR frame inside the left panel, then convert it to Pygame RGB.
        nonlocal source_preview
        height, width = image.shape[:2]
        scale = min(preview_x / width, RESOLUTION[1] / height)
        size = (max(1, round(width * scale)), max(1, round(height * scale)))
        image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        source_preview = pygame.surfarray.make_surface(image.swapaxes(0, 1))
        render_window()

    def show_frame(pixels):
        # Convert the physical serpentine LED order into a normal row-by-row preview.
        nonlocal led_preview, board_frame_dirty
        # Keep the preview surface the same size regardless of incoming frame content.
        led_preview = pygame.Surface(
            (preview_columns * preview_cell_size, preview_rows * preview_cell_size)
        )
        led_preview.fill((20, 20, 20))
        for index, color in enumerate(pixels):
            # Each physical index maps to a row and a position along its wired chain.
            row, chain_column = divmod(index, preview_columns)
            # Odd physical rows run in reverse, producing the serpentine wiring layout.
            column = (
                chain_column
                if row % 2 == 0
                else preview_columns - 1 - chain_column
            )
            center = (
                column * preview_cell_size + preview_cell_size // 2,
                row * preview_cell_size + preview_cell_size // 2,
            )
            # Draw one circle for each LED's RGB color.
            pygame.draw.circle(led_preview, color, center, 5)
        if show_buttons:
            # A new preview changes the mirrored menu image.
            board_frame_dirty = True
        render_window()

    clock = pygame.time.Clock()
    running = True

    def quit_requested():
        # GIF and camera playback block the menu loop, so they poll events through here.
        nonlocal running, show_buttons, source_preview, led_preview, board_frame_dirty
        for event in pygame.event.get():
            # Keep the footer link clickable while an activity is running.
            if (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and link.rect.collidepoint(event.pos)
            ):
                open_link()
                continue
            if event.type == pygame.QUIT:
                # Tell the activity loop to stop before the app releases resources.
                running = False
                return True
            if (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and not show_buttons
                and back_button.rect.collidepoint(event.pos)
            ):
                show_buttons = True
                # Discard activity previews so Back returns to a clean menu.
                source_preview = None
                led_preview = None
                board_frame_dirty = True
                return True
        return False

    def resume_board_mirror():
        # Each activity releases the serial port; reconnect it for the idle menu.
        nonlocal board_frame_dirty
        if running:
            board_mirror.connect()
            # The next menu redraw must be sent after the connection is restored.
            board_frame_dirty = True

    try:
        # A missing board is reported in the window, but does not prevent the UI opening.
        board_mirror.connect()
        while running:
            # Dispatch menu clicks; active workflows take over LED output until they return.
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    # Check the footer link before testing the menu controls.
                    if link.rect.collidepoint(event.pos):
                        open_link()
                    elif show_buttons:
                        for button in buttons:
                            if button.rect.collidepoint(event.pos):
                                if button.text == "gif loader":
                                    file_path = choose_gif_file()
                                    # Cancelling the chooser leaves the menu untouched.
                                    if file_path is not None:
                                        # The selected GIF now owns LED output until it stops.
                                        show_buttons = False
                                        # Avoid two serial connections competing for the board.
                                        board_mirror.close()
                                        try:
                                            # Playback calls show_frame and quit_requested as needed.
                                            gif_loader.play_gif(
                                                file_path=file_path,
                                                should_quit=quit_requested,
                                                on_frame=show_frame,
                                            )
                                        finally:
                                            resume_board_mirror()
                                elif button.text == "screen copy":
                                    show_buttons = False
                                    # Screen copy opens its own connection while streaming.
                                    board_mirror.close()
                                    try:
                                        # These callbacks update the source and LED previews.
                                        screencoppy2.run_screen_copy(
                                            should_quit=quit_requested,
                                            on_frame=show_frame,
                                            on_source_frame=show_source_frame,
                                        )
                                    finally:
                                        resume_board_mirror()
                                elif button.text == "image loader":
                                    file_path = choose_image_file()
                                    # Cancelling the chooser leaves the menu untouched.
                                    if file_path is not None:
                                        # Send one image, then restore the mirrored menu.
                                        board_mirror.close()
                                        try:
                                            # The context manager releases the serial port after sending.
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
            # Limit idle redraws to 60 FPS while keeping mouse hover responsive.
            clock.tick(60)
    finally:
        try:
            # On a normal close, leave a final BYE! frame on the physical LEDs.
            if not running:
                board_mirror.show_goodbye()
        finally:
            try:
                # Always release both hardware and display resources, even on errors.
                board_mirror.close()
            finally:
                # Pygame must be shut down even if closing the serial port fails.
                pygame.quit()


if __name__ == "__main__":
    # Avoid starting the GUI when another module imports this module.
    main()