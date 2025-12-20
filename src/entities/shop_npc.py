from __future__ import annotations
import pygame as pg


from src.core.services import resource_manager
from src.utils import GameSettings


class ShopNPC:
    # 玩家靠近並按互動鍵後開啟商店
    def __init__(self, x: int, y: int, image_path: str, on_interact):
 
        self.tile_x = x
        self.tile_y = y
        self.on_interact = on_interact

        # 載入 NPC 圖片
        sheet = resource_manager.get_image(image_path)
        ts = GameSettings.TILE_SIZE//2

        row, col = 0, 0   # 面向下、第一張站姿
        frame_rect = pg.Rect(col * ts, row * ts, ts, ts)
        # 小圖先切出來
        frame = sheet.subsurface(frame_rect).copy()
        # 決定放大比例
        scale = 2

        self.image = pg.transform.scale(frame, (ts * scale, ts * scale))


        ts = GameSettings.TILE_SIZE
        px, py = x * ts, y * ts
        self.rect = self.image.get_rect(topleft=(px, py))

    def draw(self, screen: pg.Surface,camera):
        screen.blit(
            self.image,
            (self.rect.x - camera.x, self.rect.y - camera.y)
        )

    def try_interact(self, player_rect: pg.Rect):
        """判斷玩家是否能互動"""
        if self.rect.colliderect(player_rect.inflate(10, 10)): # 放大碰撞框
            if self.on_interact:
                self.on_interact()
