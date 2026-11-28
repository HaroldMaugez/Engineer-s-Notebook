import asyncio
import sys
import pygame

from tools import (  # type: ignore
    DrawingAppState,
    draw_toolbar,
    end_stroke,
    move_stroke,
    start_stroke,
    undo_last_stroke,
)

WIDTH, HEIGHT = 2600, 1500
WEB_TOOLBAR_HEIGHT = 48
IS_WEB_DEMO = sys.platform == "emscripten"

if not IS_WEB_DEMO:
    from web_browser import EmbeddedBrowser  # type: ignore
else:
    EmbeddedBrowser = None  # type: ignore


class WebPanelState:
    """Etat de la barre de navigation affichee au-dessus du navigateur."""

    def __init__(self):
        self.active = False
        self.editing_url = False
        self.url = "https://duckduckgo.com/"
        self.error = ""
        self.touch_gestures = {}


def browser_controls(width):
    """Retourne les zones cliquables de la barre de navigation."""
    return {
        "back": pygame.Rect(8, 8, 32, 32),
        "forward": pygame.Rect(44, 8, 32, 32),
        "reload": pygame.Rect(80, 8, 32, 32),
        "url": pygame.Rect(120, 8, width - 260, 32),
        "go": pygame.Rect(width - 132, 8, 52, 32),
        "close": pygame.Rect(width - 72, 8, 64, 32),
    }


def open_web_panel(web_browser, panel):
    panel.active = True
    panel.editing_url = False
    panel.error = ""
    if IS_WEB_DEMO or web_browser is None:
        panel.error = "Demo en ligne : navigateur CEF desactive"
        return
    web_browser.show(panel.url)


def close_web_panel(web_browser, panel):
    panel.active = False
    panel.editing_url = False
    panel.touch_gestures.clear()
    pygame.key.stop_text_input()
    if IS_WEB_DEMO or web_browser is None:
        return
    web_browser.hide()


def navigate_web_panel(web_browser, panel):
    """Valide l'adresse avant de demander au navigateur de la charger."""
    if IS_WEB_DEMO or web_browser is None:
        panel.error = "Demo en ligne : navigation CEF indisponible"
        panel.editing_url = False
        pygame.key.stop_text_input()
        return

    try:
        panel.url = web_browser.navigate(panel.url)
        panel.error = ""
    except ValueError as error:
        panel.error = str(error)

    panel.editing_url = False
    pygame.key.stop_text_input()
    web_browser.set_focus(True)


def send_browser_key(web_browser, event, event_type):
    """Traduit une touche Pygame en evenement clavier CEF."""
    if IS_WEB_DEMO or web_browser is None:
        return

    key_map = {
        pygame.K_BACKSPACE: 8,
        pygame.K_TAB: 9,
        pygame.K_RETURN: 13,
        pygame.K_ESCAPE: 27,
        pygame.K_SPACE: 32,
        pygame.K_PAGEUP: 33,
        pygame.K_PAGEDOWN: 34,
        pygame.K_END: 35,
        pygame.K_HOME: 36,
        pygame.K_LEFT: 37,
        pygame.K_UP: 38,
        pygame.K_RIGHT: 39,
        pygame.K_DOWN: 40,
        pygame.K_INSERT: 45,
        pygame.K_DELETE: 46,
        pygame.K_LSHIFT: 16,
        pygame.K_RSHIFT: 16,
        pygame.K_LCTRL: 17,
        pygame.K_RCTRL: 17,
        pygame.K_LALT: 18,
        pygame.K_RALT: 18,
    }
    key_code = key_map.get(event.key)
    if key_code is None:
        key_name = pygame.key.name(event.key)
        if len(key_name) == 1 and key_name.isalpha():
            key_code = ord(key_name.upper())
        elif len(key_name) == 1 and key_name.isdigit():
            key_code = ord(key_name)
        else:
            return

    modifiers = 0
    if event.mod & pygame.KMOD_SHIFT:
        modifiers |= web_browser.cef.EVENTFLAG_SHIFT_DOWN
    if event.mod & pygame.KMOD_CTRL:
        modifiers |= web_browser.cef.EVENTFLAG_CONTROL_DOWN
    if event.mod & pygame.KMOD_ALT:
        modifiers |= web_browser.cef.EVENTFLAG_ALT_DOWN

    web_browser.send_key_event(
        {
            "type": event_type,
            "windows_key_code": key_code,
            "native_key_code": getattr(event, "scancode", 0),
            "modifiers": modifiers,
        }
    )


