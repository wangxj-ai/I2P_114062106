# src/core/navigation_manager.py
from __future__ import annotations

import pygame as pg
from collections import deque
from dataclasses import dataclass
from typing import Callable, List, Tuple, Optional

from src.utils import GameSettings, Position, Logger


GridPos = Tuple[int, int]


@dataclass
class Place:
    name: str
    grid_pos: GridPos


class TextButton:
    def __init__(
        self,
        rect: pg.Rect,
        text: str,
        font: pg.font.Font,
        on_click: Callable[[], None],
        bg_color=(30, 30, 30),
        hover_color=(70, 70, 70),
        text_color=(255, 255, 255)
    ):
        self.rect = rect
        self.text = text
        self.font = font
        self.on_click = on_click
        self.bg_color = bg_color
        self.hover_color = hover_color
        self.text_color = text_color

        self._hover = False
        self._last_mouse_down = False

    def update(self, dt: float):
        mx, my = pg.mouse.get_pos()
        self._hover = self.rect.collidepoint(mx, my)

        mouse_down = pg.mouse.get_pressed()[0]
        # 左鍵剛按下（edge trigger）
        if self._hover and mouse_down and not self._last_mouse_down:
            self.on_click()

        self._last_mouse_down = mouse_down

    def draw(self, screen: pg.Surface):
        color = self.hover_color if self._hover else self.bg_color
        pg.draw.rect(screen, color, self.rect, border_radius=6)
        pg.draw.rect(screen, (200, 200, 200), self.rect, 2, border_radius=6)

        surf = self.font.render(self.text, True, self.text_color)
        screen.blit(surf, surf.get_rect(center=self.rect.center))


