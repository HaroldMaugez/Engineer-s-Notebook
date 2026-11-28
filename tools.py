import math

import pygame

DEFAULT_COLOR = (20, 20, 20)
COLORS = [
    (149, 0, 255),
    (67, 0, 255),
    (0, 55, 255),
    (0, 82, 255),
    (0, 106, 255),
    (0, 129, 255),
    (0, 152, 255),
    (0, 175, 255),
    (0, 199, 255),
    (0, 224, 255),
    (0, 250, 255),
    (0, 255, 227),
    (0, 255, 193),
    (0, 255, 158),
    (0, 255, 121),
    (0, 255, 78),
    (89, 255, 0),
    (155, 255, 0),
    (204, 255, 0),
    (248, 255, 0),
    (255, 227, 0),
    (255, 196, 0),
    (255, 165, 0),
    (255, 133, 0),
    (255, 97, 0),
    (255, 0, 0),
    (20, 20, 20),
    (100, 100, 100),
    (180, 180, 180),
    (255, 255, 255),
]
COLOR_COLUMNS = 45
COLOR_SWATCH_WIDTH = 30
COLOR_SWATCH_HEIGHT = 33

BRUSH_SIZES = [1, 3, 6, 14]
TOOLBAR_HEIGHT = 66


class DrawingAppState:
    """Regroupe l'état du pinceau, des traits et de l'historique du canvas."""

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.canvas = pygame.Surface((width, height))
        self.canvas.fill((255, 255, 255))

        self.current_color = DEFAULT_COLOR
        self.current_size = BRUSH_SIZES[0]
        self.active_strokes = {}
        self.stroke_points = {}
        self.stroke_snapshots = {}
        self.stroke_group_snapshot = None
        self.stroke_group_had_overlap = False
        self.undo_stack = []
        self.last_detected_shape = None

        self.color_rects = []
        for index in range(len(COLORS)):
            row, column = divmod(index, COLOR_COLUMNS)
            if row % 2:
                column = COLOR_COLUMNS - 1 - column
            self.color_rects.append(
                pygame.Rect(8 + column * 30, 25,
                            COLOR_SWATCH_WIDTH, COLOR_SWATCH_HEIGHT)
            )
        self.size_rects = [
            pygame.Rect(1200 + i * 42, 25, 36, 38)
            for i in range(len(BRUSH_SIZES))
        ]
        self.web_rect = pygame.Rect(width - 90, 25, 82, 38)
        self.undo_rect = pygame.Rect(self.web_rect.left - 160, 25, 150, 38)
        self.clear_rect = pygame.Rect(self.undo_rect.left - 88, 25, 80, 38)
        self.font = pygame.font.SysFont(None, 26)

    def clear_canvas(self):
        """Efface entièrement la zone de dessin."""
        self.undo_stack.append(self.canvas.copy())
        self.canvas.fill((255, 255, 255))

def draw_line_smooth(surface, start, end, color, radius, smooth=True):
    """Trace un segment épais avec ou sans extrémités arrondies."""
    if start == end:
        if smooth:
            pygame.draw.circle(surface, color, start, radius)
        return

    pygame.draw.line(surface, color, start, end, radius * 2)
    if smooth:
        pygame.draw.circle(surface, color, start, radius)
        pygame.draw.circle(surface, color, end, radius)


def handle_ui_press(state, pos):
    """Gère un clic/appui sur la barre d'outils ; retourne True si intercepté."""
    for rect, color in zip(state.color_rects, COLORS):
        if rect.collidepoint(pos):
            state.current_color = color
            return True

    for rect, size in zip(state.size_rects, BRUSH_SIZES):
        if rect.collidepoint(pos):
            state.current_size = size
            return True

    if state.clear_rect.collidepoint(pos):
        state.clear_canvas()
        return True

    if state.undo_rect.collidepoint(pos):
        undo_last_stroke(state)
        return True

    return False