def process_web_event(event, web_browser, panel, controls):
    """Traite une entree du navigateur ou de sa barre de navigation."""
    if event.type == pygame.KEYDOWN:
        if panel.editing_url:
            if event.key == pygame.K_ESCAPE:
                panel.editing_url = False
                pygame.key.stop_text_input()
                if not IS_WEB_DEMO and web_browser is not None:
                    web_browser.set_focus(True)
            elif event.key == pygame.K_RETURN:
                navigate_web_panel(web_browser, panel)
            elif event.key == pygame.K_BACKSPACE:
                panel.url = panel.url[:-1]
                panel.error = ""
            elif event.key == pygame.K_a and event.mod & pygame.KMOD_CTRL:
                panel.url = ""
                panel.error = ""
            return

        if event.key == pygame.K_ESCAPE:
            close_web_panel(web_browser, panel)
        elif event.key == pygame.K_l and event.mod & pygame.KMOD_CTRL:
            panel.editing_url = True
            pygame.key.start_text_input()
            if not IS_WEB_DEMO and web_browser is not None:
                web_browser.set_focus(False)
        elif not IS_WEB_DEMO and web_browser is not None:
            send_browser_key(
                web_browser, event, web_browser.cef.KEYEVENT_RAWKEYDOWN
            )
        return

    if event.type == pygame.KEYUP and not panel.editing_url:
        if not IS_WEB_DEMO and web_browser is not None:
            send_browser_key(web_browser, event, web_browser.cef.KEYEVENT_KEYUP)
        return

    if event.type == pygame.TEXTINPUT:
        if panel.editing_url:
            panel.url += event.text
            panel.error = ""
        elif not IS_WEB_DEMO and web_browser is not None:
            web_browser.send_text_input(event.text)
        return

    if event.type == pygame.MOUSEBUTTONDOWN:
        if event.button == 1 and controls["back"].collidepoint(event.pos):
            if not IS_WEB_DEMO and web_browser is not None:
                web_browser.go_back()
        elif event.button == 1 and controls["forward"].collidepoint(event.pos):
            if not IS_WEB_DEMO and web_browser is not None:
                web_browser.go_forward()
        elif event.button == 1 and controls["reload"].collidepoint(event.pos):
            if not IS_WEB_DEMO and web_browser is not None:
                web_browser.reload()
        elif event.button == 1 and controls["url"].collidepoint(event.pos):
            panel.editing_url = True
            pygame.key.start_text_input()
            if not IS_WEB_DEMO and web_browser is not None:
                web_browser.set_focus(False)
        elif event.button == 1 and controls["go"].collidepoint(event.pos):
            navigate_web_panel(web_browser, panel)
        elif event.button == 1 and controls["close"].collidepoint(event.pos):
            close_web_panel(web_browser, panel)
        elif (
            event.pos[1] >= WEB_TOOLBAR_HEIGHT
            and not IS_WEB_DEMO
            and web_browser is not None
        ):
            web_browser.send_mouse_click(
                (event.pos[0], event.pos[1] - WEB_TOOLBAR_HEIGHT),
                event.button,
                False,
            )
        return

    if event.type == pygame.MOUSEBUTTONUP:
        if (
            event.pos[1] >= WEB_TOOLBAR_HEIGHT
            and not IS_WEB_DEMO
            and web_browser is not None
        ):
            web_browser.send_mouse_click(
                (event.pos[0], event.pos[1] - WEB_TOOLBAR_HEIGHT),
                event.button,
                True,
            )
        return

    if event.type == pygame.MOUSEMOTION:
        if (
            event.pos[1] >= WEB_TOOLBAR_HEIGHT
            and not IS_WEB_DEMO
            and web_browser is not None
        ):
            web_browser.send_mouse_move(
                (event.pos[0], event.pos[1] - WEB_TOOLBAR_HEIGHT)
            )
        return

    if event.type == pygame.MOUSEWHEEL:
        mouse_x, mouse_y = pygame.mouse.get_pos()
        if (
            mouse_y >= WEB_TOOLBAR_HEIGHT
            and not IS_WEB_DEMO
            and web_browser is not None
        ):
            web_browser.send_mouse_wheel(
                mouse_x,
                mouse_y - WEB_TOOLBAR_HEIGHT,
                event.x * 120,
                event.y * 120,
            )
        return

    if event.type == pygame.FINGERDOWN:
        pos = (
            max(0, min(WIDTH - 1, round(event.x * WIDTH))),
            max(0, min(HEIGHT - 1, round(event.y * HEIGHT))),
        )
        if pos[1] < WEB_TOOLBAR_HEIGHT:
            mouse_event = pygame.event.Event(
                pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1}
            )
            process_web_event(mouse_event, web_browser, panel, controls)
        elif not IS_WEB_DEMO and web_browser is not None:
            web_browser.send_mouse_move(
                (pos[0], pos[1] - WEB_TOOLBAR_HEIGHT)
            )
            panel.touch_gestures[event.finger_id] = {
                "start": pos,
                "last": pos,
                "mode": "pending",
            }
        return

    if event.type == pygame.FINGERMOTION:
        if IS_WEB_DEMO or web_browser is None:
            return
        pos = (
            max(0, min(WIDTH - 1, round(event.x * WIDTH))),
            max(0, min(HEIGHT - 1, round(event.y * HEIGHT))),
        )
        gesture = panel.touch_gestures.get(event.finger_id)
        if gesture is None:
            return

        start = gesture["start"]
        previous = gesture["last"]
        if gesture["mode"] == "pending":
            delta_x = pos[0] - start[0]
            delta_y = pos[1] - start[1]
            if max(abs(delta_x), abs(delta_y)) < 8:
                gesture["last"] = pos
                return
            if abs(delta_y) > abs(delta_x):
                gesture["mode"] = "scroll"
                web_browser.send_mouse_wheel(
                    pos[0],
                    max(0, pos[1] - WEB_TOOLBAR_HEIGHT),
                    0,
                    round(-delta_y * 1.2),
                )
            else:
                gesture["mode"] = "drag"
                web_browser.send_mouse_click(
                    (start[0], start[1] - WEB_TOOLBAR_HEIGHT), 1, False
                )
                web_browser.send_mouse_move(
                    (pos[0], max(0, pos[1] - WEB_TOOLBAR_HEIGHT))
                )
        elif gesture["mode"] == "scroll":
            web_browser.send_mouse_wheel(
                pos[0],
                max(0, pos[1] - WEB_TOOLBAR_HEIGHT),
                0,
                round((previous[1] - pos[1]) * 1.2),
            )
        else:
            web_browser.send_mouse_move(
                (pos[0], max(0, pos[1] - WEB_TOOLBAR_HEIGHT))
            )
        gesture["last"] = pos
        return

    if event.type == pygame.FINGERUP:
        if IS_WEB_DEMO or web_browser is None:
            return
        pos = (
            max(0, min(WIDTH - 1, round(event.x * WIDTH))),
            max(0, min(HEIGHT - 1, round(event.y * HEIGHT))),
        )
        gesture = panel.touch_gestures.pop(event.finger_id, None)
        if gesture is not None and gesture["mode"] == "pending":
            click_pos = gesture["start"]
            web_browser.send_mouse_click(
                (click_pos[0], click_pos[1] - WEB_TOOLBAR_HEIGHT), 1, False
            )
            web_browser.send_mouse_click(
                (pos[0], max(0, pos[1] - WEB_TOOLBAR_HEIGHT)), 1, True
            )
        elif gesture is not None and gesture["mode"] == "drag":
            web_browser.send_mouse_click(
                (pos[0], max(0, pos[1] - WEB_TOOLBAR_HEIGHT)), 1, True
            )