class NavigationManager:
    
    def __init__(
        self,
        game_manager,
        places: List[dict],
        show_path: bool = True,
        auto_move: bool = True,
    ):
        self.game_manager = game_manager
        self.show_path = show_path
        self.auto_move = auto_move

        # 面板顯示狀態
        self.visible = False
        self.font = pg.font.SysFont("arial", 20)

        # places
        self.set_places(places)

        # UI buttons
        self.buttons: List[TextButton] = []
        self._build_buttons()

        # navigation state
        self.path: List[GridPos] = []
        self.path_i: int = 0
        self.selected: Optional[Place] = None

        # auto move speed
        self.auto_speed = 6.0  # 每秒走幾格
        self._acc = 0.0

        # toggle key edge
        self._last_n_down = False

    def set_places(self, places: List[dict]):
        
        self.places: List[Place] = []
        for p in places:
            gp = p.get("grid_pos", [0, 0])
            gx, gy = int(gp[0]), int(gp[1])
            self.places.append(Place(p["name"], (gx, gy)))

        # 若按鈕已存在，重建
        if hasattr(self, "buttons"):
            self._build_buttons()

    def toggle(self):
        self.visible = not self.visible
        if self.visible:
            # 面板剛打開時，避免 last_mouse_down 卡住
            for b in self.buttons:
                b._last_mouse_down = False

    def open(self):
        self.visible = True

    def close(self):
        self.visible = False

    def _build_buttons(self):
        self.buttons.clear()

        start_x, start_y = 20, 250 #
        w, h = 170, 36
        gap = 8

        for i, pl in enumerate(self.places):
            rect = pg.Rect(start_x, start_y + i * (h + gap), w, h)
            btn = TextButton(
                rect=rect,
                text=pl.name,
                font=self.font,
                on_click=lambda place=pl: self.start_navigation(place)
            )
            self.buttons.append(btn)

  
    def is_walkable(self, gx: int, gy: int) -> bool:
        """
        用你們 Map 的真正碰撞 API：current_map.check_collision(rect)
        BFS 跟玩家走路規則一致，不會穿牆
        """
        current_map = self.game_manager.current_map
        tile = GameSettings.TILE_SIZE

        # bounds（如果 Map 有 width/height）
        mw = getattr(current_map, "width", None)
        mh = getattr(current_map, "height", None)
        if mw is not None and mh is not None:
            if gx < 0 or gy < 0 or gx >= mw or gy >= mh:
                return False

        # 這格對應的世界矩形
        cell_rect = pg.Rect(gx * tile, gy * tile, tile, tile)

        # 只要 map 判定會撞牆 => 不能走
        if self.game_manager.check_collision(cell_rect):
            return False

        return True

    def bfs_path(self, start: GridPos, goal: GridPos) -> List[GridPos]:
        q = deque([start])
        prev = {start: None}

        while q:
            x, y = q.popleft()
            if (x, y) == goal:
                break

            for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                nx, ny = x + dx, y + dy
                if (nx, ny) not in prev and self.is_walkable(nx, ny):
                    prev[(nx, ny)] = (x, y)
                    q.append((nx, ny))

        if goal not in prev:
            return []

        path: List[GridPos] = []
        cur = goal
        while cur is not None:
            path.append(cur)
            cur = prev[cur]
        path.reverse()
        return path

    def get_player_grid(self) -> GridPos:
        player = self.game_manager.player
        tile = GameSettings.TILE_SIZE
        return (int(player.position.x // tile), int(player.position.y // tile))

    def move_player_to_grid(self, gx: int, gy: int):
        """
        三層 fallback：
        1) player.set_grid_pos 存在就用
        2) player.try_move(dx,dy) 存在就用
        3) 直接改 position + rect
        """
        player = self.game_manager.player
        tile = GameSettings.TILE_SIZE

        if hasattr(player, "set_grid_pos"):
            player.set_grid_pos((gx, gy))
            return

        if hasattr(player, "try_move"):
            cx, cy = self.get_player_grid()
            dx, dy = gx - cx, gy - cy
            player.try_move(dx, dy)
            return

        player.position = Position(gx * tile, gy * tile)
        if hasattr(player, "animation") and hasattr(player.animation, "rect"):
            player.animation.rect.topleft = (gx * tile, gy * tile)

    def start_navigation(self, place: Place):
        if not self.game_manager.player:
            return

        self.selected = place
        start = self.get_player_grid()
        goal = place.grid_pos

        self.path = self.bfs_path(start, goal)
        self.path_i = 0
        self._acc = 0.0

        if not self.path:
            Logger.info("[Navigation] No path found.")
        else:
            Logger.info(f"[Navigation] Path length = {len(self.path)}")
            self.visible = False  # 點了就收起面板（不想收就註解這行）

    def clear_path(self):
        self.path.clear()
        self.path_i = 0

    def update(self, dt: float):

        # UI
        if self.visible:
            for b in self.buttons:
                b.update(dt)

        # auto move
        if self.auto_move and self.path and self.game_manager.player:
            self._acc += dt
            step_t = 1.0 / self.auto_speed

            while self._acc >= step_t and self.path_i < len(self.path):
                self._acc -= step_t

                gx, gy = self.path[self.path_i]
                self.path_i += 1
                self.move_player_to_grid(gx, gy)

            if self.path_i >= len(self.path):
                self.clear_path()

    def draw(self, screen: pg.Surface):
        # 1) place list panel
        if self.visible:
            panel_h = 50 + len(self.buttons) * 44
            panel_rect = pg.Rect(10, 220, 200, panel_h)

            pg.draw.rect(screen, (0, 0, 0), panel_rect, border_radius=8)
            pg.draw.rect(screen, (200, 200, 200), panel_rect, 2, border_radius=8)

            title = self.font.render("Navigate to:", True, (255, 255, 255))
            screen.blit(title, (20, 228))

            for b in self.buttons:
                b.draw(screen)

        # 2) path dots
        if self.show_path and self.path and self.game_manager.player:
            cam = self.game_manager.player.camera
            tile = GameSettings.TILE_SIZE

            for (gx, gy) in self.path:
                world_x = gx * tile + tile // 2
                world_y = gy * tile + tile // 2
                pos = cam.transform_position_as_position(
                    Position(world_x, world_y)
                )
                pg.draw.circle(
                    screen,
                    (255, 255, 0),
                    (int(pos.x), int(pos.y)),
                    5
                )
