import pygame
import sys

pygame.init()

WIDTH, HEIGHT = 900, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Dessin")
clock = pygame.time.Clock()

# Surface dédiée au dessin
canvas = pygame.Surface((WIDTH, HEIGHT))
canvas.fill((255, 255, 255))

COLORS = [
    (20, 20, 20),     # Noir
    (220, 50, 47),    # Rouge
    (38, 139, 210),   # Bleu
    (42, 161, 152),   # Vert / cyan
    (255, 255, 255),  # Gomme
]
BRUSH_SIZES = [3, 6, 14]

current_color = COLORS[0]
current_size = BRUSH_SIZES[0]

# Dernière position de chaque contact tactile ou souris
active_strokes = {}

# État du clic maintenu pour le tracé de la ligne droite
line_state = {
    "start_pos": None,
    "press_time": 0,
    "drawing": False,
    "line_drawn": False,
    "snapshot": None,
}

color_rects = [
    pygame.Rect(15 + i * 55, 12, 42, 42)
    for i in range(len(COLORS))
]
size_rects = [
    pygame.Rect(320 + i * 55, 12, 42, 42)
    for i in range(len(BRUSH_SIZES))
]
clear_rect = pygame.Rect(510, 12, 110, 42)
font = pygame.font.SysFont(None, 26)


def draw_line_smooth(surface, start, end, color, radius, smooth=True):
    """Trace un trait continu, avec ou sans extrémités rondes (smooth)."""
    if start == end:
        if smooth:
            pygame.draw.circle(surface, color, start, radius)
        return

    pygame.draw.line(surface, color, start, end, radius * 2)
    if smooth:
        pygame.draw.circle(surface, color, start, radius)
        pygame.draw.circle(surface, color, end, radius)


def handle_ui_press(pos):
    """Vérifie si le clic ou l'appui vise un bouton de la barre d'outils."""
    global current_color, current_size

    for rect, color in zip(color_rects, COLORS):
        if rect.collidepoint(pos):
            current_color = color
            return True

    for rect, size in zip(size_rects, BRUSH_SIZES):
        if rect.collidepoint(pos):
            current_size = size
            return True

    if clear_rect.collidepoint(pos):
        canvas.fill((255, 255, 255))
        return True

    return False


def start_stroke(stroke_key, pos):
    """Commence un trait tactile ou un trait de souris."""
    if not handle_ui_press(pos):
        active_strokes[stroke_key] = pos
        draw_line_smooth(canvas, pos, pos, current_color, current_size)


def move_stroke(stroke_key, pos):
    """Prolonge un trait tactile ou un trait de souris."""
    if stroke_key in active_strokes:
        previous_pos = active_strokes[stroke_key]
        draw_line_smooth(
            canvas, previous_pos, pos, current_color, current_size
        )
        active_strokes[stroke_key] = pos


def end_stroke(stroke_key):
    """Termine un trait."""
    active_strokes.pop(stroke_key, None)


def draw_strait_line(surface, events, state, color, radius):
    """Remplace le tracé précédent par une ligne droite sans smooth après 2 secondes."""
    now = pygame.time.get_ticks()

    for event in events:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if not getattr(event, "touch", False):
                # Ignore si le clic vise la barre d'outils
                if event.pos[1] > 66:
                    state["start_pos"] = event.pos
                    state["press_time"] = now
                    state["drawing"] = True
                    state["line_drawn"] = False
                    state["snapshot"] = surface.copy()

        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if not getattr(event, "touch", False):
                state["drawing"] = False
                state["snapshot"] = None

    if (
        state["drawing"]
        and not state["line_drawn"]
        and state["snapshot"] is not None
        and now - state["press_time"] >= 2000
        and state["start_pos"] == state["end_pos"]
    ):
        start_pos = state["start_pos"]
        end_pos = pygame.mouse.get_pos()

        # Annule ce qui a été tracé depuis le clic
        surface.blit(state["snapshot"], (0, 0))

        # Trace la ligne droite sans smooth
        draw_line_smooth(surface, start_pos, end_pos, color, radius, smooth=False)
        state["line_drawn"] = True

def draw_toolbar():
    """Dessine la barre d'outils en haut de l'écran."""
    pygame.draw.rect(screen, (235, 235, 235), (0, 0, WIDTH, 66))
    pygame.draw.line(screen, (200, 200, 200), (0, 66), (WIDTH, 66), 2)

    for rect, color in zip(color_rects, COLORS):
        pygame.draw.rect(screen, color, rect, border_radius=8)

        border_color = (
            (0, 120, 215) if color == current_color else (120, 120, 120)
        )
        border_width = 4 if color == current_color else 2

        pygame.draw.rect(
            screen,
            border_color,
            rect,
            width=border_width,
            border_radius=8,
        )

    for rect, size in zip(size_rects, BRUSH_SIZES):
        pygame.draw.rect(screen, (255, 255, 255), rect, border_radius=8)

        active = size == current_size
        border_color = (0, 120, 215) if active else (120, 120, 120)
        border_width = 4 if active else 2

        pygame.draw.rect(
            screen,
            border_color,
            rect,
            width=border_width,
            border_radius=8,
        )
        pygame.draw.circle(
            screen,
            current_color,
            rect.center,
            min(size // 2, 16),
        )

    pygame.draw.rect(screen, (240, 240, 240), clear_rect, border_radius=8)
    pygame.draw.rect(
        screen,
        (120, 120, 120),
        clear_rect,
        width=2,
        border_radius=8,
    )

    text = font.render("Effacer", True, (30, 30, 30))
    screen.blit(text, text.get_rect(center=clear_rect.center))


running = True

while running:
    # Récupérer une seule fois les événements de cette frame
    events = pygame.event.get()

    for event in events:
        if event.type == pygame.QUIT:
            running = False

        # Écran tactile
        elif event.type == pygame.FINGERDOWN:
            x = int(event.x * WIDTH)
            y = int(event.y * HEIGHT)
            start_stroke(("finger", event.finger_id), (x, y))

        elif event.type == pygame.FINGERMOTION:
            x = int(event.x * WIDTH)
            y = int(event.y * HEIGHT)
            move_stroke(("finger", event.finger_id), (x, y))

        elif event.type == pygame.FINGERUP:
            end_stroke(("finger", event.finger_id))

        # Souris
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if not getattr(event, "touch", False):
                start_stroke(("mouse", 0), event.pos)

        elif event.type == pygame.MOUSEMOTION and event.buttons[0]:
            if not getattr(event, "touch", False):
                move_stroke(("mouse", 0), event.pos)

        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if not getattr(event, "touch", False):
                end_stroke(("mouse", 0))

    # Appel une fois par frame, avec la liste d'événements de Pygame
    draw_strait_line(
        canvas,
        events,
        line_state,
        current_color,
        current_size,
    )

    screen.blit(canvas, (0, 0))
    draw_toolbar()

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
sys.exit()