def draw_web_toolbar(screen, panel, controls, font):
    """Dessine les commandes du navigateur."""
    pygame.draw.rect(screen, (235, 235, 235), (0, 0, WIDTH, WEB_TOOLBAR_HEIGHT))
    for key, label in (
        ("back", "<"),
        ("forward", ">"),
        ("reload", "R"),
        ("go", "Aller"),
        ("close", "Canvas"),
    ):
        rect = controls[key]
        pygame.draw.rect(screen, (245, 245, 245), rect, border_radius=5)
        pygame.draw.rect(screen, (130, 130, 130), rect, 1, border_radius=5)
        text = font.render(label, True, (30, 30, 30))
        screen.blit(text, text.get_rect(center=rect.center))

    url_rect = controls["url"]
    pygame.draw.rect(screen, (255, 255, 255), url_rect, border_radius=5)
    pygame.draw.rect(
        screen,
        (0, 120, 215)
        if panel.editing_url
        else (200, 50, 50)
        if panel.error
        else (130, 130, 130),
        url_rect,
        2 if panel.editing_url else 1,
        border_radius=5,
    )
    visible_url = panel.url[-70:]
    if panel.editing_url:
        visible_url += "|"
    text_color = (180, 30, 30) if panel.error else (30, 30, 30)
    text = font.render(visible_url, True, text_color)
    screen.blit(text, (url_rect.x + 7, url_rect.y + 7))


