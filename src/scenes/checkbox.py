from __future__ import annotations
import pygame as pg
import os
from typing import Callable, Optional

from src.utils import GameSettings
from src.core.services import sound_manager


class Checkbox:
    def __init__(
        self,
        x: int,
        y: int,
        text: str = "",
        checked: bool = True,
        on_change: Optional[Callable[[bool], None]] = None,
    ):
        self.x, self.y = x, y
        self.text = text
        self.checked = checked      # True = 有聲音 (Mute off)
        self.on_change = on_change

        # ================================
        # 🖼️ 載入你提供的圖片
        # ================================
        self.img_unchecked = pg.transform.scale(
            pg.image.load("assets/images/UI/raw/UI_Flat_ToggleLeftOff01a.png").convert_alpha(),
            (40, 25)
        )
        self.img_checked = pg.transform.scale(
            pg.image.load("assets/images/UI/raw/UI_Flat_ToggleLeftOn01a.png").convert_alpha(),
            (40, 25)
        )

        self.width = 40
        self.height = 25
        self.rect = pg.Rect(self.x, self.y, self.width, self.height)

        # 字型
        font_path = os.path.join("assets", "fonts", "Minecraft.ttf")
        self.font = pg.font.Font(font_path, 20)

        # 🔥 必須初始化，不然會報錯
        self._mouse_down_last_frame = False

    def update(self, dt: float) -> None:
        mx, my = pg.mouse.get_pos()
        left = pg.mouse.get_pressed()[0]

        # 1️⃣ 自動跟 GameSettings.MUTE 同步
        want_checked = not GameSettings.MUTE
        if not left and self.checked != want_checked:
            self.checked = want_checked

        hovered = self.rect.collidepoint(mx, my)
        clicked = left and not self._mouse_down_last_frame and hovered

        # 2️⃣ 點擊 → 切換狀態並寫回 GameSettings
        if clicked:
            self.checked = not self.checked
            GameSettings.MUTE = not self.checked  # checked = True → mute=False

            # 更新音量
            if getattr(sound_manager, "current_bgm", None) is not None:
                vol = 0.0 if GameSettings.MUTE else GameSettings.AUDIO_VOLUME
                sound_manager.current_bgm.set_volume(vol)

            if self.on_change:
                self.on_change(self.checked)

        self._mouse_down_last_frame = left

        # 讓文字跟著狀態變動
        self.text = "Mute off" if self.checked else "Mute on"

    def draw(self, screen: pg.Surface) -> None:
        # 3️⃣ 根據狀態畫你的圖片
        if self.checked:
            screen.blit(self.img_checked, (self.x, self.y))
        else:
            screen.blit(self.img_unchecked, (self.x, self.y))

        # 文字
        text_surf = self.font.render(self.text, True, (0, 0, 0))
        screen.blit(text_surf, (self.x + self.width + 10, self.y + 2))