def undo_last_stroke(state):
    """Restaure le canvas précédent."""
    if state.undo_stack:
        state.canvas.blit(state.undo_stack.pop(), (0, 0))


def start_stroke(state, stroke_key, pos):
    """Démarre un trait libre (souris ou doigt) hors barre d'outils."""
    if handle_ui_press(state, pos):# verifier si on a appuyé sur un bouton de la barre d'outils
        return
    if pos[1] < TOOLBAR_HEIGHT:
        return
    if not state.active_strokes:
        state.stroke_group_snapshot = state.canvas.copy()
        state.stroke_group_had_overlap = False
    else:
        state.stroke_group_had_overlap = True

    state.active_strokes[stroke_key] = pos
    state.stroke_points[stroke_key] = [pos]
    state.stroke_snapshots[stroke_key] = state.canvas.copy()
    draw_line_smooth(
        state.canvas, pos, pos, state.current_color, state.current_size
    )


def move_stroke(state, stroke_key, pos):
    """Prolonge un trait libre actif."""
    previous_pos = state.active_strokes.get(stroke_key)
    if previous_pos is None or pos == previous_pos:
        return
    draw_line_smooth(
        state.canvas, previous_pos, pos, state.current_color, state.current_size
    )
    state.active_strokes[stroke_key] = pos
    state.stroke_points.setdefault(stroke_key, [previous_pos]).append(pos)


def distance(point_a, point_b):
    """Calcule la distance entre deux points."""
    return math.hypot(point_b[0] - point_a[0], point_b[1] - point_a[1])


def median_value(values):
    """Calcule la mediane sans dependance a un module externe."""
    ordered_values = sorted(values)
    middle = len(ordered_values) // 2
    if len(ordered_values) % 2:
        return ordered_values[middle]
    return (ordered_values[middle - 1] + ordered_values[middle]) / 2


def perpendicular_distance(point, start, end):
    """Calcule la distance d'un point à un segment."""
    segment_x = end[0] - start[0]
    segment_y = end[1] - start[1]
    segment_length_squared = segment_x * segment_x + segment_y * segment_y

    if segment_length_squared == 0:
        return distance(point, start)

    t = (
        (point[0] - start[0]) * segment_x
        + (point[1] - start[1]) * segment_y
    ) / segment_length_squared
    t = max(0, min(1, t))
    projection = (
        start[0] + t * segment_x,
        start[1] + t * segment_y,
    )
    return distance(point, projection)


def simplify_points(points, epsilon=12):
    """Simplifie un trait en conservant les changements de direction importants."""
    if len(points) < 3:
        return points

    start = points[0]
    end = points[-1]
    farthest_index = 0
    farthest_distance = 0

    for index in range(1, len(points) - 1):
        current_distance = perpendicular_distance(points[index], start, end)
        if current_distance > farthest_distance:
            farthest_index = index
            farthest_distance = current_distance

    if farthest_distance > epsilon:
        left = simplify_points(points[:farthest_index + 1], epsilon)
        right = simplify_points(points[farthest_index:], epsilon)
        return left[:-1] + right
    
    return [start, end]


def polygon_area(points):
    """Calcule l'aire absolue d'un polygone."""
    area = 0
    for index in range(len(points)):
        next_index = (index + 1) % len(points)
        area += (
            points[index][0] * points[next_index][1]
            - points[next_index][0] * points[index][1]
        )
    return abs(area) / 2


def point_center(points):
    """Calcule le centre moyen des points."""
    return (
        sum(point[0] for point in points) / len(points),
        sum(point[1] for point in points) / len(points),
    )


def is_closed_shape(points):
    """Indique si le début et la fin du trait sont suffisamment proches."""
    if len(points) < 3:
        return False
    bounding_width = (
        max(point[0] for point in points) - min(point[0] for point in points)
    )
    bounding_height = (
        max(point[1] for point in points) - min(point[1] for point in points)
    )
    shape_size = max(bounding_width, bounding_height)
    if shape_size < 20:
        return False
    threshold = max(30, shape_size * 0.25)
    return distance(points[0], points[-1]) <= threshold


