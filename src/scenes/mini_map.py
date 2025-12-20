import pygame as pg
from src.utils import Position


class MiniMap:
    def __init__(
        self,
        map_surface: pg.Surface,
        scale: float = 0.18,
        pos: tuple[int, int] = (10, 10),
    ):
        self.scale = scale
        self.pos = pos
        self.padding = 4
        
        # 初始化底圖
        self.set_map_surface(map_surface)

    def set_map_surface(self, map_surface: pg.Surface):
        """當地圖改變時，更新 minimap 的底圖。"""
        self._map_surface = map_surface

        # 依比例縮放整張地圖
        w = int(map_surface.get_width() * self.scale)
        h = int(map_surface.get_height() * self.scale)

        self.surface = pg.transform.smoothscale(map_surface, (w, h))

        # 半透明背景
        self.bg_surface = pg.Surface(
            (w + self.padding * 2, h + self.padding * 2),
            pg.SRCALPHA,
        )
        self.bg_surface.fill((0, 0, 0, 160))

    def draw(self, screen: pg.Surface, player_pos: Position):

        x0, y0 = self.pos

        # 底框
        screen.blit(self.bg_surface, (x0 - self.padding, y0 - self.padding))

        # 縮小後的地圖
        screen.blit(self.surface, (x0, y0))

        # 世界座標 -> minimap 座標
        mx = x0 + int(player_pos.x * self.scale)
        my = y0 + int(player_pos.y * self.scale)

        # 玩家黃色小點
        pg.draw.circle(screen, (255, 255, 0), (mx, my), 3)
        pg.draw.circle(screen, (0, 0, 0), (mx, my), 3, 1)
