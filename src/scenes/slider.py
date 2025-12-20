import pygame as pg
import os
from typing import Callable

from src.utils import GameSettings
from src.core.services import sound_manager


class Slider:
    def __init__(self, x, y, width, value=0.5, on_change: Callable[[float], None] = None):
        self.x, self.y, self.width = x, y, width
        self.value = value             # 0.0 ~ 1.0
        self.dragging = False
        self.on_change = on_change
        # 字型
        font_path = os.path.join("assets", "fonts", "Minecraft.ttf")
        self.font = pg.font.Font(font_path, 28)

    def update(self, dt):
        mx, my = pg.mouse.get_pos()
        left = pg.mouse.get_pressed()[0]

        # 沒有在拖的時候：讓 UI 跟 GameSettings.AUDIO_VOLUME 同步
        if not self.dragging:
            if abs(GameSettings.AUDIO_VOLUME - self.value) > 1e-4:
                self.value = GameSettings.AUDIO_VOLUME

        thumb_x = self.x + self.width * self.value
        thumb_rect = pg.Rect(thumb_x - 10, self.y - 10, 20, 20)
        track_rect = pg.Rect(self.x, self.y - 5, self.width, 10)

        # 點在圓鈕或軌道上 → 開始拖曳
        if left and (thumb_rect.collidepoint(mx, my) or track_rect.collidepoint(mx, my)):
            self.dragging = True
        # 放開滑鼠 → 停止拖曳
        if not left:
            self.dragging = False

        # 拖曳中更新值 & 音量
        if self.dragging:
            t = max(0.0, min(1.0, (mx - self.x) / self.width))

            if abs(t - self.value) > 1e-4:
                self.value = t

                # 1. 記下「想要的音量」
                GameSettings.AUDIO_VOLUME = self.value

                # 2. 實際套音量時要看 MUTE 狀態
                if getattr(sound_manager, "current_bgm", None) is not None:
                    vol = 0.0 if GameSettings.MUTE else GameSettings.AUDIO_VOLUME
                    sound_manager.current_bgm.set_volume(vol)

                # 3. 外部 callback（如果有）
                if self.on_change:
                    self.on_change(self.value)

        # 補一個同步：就算沒拖，MUTE 改變時也維持正確音量
        if getattr(sound_manager, "current_bgm", None) is not None:
            vol = 0.0 if GameSettings.MUTE else GameSettings.AUDIO_VOLUME
            sound_manager.current_bgm.set_volume(vol)

    def draw(self, screen: pg.Surface) -> None:
        # === 底線（灰色的長條）===
        track_height = 10
        track_rect = pg.Rect(self.x, self.y - track_height // 2,
                             self.width, track_height)
        pg.draw.rect(screen, (210, 210, 210), track_rect, border_radius=4)

        # === 內側填滿（進度條）===
        fill_width = int(self.value * self.width)
        if fill_width > 0:
            fill_rect = pg.Rect(self.x, self.y - track_height // 2,
                                fill_width, track_height)
            pg.draw.rect(screen, (180, 180, 180), fill_rect, border_radius=4)

        # === 滑塊 ===
        thumb_w, thumb_h = 14, 20
        thumb_center_x = int(self.x + self.value * self.width)
        thumb_x = thumb_center_x - thumb_w // 2
        thumb_y = self.y - thumb_h // 2
        thumb_rect = pg.Rect(thumb_x, thumb_y, thumb_w, thumb_h)

        pg.draw.rect(screen, (255, 255, 255), thumb_rect, border_radius=3)
        pg.draw.rect(screen, (150, 150, 150), thumb_rect, 1, border_radius=3)

        # 百分比文字
        text_surface = self.font.render(f"{int(self.value * 100)}%", True, (255, 255, 255))
        screen.blit(text_surface, (self.x + self.width + 15, self.y - 12))
