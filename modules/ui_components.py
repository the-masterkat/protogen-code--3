import pygame


BUTTON_HEIGHT = 60
BUTTON_COLOR = (40, 80, 220)
BUTTON_HOVER_COLOR = (255, 170, 0)


class Button:
    def __init__(self, text, x, y, width, font):
        self.text = text
        self.rect = pygame.Rect(x, y, width, BUTTON_HEIGHT)
        self.label, _ = font.render(text, (255, 255, 255))

    def draw(self, surface, hovered=False):
        color = BUTTON_HOVER_COLOR if hovered else BUTTON_COLOR
        pygame.draw.rect(surface, color, self.rect)
        surface.blit(self.label, self.label.get_rect(center=self.rect.center))


class TextPanel:
    def __init__(self, x, y, width, height, text, font):
        self.rect = pygame.Rect(x, y, width, height)
        self.label = font.render(text, (255, 255, 255))[0] if text else None

    def draw(self, surface):
        if self.label is not None:
            surface.blit(self.label, self.label.get_rect(center=self.rect.center))


class TextLink:
    def __init__(self, url, center, font):
        self.url = url
        self.label, _ = font.render(url, (100, 180, 255))
        self.rect = self.label.get_rect(center=center)

    def draw(self, surface):
        surface.blit(self.label, self.rect)
        pygame.draw.line(
            surface,
            (100, 180, 255),
            (self.rect.left, self.rect.bottom + 1),
            (self.rect.right, self.rect.bottom + 1),
        )