def is_straight_line(points):
    """Détecte un trait assez long et proche du segment entre ses extrémités."""
    if len(points) < 2:
        return False

    start = points[0]
    end = points[-1]
    chord_length = distance(start, end)
    if chord_length < 40:
        return False

    path_length = sum(
        distance(points[index], points[index + 1])
        for index in range(len(points) - 1)
    )
    if path_length / chord_length > 1.12:
        return False

    max_deviation = 0
    if len(points) > 2:
        max_deviation = max(
            perpendicular_distance(point, start, end)
            for point in points[1:-1]
        )

    tolerance = max(6, min(18, chord_length * 0.04))
    return max_deviation <= tolerance


def smooth_closed_points(points):
    """Lisse légèrement le tracé pour réduire les tremblements du doigt."""
    ellipse_points = list(points[:-1])
    if len(ellipse_points) < 12:
        return ellipse_points

    smoothed_points = []
    for index in range(len(ellipse_points)):
        neighbors = [
            ellipse_points[(index + offset) % len(ellipse_points)]
            for offset in (-2, -1, 0, 1, 2)
        ]
        smoothed_points.append(
            (
                sum(point[0] for point in neighbors) / len(neighbors),
                sum(point[1] for point in neighbors) / len(neighbors),
            )
        )
    return smoothed_points


def polygon_circularity(points, epsilon):
    """Calcule l'indice de circularité du contour simplifié."""
    outline = points + [points[0]]
    outline = simplify_points(outline, epsilon)
    if len(outline) > 1 and distance(outline[0], outline[-1]) < 1:
        outline = outline[:-1]
    if len(outline) < 5:
        return None

    perimeter = sum(
        distance(outline[index], outline[(index + 1) % len(outline)])
        for index in range(len(outline))
    )
    if perimeter == 0:
        return None
    return 4 * math.pi * polygon_area(outline) / (perimeter * perimeter)


def ellipse_aspect_ratio(points):
    """Retourne le rapport d'une ellipse ajustée, sinon None."""
    if len(points) < 6:
        return None

    ellipse_points = smooth_closed_points(points)

    width = max(point[0] for point in ellipse_points) - min(
        point[0] for point in ellipse_points
    )
    height = max(point[1] for point in ellipse_points) - min(
        point[1] for point in ellipse_points
    )
    shape_size = max(width, height)
    if min(width, height) == 0:
        return None
    ratio = min(width, height) / shape_size
    if min(width, height) / 2 < 25 or ratio < 0.35:
        return None

    epsilon = max(3, min(12, shape_size * 0.06))
    circularity = polygon_circularity(ellipse_points, epsilon)
    if circularity is None:
        return None

    center = (
        (
            min(point[0] for point in ellipse_points)
            + max(point[0] for point in ellipse_points)
        )
        / 2,
        (
            min(point[1] for point in ellipse_points)
            + max(point[1] for point in ellipse_points)
        )
        / 2,
    )

    radius_x = width / 2
    radius_y = height / 2
    normalized_radii = [
        math.hypot(
            (point[0] - center[0]) / radius_x,
            (point[1] - center[1]) / radius_y,
        )
        for point in ellipse_points
    ]
    typical_radius = median_value(normalized_radii)
    if typical_radius == 0:
        return None

    deviation = sum(
        abs(radius - typical_radius) for radius in normalized_radii
    ) / len(normalized_radii)
    relative_deviation = deviation / typical_radius

    ellipse_h = ((1 - ratio) / (1 + ratio)) ** 2
    expected_perimeter = math.pi * (1 + ratio) * (
        1 + 3 * ellipse_h / (10 + math.sqrt(4 - 3 * ellipse_h))
    )
    expected_circularity = 4 * math.pi**2 * ratio / expected_perimeter**2

    if (
        circularity < expected_circularity * 0.88
        or relative_deviation >= 0.20
    ):
        return None
    return ratio