def render_web_frame(screen, web_browser, panel, controls, font):
    """Affiche la page web au-dessus de la barre, sans toucher au canvas."""
    screen.fill((255, 255, 255))
    draw_web_toolbar(screen, panel, controls, font)
    if IS_WEB_DEMO or web_browser is None:
        demo_text = font.render(
            "Mode demo en ligne actif : clique sur 'Canvas' pour dessiner.",
            True,
            (80, 80, 80),
        )
        screen.blit(demo_text, (12, WEB_TOOLBAR_HEIGHT + 36))
    else:
        browser_surface = web_browser.get_surface()
        if browser_surface is not None:
            screen.blit(browser_surface, (0, WEB_TOOLBAR_HEIGHT))
        else:
            loading_text = font.render("Chargement...", True, (80, 80, 80))
            screen.blit(loading_text, (12, WEB_TOOLBAR_HEIGHT + 12))
    if panel.error:
        error_text = font.render(panel.error, True, (180, 30, 30))
        screen.blit(error_text, (8, WEB_TOOLBAR_HEIGHT + 8))
    pygame.display.flip()


def finger_position(state, event):
    """Convertit les coordonnées tactiles normalisées en pixels du canvas."""
    x = round(event.x * (state.width - 1))
    y = round(event.y * (state.height - 1))
    return (
        max(0, min(state.width - 1, x)),
        max(0, min(state.height - 1, y)),
    )


def is_touch_generated_mouse_event(event):
    """Indique si un événement souris a été émis par un écran tactile."""
    return bool(getattr(event, "touch", False))


def process_events(state, events, web_browser, panel, controls):
    """Traite la fermeture, le tactile et la souris ; retourne False si on quitte."""
    for event in events:
        if event.type == pygame.QUIT:
            return False

        if event.type in (
            pygame.MOUSEBUTTONDOWN,
            pygame.MOUSEMOTION,
            pygame.MOUSEBUTTONUP,
        ) and is_touch_generated_mouse_event(event):
            continue

        if panel.active:
            process_web_event(event, web_browser, panel, controls)
            continue

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_z and event.mod & pygame.KMOD_CTRL:
                undo_last_stroke(state)
            continue

        if event.type == pygame.FINGERDOWN:
            pos = finger_position(state, event)
            if state.web_rect.collidepoint(pos):
                open_web_panel(web_browser, panel)
            else:
                start_stroke(state, ("finger", event.finger_id), pos)

        elif event.type == pygame.FINGERMOTION:
            pos = finger_position(state, event)
            move_stroke(state, ("finger", event.finger_id), pos)

        elif event.type == pygame.FINGERUP:
            pos = finger_position(state, event)
            end_stroke(state, ("finger", event.finger_id), pos)

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if state.web_rect.collidepoint(event.pos):
                open_web_panel(web_browser, panel)
            else:
                start_stroke(state, ("mouse", 0), event.pos)

        elif event.type == pygame.MOUSEMOTION and event.buttons[0]:
            move_stroke(state, ("mouse", 0), event.pos)

        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            end_stroke(state, ("mouse", 0), event.pos)

    return True


def render_frame(screen, state):
    """Compose la frame finale et met à jour l'affichage."""
    screen.blit(state.canvas, (0, 0))
    draw_toolbar(screen, state)
    pygame.display.flip()


async def main():
    pygame.init()
    web_browser = (
        None
        if IS_WEB_DEMO or EmbeddedBrowser is None
        else EmbeddedBrowser(WIDTH, HEIGHT - WEB_TOOLBAR_HEIGHT)
    )
    try:
        screen = pygame.display.set_mode((WIDTH, HEIGHT))
        if not IS_WEB_DEMO and web_browser is not None:
            window_handle = pygame.display.get_wm_info().get("window", 0)
            web_browser.set_parent_window(window_handle)
        pygame.display.set_caption("Dessin")
        clock = pygame.time.Clock()
        state = DrawingAppState(WIDTH, HEIGHT)
        panel = WebPanelState()
        controls = browser_controls(WIDTH)
        font = pygame.font.SysFont(None, 22)

        running = True
        while running:
            if not IS_WEB_DEMO and web_browser is not None:
                web_browser.pump_messages()
            events = pygame.event.get()
            running = process_events(
                state, events, web_browser, panel, controls
            )
            if panel.active:
                if not IS_WEB_DEMO and web_browser is not None:
                    panel.url = (
                        panel.url
                        if panel.editing_url
                        else web_browser.current_url() or panel.url
                    )
                render_web_frame(screen, web_browser, panel, controls, font)
            else:
                render_frame(screen, state)
            await asyncio.sleep(0)
            clock.tick(60)
    finally:
        try:
            if not IS_WEB_DEMO and web_browser is not None:
                web_browser.shutdown()
        finally:
            pygame.quit()

    if not IS_WEB_DEMO:
        sys.exit()


if __name__ == "__main__":
    asyncio.run(main())