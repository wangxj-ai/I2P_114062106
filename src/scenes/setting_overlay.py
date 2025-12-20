from __future__ import annotations
import pygame as pg
from src.utils import GameSettings
from src.core.services import input_manager
from src.interface.components import Button

class PauseOverlay:

    def __init__(self,show_back_button=True):
        self.is_open = False
        self.show_back_button=show_back_button
        self.content = None

        # 壓暗整個畫面
        self._dim = pg.Surface(
            (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT),
            pg.SRCALPHA
        )
        self._dim.fill((0, 0, 0, 120))

        # 中間 panel
        cx, cy = GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2
        self._panel = pg.Rect(cx - 250, cy - 180, 500, 360)

        # Panel 底色
        self.panel_color = (255, 170, 100)

        # 小的返回按鈕 x
        self.btn_back = Button(
            img_path="UI/button_x.png",
            img_hovered_path="UI/button_x_hover.png",
            x=cx+200, y=cy -170,
            width=25, height=25,
            on_click=self.close
        )

    # 讓 GameScene 指定「裡面要放誰」
    def set_content(self, scene_like):
        self.content = scene_like
        
    def open(self):  
        self.is_open = True

    def close(self): 
        self.is_open = False

    def toggle(self): 
        self.is_open = not self.is_open

    def update(self, dt: float) -> None:
        if not self.is_open:
            return

        if input_manager.key_pressed(pg.K_ESCAPE):
            self.close()
            return
        if self.show_back_button:
            self.btn_back.update(dt)

        # 讓內容（例如 SettingScene）也更新：按鈕 hover、slider 等
        if self.content is not None:
            self.content.update(dt)

    def draw(self, screen: pg.Surface) -> None:
        if not self.is_open:
            return

        # 壓暗背景
        screen.blit(self._dim, (0, 0))

        # 畫橘色 panel + 黑色外框
        pg.draw.rect(screen, self.panel_color, self._panel, border_radius=16)
        pg.draw.rect(
            screen, (0, 0, 0),
            self._panel.inflate(6, 6), width=6, border_radius=18
        )

        # 讓內容自己畫（SettingScene 會畫 checkbox / slider / 返回）
        if self.content is not None:
            self.content.draw(screen)

        # 小返回鈕
        if self.show_back_button:
            self.btn_back.draw(screen)