def simplified_shape_corners(points):
    """Réduit un tracé fermé à ses coins principaux."""
    bounds = pygame.Rect(
        min(point[0] for point in points),
        min(point[1] for point in points),
        max(point[0] for point in points) - min(point[0] for point in points),
        max(point[1] for point in points) - min(point[1] for point in points),
    )
    shape_size = max(bounds.width, bounds.height)
    epsilon = max(12, min(30, shape_size * 0.09))
    closed_points = list(points)
    if distance(closed_points[0], closed_points[-1]) <= max(30, shape_size * 0.25):
        closed_points[-1] = closed_points[0]

    corners = simplify_points(closed_points, epsilon)
    if len(corners) > 1 and distance(corners[0], corners[-1]) <= epsilon:
        corners = corners[:-1]

    while len(corners) > 4:
        angles = [
            interior_angle(
                corners[(index - 1) % len(corners)],
                corners[index],
                corners[(index + 1) % len(corners)],
            )
            for index in range(len(corners))
        ]
        almost_straight_index = max(range(len(angles)), key=angles.__getitem__)
        if angles[almost_straight_index] < 165:
            break
        corners.pop(almost_straight_index)

    return corners


def interior_angle(a, vertex, c):
    """Calcule l'angle en degrees entre les segments vertex-a et vertex-c."""
    vector_a = (a[0] - vertex[0], a[1] - vertex[1])
    vector_c = (c[0] - vertex[0], c[1] - vertex[1])
    dot_product = vector_a[0] * vector_c[0] + vector_a[1] * vector_c[1]
    norms = math.hypot(*vector_a) * math.hypot(*vector_c)
    if norms == 0:
        return 0
    cosine = max(-1, min(1, dot_product / norms))
    return math.degrees(math.acos(cosine))


def recognize_shape(points):
    """Reconnaît une ligne, un cercle, un ovale, un triangle ou un quadrilatère."""
    if is_straight_line(points):
        return "ligne droite"
    if not is_closed_shape(points):
        return "non ferme"
    aspect_ratio = ellipse_aspect_ratio(points)
    if aspect_ratio is not None:
        return "cercle" if aspect_ratio >= 0.90 else "ovale"

    corners = simplified_shape_corners(points)

    if len(corners) == 3:
        if polygon_area(corners) > 300:
            return "triangle"
        return "forme inconnue"
    elif len(corners) == 4:
        if polygon_area(corners) <= 300:
            return "forme inconnue"

        sides = [
            distance(corners[index], corners[(index + 1) % 4])
            for index in range(4)
        ]
        average_side = sum(sides) / 4
        side_error = sum(abs(side - average_side) for side in sides) / average_side

        angles = [
            interior_angle(
                corners[(index - 1) % 4],
                corners[index],
                corners[(index + 1) % 4],
            )
            for index in range(4)
        ]
        right_angle_error = sum(abs(angle - 90) for angle in angles) / 4

        if side_error < 0.35 and right_angle_error < 15:
            return "carre"
        return "losange"

    return "forme inconnue"


def end_stroke(state, stroke_key, pos=None):
    """Termine un trait libre."""
    points = state.stroke_points.pop(stroke_key, [])
    snapshot = state.stroke_snapshots.pop(stroke_key, None)
    state.active_strokes.pop(stroke_key, None)

    if snapshot is None:
        return
    if pos is not None and (not points or points[-1] != pos):
        points.append(pos)

    state.last_detected_shape = recognize_shape(points)
    if len(points) >= 2:
        print("Forme détectée :", state.last_detected_shape)

    if state.active_strokes:
        return

    # Restoring a shared snapshot could erase another finger's in-progress stroke.
    if not state.stroke_group_had_overlap:
        draw_recognized_shape(
            state.canvas,
            snapshot,
            points,
            state.last_detected_shape,
            state.current_color,
            state.current_size,
        )

    undo_snapshot = state.stroke_group_snapshot
    if undo_snapshot is None:
        undo_snapshot = snapshot
    state.undo_stack.append(undo_snapshot)
    state.stroke_group_snapshot = None
    state.stroke_group_had_overlap = False


