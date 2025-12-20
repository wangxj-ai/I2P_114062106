from __future__ import annotations
import pygame as pg
import os
from typing import override

from src.scenes.scene import Scene
from src.utils import GameSettings
from src.core.managers.game_manager import GameManager
from src.interface.components import Button


class ShopOverlay(Scene):

    def __init__(self, game_manager: GameManager, on_close=None):
        super().__init__()
        self.game_manager = game_manager
        self.on_close = on_close

        self.visible = False

        # 視窗大小
        w, h = 560, 360
        self.bg_rect = pg.Rect(
            (GameSettings.SCREEN_WIDTH - w) // 2,
            (GameSettings.SCREEN_HEIGHT - h) // 2,
            w, h
        )

        # 字型
        font_path = os.path.join("assets", "fonts", "Minecraft.ttf")
        self.font_big = pg.font.Font(font_path, 20)
        self.font = pg.font.Font(font_path, 14)

        # 圖片基底路徑
        self.base_path = os.path.join("assets", "images")

        # banner row
        frame_path = os.path.join(self.base_path, "UI", "raw", "UI_Flat_Banner03a.png")
        self.row_frame = pg.image.load(frame_path).convert_alpha()

        # 商品
        self.shop_items: list[dict] = [
            {
                "name": "Heal Potion",
                "buy": 2,
                "sell": 1,
                "sprite_path": "ingame_ui/potion.png",
            },
            {
                "name": "Strength Potion",
                "buy": 3,
                "sell": 2,
                "sprite_path": "ingame_ui/potion.png",
            },
            {
                "name": "Defense Potion",
                "buy": 3,
                "sell": 2,
                "sprite_path": "ingame_ui/potion.png",
            },
            {
                "name": "Pokeball",
                "buy": 2,
                "sell": 1,
                "sprite_path": "ingame_ui/ball.png",
            },
        ]

        # 預載商品 icon
        for item in self.shop_items:
            try:
                path = os.path.join(self.base_path, item["sprite_path"])
                img = pg.image.load(path).convert_alpha()
            except Exception:
                img = pg.Surface((32, 32), pg.SRCALPHA)
                img.fill((255, 0, 0))
            item["sprite"] = img

        self.mode = "buy"
        self.selected_index = 0

        # ===== 位置 =====
        base_x = self.bg_rect.left + 16
        base_y = self.bg_rect.top + 10

        self.tabs_y = base_y + 28
        self.tab_buy_rect = pg.Rect(base_x, self.tabs_y, 70, 24)
        self.tab_sell_rect = pg.Rect(base_x + 90, self.tabs_y, 70, 24)

        self.row_height = 50
        self.row_gap = 4
        self.list_x = base_x
        self.list_y_start = self.tabs_y + 30

        # ===== 按鈕 =====

        # Close 按鈕
        self.btn_close = Button(
            img_path="UI/button_x.png",
            img_hovered_path="UI/button_x_hover.png",
            x=self.bg_rect.right - 32,
            y=self.bg_rect.top + 6,
            width=26, height=26,
            on_click=self.close
        )

        # Confirm
        self.btn_confirm = Button(
            img_path="UI/button_shop.png",
            img_hovered_path="UI/button_shop_hover.png",
            x=self.bg_rect.right - 90,
            y=self.bg_rect.bottom - 70,
            width=60, height=60,
            on_click=self._confirm_action
        )

        # 商品列 Button
        self.item_buttons: list[Button] = []
        y = self.list_y_start
        for idx, _ in enumerate(self.shop_items):
            btn = Button(
                img_path="UI/raw/UI_Flat_Banner03a.png",
                img_hovered_path="UI/raw/UI_Flat_Select01a_1.png",
                x=self.list_x,
                y=y,
                width=260,
                height=self.row_height,
                on_click=lambda i=idx: self._select_item(i)
            )
            self.item_buttons.append(btn)
            y += self.row_height + self.row_gap

        self._prev_left = False  # 給 clicked 用

    def open(self):
        self.visible = True

    def close(self):
        self.visible = False
        if self.on_close:
            self.on_close()

    def toggle(self):
        if self.visible:
            self.close()
        else:
            self.open()

    def _get_coins(self):
        return self.game_manager.bag.get_money()

    def _add_coins(self, amount):
        self.game_manager.bag.add_money(amount)

    def _select_item(self, index: int):
        self.selected_index = index

    @override
    def update(self, dt: float):
        if not self.visible:
            return

        mx, my = pg.mouse.get_pos()
        left = pg.mouse.get_pressed()[0]

        # clicked 判定：這一幀按下，而且上一幀沒按
        clicked = left and not self._prev_left
        self._prev_left = left

        # 更新按鈕
        self.btn_close.update(dt)
        self.btn_confirm.update(dt)

        # 更新每個商品 row 的 Button
        for btn in self.item_buttons:
            btn.update(dt)

        # 分頁（BUY / SELL）
        if clicked:
            if self.tab_buy_rect.collidepoint(mx, my):
                self.mode = "buy"
                return
            if self.tab_sell_rect.collidepoint(mx, my):
                self.mode = "sell"
                return

    def _confirm_action(self):
        item = self.shop_items[self.selected_index]
        bag = self.game_manager.bag

        if self.mode == "buy":
            price = item["buy"]
            if self._get_coins() >= price:
                self._add_coins(-price)
                bag.add_item(item["name"], 1, item.get("sprite_path"))

        else:  # sell
            if bag.get_count(item["name"]) > 0:
                self._add_coins(item["sell"])
                bag.remove_item(item["name"], 1)

    @override
    def draw(self, screen: pg.Surface):
        if not self.visible:
            return

        # 半透明背景
        mask = pg.Surface(
            (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT),
            pg.SRCALPHA
        )
        mask.fill((0, 0, 0, 120))
        screen.blit(mask, (0, 0))

        # 白框
        pg.draw.rect(screen, (255, 255, 255), self.bg_rect, border_radius=12)
        pg.draw.rect(screen, (0, 0, 0), self.bg_rect, 3, border_radius=12)

        x = self.bg_rect.left + 16
        y = self.bg_rect.top + 10

        # Title
        screen.blit(self.font_big.render("Shop", True, (0, 0, 0)), (x, y))

        money = self.font.render(f"Money: {self._get_coins()} Coins", True, (0, 0, 0))
        screen.blit(money, (self.bg_rect.right - 40 - money.get_width(), y + 4))

        # 分頁 BUY / SELL
        pg.draw.rect(screen, (200, 200, 255) if self.mode == "buy" else (230, 230, 230),
                     self.tab_buy_rect, border_radius=6)
        pg.draw.rect(screen, (200, 200, 255) if self.mode == "sell" else (230, 230, 230),
                     self.tab_sell_rect, border_radius=6)

        screen.blit(self.font.render("BUY", True, (0, 0, 0)),
                    (self.tab_buy_rect.centerx - 18, self.tab_buy_rect.centery - 7))
        screen.blit(self.font.render("SELL", True, (0, 0, 0)),
                    (self.tab_sell_rect.centerx - 20, self.tab_sell_rect.centery - 7))

        # 商品列表
        y = self.list_y_start
        for idx, item in enumerate(self.shop_items):
            btn = self.item_buttons[idx]

            btn.draw(screen)

            # icon
            icon = pg.transform.scale(item["sprite"], (32, 32))
            screen.blit(icon, (self.list_x + 10, y + 9))

            # 價格文字
            if self.mode == "buy":
                line = f"{item['name']}  ${item['buy']}"
            else:
                count = self.game_manager.bag.get_count(item["name"])
                line = f"{item['name']}  Sell ${item['sell']}  ({count})"

            screen.blit(self.font.render(line, True, (0, 0, 0)),
                        (self.list_x + 52, y + 10))

            y += self.row_height + self.row_gap

        # 詳細資訊
        if self.shop_items:
            item = self.shop_items[self.selected_index]
            rect = pg.Rect(self.bg_rect.left + 300, self.bg_rect.top + 60, 240, 200)
            pg.draw.rect(screen, (240, 240, 255), rect, border_radius=10)
            pg.draw.rect(screen, (0, 0, 0), rect, 2, border_radius=10)

            big_icon = pg.transform.scale(item["sprite"], (48, 48))
            screen.blit(big_icon, (rect.left + 16, rect.top + 16))

            screen.blit(self.font_big.render(item["name"], True, (0, 0, 0)),
                        (rect.left + 80, rect.top + 24))

            screen.blit(self.font.render(f"Buy :  ${item['buy']}", True, (0, 0, 0)),
                        (rect.left + 20, rect.top + 90))
            screen.blit(self.font.render(f"Sell:  ${item['sell']}", True, (0, 0, 0)),
                        (rect.left + 20, rect.top + 115))

        # 按鈕
        self.btn_close.draw(screen)
        self.btn_confirm.draw(screen)
