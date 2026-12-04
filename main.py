import pygame
import pygame._freetype as freetype

import gif_loader


BUTTON_OFFSET_X = 20
BUTTON_OFFSET_Y = 50
BUTTON_WIDTH = 250
SHOW_BUTTONS = True
RESOLUTION = (640, 480)


class Button:
    def __init__(self, text, x, y, width, font):
        self.text = text
        self.rect = pygame.Rect(x, y, width, 60)
        self.label, _ = font.render(text, (255, 255, 255))

    def draw(self, surface):
        pygame.draw.rect(surface, (40, 80, 220), self.rect)
        surface.blit(self.label, self.label.get_rect(center=self.rect.center))


def main():
    pygame.init()
    freetype.init()
    window = pygame.display.set_mode(RESOLUTION)
    pygame.display.set_caption("Blank Window")
    font = freetype.Font(None, 32)
    show_buttons = SHOW_BUTTONS
    buttons = [
        Button("gif loader", BUTTON_OFFSET_X, BUTTON_OFFSET_Y, BUTTON_WIDTH, font),
        Button(
            "screen copy",
            BUTTON_OFFSET_X,
            BUTTON_OFFSET_Y + RESOLUTION[1] // 3,
            BUTTON_WIDTH,
            font,
        ),
        Button(
            "image loader",
            BUTTON_OFFSET_X,
            BUTTON_OFFSET_Y + 2 * (RESOLUTION[1] // 3),
            BUTTON_WIDTH,
            font,
        ),
    ]

    preview_pixels = None
    preview_x = RESOLUTION[0] // 2
    preview_columns = 20
    preview_rows = 15
    preview_cell_size = 14
    preview_title, _ = font.render("LED output", (255, 255, 255))

    def render_window():
        window.fill((0, 255, 0))
        if show_buttons:
            for button in buttons:
                button.draw(window)

        panel = pygame.Rect(
            preview_x,
            0,
            RESOLUTION[0] - preview_x,
            RESOLUTION[1],
        )
        pygame.draw.rect(window, (20, 20, 20), panel)
        window.blit(
            preview_title,
            preview_title.get_rect(center=(panel.centerx, 50)),
        )

        if preview_pixels is not None:
            start_x = panel.x + (panel.width - preview_columns * preview_cell_size) // 2
            start_y = (panel.height - preview_rows * preview_cell_size) // 2
            for index, color in enumerate(preview_pixels):
                row, chain_column = divmod(index, preview_columns)
                column = (
                    chain_column
                    if row % 2 == 0
                    else preview_columns - 1 - chain_column
                )
                center = (
                    start_x + column * preview_cell_size + preview_cell_size // 2,
                    start_y + row * preview_cell_size + preview_cell_size // 2,
                )
                pygame.draw.circle(window, color, center, 5)

        pygame.display.flip()

    def show_frame(pixels):
        nonlocal preview_pixels
        preview_pixels = pixels
        render_window()

    clock = pygame.time.Clock()
    running = True

    def quit_requested():
        nonlocal running
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                return True
        return False

    try:
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if show_buttons:
                        for button in buttons:
                            if button.rect.collidepoint(event.pos):
                                if button.text == "gif loader":
                                    show_buttons = False
                                    gif_loader.play_gif(
                                        should_quit=quit_requested,
                                        on_frame=show_frame,
                                    )
                                else:
                                    print(f"{button.text} button hit")

            render_window()
            clock.tick(60)
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