def draw_recognized_shape(surface, snapshot, points, shape, color, radius):
    """Efface le tracé brouillon et dessine une forme reconnue proprement."""
    if shape not in (
        "ligne droite",
        "cercle",
        "ovale",
        "triangle",
        "carre",
        "losange",
    ):
        return

    surface.blit(snapshot, (0, 0))

    if shape == "ligne droite":
        draw_line_smooth(surface, points[0], points[-1], color, radius)
        return

    if shape in ("cercle", "ovale"):
        left = min(point[0] for point in points)
        right = max(point[0] for point in points)
        top = min(point[1] for point in points)
        bottom = max(point[1] for point in points)
        width = right - left
        height = bottom - top
        if shape == "cercle":
            diameter = max(width, height)
            left = (left + right - diameter) / 2
            top = (top + bottom - diameter) / 2
            width = height = diameter
        rect = pygame.Rect(round(left), round(top), round(width), round(height))
        pygame.draw.ellipse(surface, color, rect, width=max(1, radius))
        return

    corners = simplified_shape_corners(points)

    if shape == "triangle" and len(corners) >= 3:
        pygame.draw.polygon(surface, color, corners[:3], width=max(1, radius))
    elif shape in ("carre", "losange") and len(corners) >= 4:
        pygame.draw.polygon(surface, color, corners[:4], width=max(1, radius))


def draw_toolbar(screen, state):
    """Affiche les sélecteurs de couleur, de taille et le bouton Effacer."""
    pygame.draw.rect(screen, (235, 235, 235), (0, 0, state.width, TOOLBAR_HEIGHT))
    pygame.draw.line(
        screen, (200, 200, 200), (0, TOOLBAR_HEIGHT), (state.width, TOOLBAR_HEIGHT), 2
    )

    for rect, color in zip(state.color_rects, COLORS):
        pygame.draw.rect(screen, color, rect, border_radius=4)
        is_active = color == state.current_color
        pygame.draw.rect(
            screen,
            (0, 120, 215) if is_active else (120, 120, 120),
            rect,
            width=3 if is_active else 1,
            border_radius=4,
        )

    for rect, size in zip(state.size_rects, BRUSH_SIZES):
        pygame.draw.rect(screen, (255, 255, 255), rect, border_radius=8)
        is_active = size == state.current_size
        pygame.draw.rect(
            screen,
            (0, 120, 215) if is_active else (120, 120, 120),
            rect,
            width=4 if is_active else 2,
            border_radius=8,
        )
        pygame.draw.circle(
            screen, state.current_color, rect.center, min(size // 2, 16)
        )

    pygame.draw.rect(screen, (240, 240, 240), state.clear_rect, border_radius=8)
    pygame.draw.rect(
        screen, (120, 120, 120), state.clear_rect, width=2, border_radius=8
    )
    label = state.font.render("Effacer", True, (30, 30, 30))
    screen.blit(label, label.get_rect(center=state.clear_rect.center))

    pygame.draw.rect(screen, (240, 240, 240), state.undo_rect, border_radius=8)
    pygame.draw.rect(
        screen, (120, 120, 120), state.undo_rect, width=2, border_radius=8
    )
    label = state.font.render("Annuler (Ctrl+Z)", True, (30, 30, 30))
    screen.blit(label, label.get_rect(center=state.undo_rect.center))

    pygame.draw.rect(screen, (240, 240, 240), state.web_rect, border_radius=8)
    pygame.draw.rect(
        screen, (120, 120, 120), state.web_rect, width=2, border_radius=8
    )
    label = state.font.render("Web", True, (30, 30, 30))
    screen.blit(label, label.get_rect(center=state.web_rect.center))