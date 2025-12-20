from __future__ import annotations
import pygame as pg
import os
from src.scenes.scene import Scene
from src.utils import GameSettings
from typing import override
from src.interface.components import Button


class BackpackScene(Scene):
    def __init__(self, game_manager):
        super().__init__()
        self.game_manager = game_manager
        self.bag = game_manager.bag

        # ===== 字型 =====
        font_path = os.path.join("assets", "fonts", "Minecraft.ttf")
        self.font_big = pg.font.Font(font_path, 18)
        self.font = pg.font.Font(font_path, 14)

        # ===== 背包背景 =====
        self.bg_rect = pg.Rect(0, 0, 420, 360)
        self.bg_rect.center = (
            GameSettings.SCREEN_WIDTH // 2,
            GameSettings.SCREEN_HEIGHT // 2
        )

        self.base_path = os.path.join("assets", "images")

        # ===== 怪物框 =====
        frame_path = os.path.join(
            self.base_path, "UI", "raw", "UI_Flat_Banner03a.png"
        )
        self.monster_frame = pg.image.load(frame_path).convert_alpha()

        # ===== Monsters 分頁設定 =====
        self.mon_page = 0
        self.monsters_per_page = 6

        # Monsters 區域位置
        self.mon_x = self.bg_rect.left - 10
        self.mon_title_y = self.bg_rect.top + 10
        self.mon_list_top = self.mon_title_y + 24

        # 每列設定
        self.row_height = 50
        self.row_gap = 4

        # ===== 頁碼 + 按鈕位置（在標題那一行）=====
        self.page_x = self.mon_x + 150
        self.page_y = self.mon_title_y + 2

        btn_w, btn_h = 26, 20
        gap = 6

        # [Prev][Next]  1/2
        btn_next_x = self.page_x - gap - btn_w
        btn_prev_x = btn_next_x - gap - btn_w
        btn_y = self.page_y

        self.btn_prev = Button(
            img_path="UI/raw/UI_Flat_Button02a_3.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_2.png",
            x=btn_prev_x,
            y=btn_y,
            width=btn_w,
            height=btn_h,
            on_click=self._prev_page
        )
        self.btn_next = Button(
            img_path="UI/raw/UI_Flat_Button02a_3.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_2.png",
            x=btn_next_x,
            y=btn_y,
            width=btn_w,
            height=btn_h,
            on_click=self._next_page
        )

        # 載入圖片
        self.mon_sprites_cache: dict[str, pg.Surface] = {}
        self.item_sprites_cache: dict[str, pg.Surface] = {}

    # 分頁
    def _total_mon_pages(self) -> int:
        n = len(self.bag._monsters_data)
        return max(1, (n + self.monsters_per_page - 1) // self.monsters_per_page)

    def _prev_page(self) -> None:
        if self.mon_page > 0:
            self.mon_page -= 1

    def _next_page(self) -> None:
        if self.mon_page < self._total_mon_pages() - 1:
            self.mon_page += 1

    def _load_cached(
        self, rel_path: str, cache: dict[str, pg.Surface]
    ) -> pg.Surface:
        if rel_path not in cache:
            full = os.path.join(self.base_path, rel_path)
            cache[rel_path] = pg.image.load(full).convert_alpha()
        return cache[rel_path]
    
    def enter(self) -> None:
        self.mon_page = 0

    def exit(self) -> None:
        pass

    def update(self, dt: float) -> None:
        self.btn_prev.update(dt)
        self.btn_next.update(dt)

    def draw(self, screen: pg.Surface) -> None:
        # ================== MONSTERS ==================
        x = self.mon_x
        y = self.mon_title_y

        # 標題
        title = self.font_big.render("Monsters:", True, (0, 0, 0))
        screen.blit(title, (x, y))

        # 頁碼（右移一點）
        total_pages = self._total_mon_pages()
        page_text = self.font.render(
            f"{self.mon_page + 1}/{total_pages}",
            True,
            (0, 0, 0)
        )
        screen.blit(page_text, (self.page_x + 18, self.page_y))

        # 怪物列表
        y = self.mon_list_top
        start = self.mon_page * self.monsters_per_page
        end = start + self.monsters_per_page
        page_monsters = self.bag._monsters_data[start:end]

        for m in page_monsters:
            name = m["name"]
            level = m["level"]
            hp = m["hp"]
            max_hp = m["max_hp"]
            hp_ratio = 0 if max_hp <= 0 else hp / max_hp

            # 底框
            frame = pg.transform.scale(
                self.monster_frame, (250, self.row_height)
            )
            screen.blit(frame, (x, y))

            # icon
            icon = self._load_cached(
                m["sprite_path"], self.mon_sprites_cache
            )
            icon = pg.transform.scale(icon, (32, 32))
            screen.blit(icon, (x + 12, y + 8))

            text_x = x + 12 + 32 - 10

            # 文字
            text = self.font.render(
                f"{name}  Lv.{level}  HP: {hp}/{max_hp}",
                True,
                (0, 0, 0)
            )
            screen.blit(text, (text_x, y + 6))

            # HP bar
            bar_x = text_x + 30
            bar_y = y + 25
            bar_w = 150
            bar_h = 10

            pg.draw.rect(
                screen,
                (80, 80, 80),
                pg.Rect(bar_x, bar_y, bar_w, bar_h),
                border_radius=4
            )
            if hp_ratio > 0:
                pg.draw.rect(
                    screen,
                    (0, 200, 0),
                    pg.Rect(bar_x, bar_y, int(bar_w * hp_ratio), bar_h),
                    border_radius=4
                )

            y += self.row_height + self.row_gap

        # Prev / Next（只有超過一頁才畫）
        if total_pages > 1:
            self.btn_prev.draw(screen)
            self.btn_next.draw(screen)

        # ================== ITEMS ==================
        items_x = self.bg_rect.left + 250
        items_y = self.bg_rect.top + 10

        title = self.font_big.render("Items:", True, (0, 0, 0))
        screen.blit(title, (items_x, items_y))
        items_y += 30

        for it in self.bag._items_data:
            icon = self._load_cached(
                it["sprite_path"], self.item_sprites_cache
            )
            screen.blit(icon, (items_x, items_y))

            text = self.font_big.render(
                f'{it["name"]} x{it["count"]}',
                True,
                (0, 0, 0)
            )
            screen.blit(
                text,
                (items_x + icon.get_width() + 10, items_y)
            )
            items_y += 25
