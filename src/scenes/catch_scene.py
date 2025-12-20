from __future__ import annotations
import pygame as pg
import random
from typing import override

from src.scenes.scene import Scene
from src.core.managers.game_manager import GameManager
from src.core.services import scene_manager
from src.utils import GameSettings, Logger
from src.interface.components import Button
from src.sprites.animation import Animation


class CatchScene(Scene):
    def __init__(self, game_manager: GameManager):
        super().__init__()
        self.game_manager = game_manager

        # 字型
        self.font = pg.font.SysFont("arial", 24)
        self.small_font = pg.font.SysFont("arial", 18)

        # 狀態: appear / throwing / caught / failed / no_ball / escaped
        self.state = "appear"

        # 背景
        self.bg = pg.image.load("assets/images/backgrounds/background1.png").convert()

        # 敵方怪物資料 & 動畫
        self.enemy_mon: dict | None = None
        self.enemy_anim: Animation | None = None

        # 按鈕
        self.catch_btn: Button | None = None
        self.run_btn: Button | None = None

        # 這次抓到給多少 Coins（顯示用）
        self.reward_coins: int = 0

        # 丟球動畫
        self.ball_img: pg.Surface = pg.transform.scale(
            pg.image.load("assets/images/ingame_ui/ball.png").convert_alpha(),
            (48, 48)
        )
        self.ball_active: bool = False
        self.ball_start: pg.Vector2 | None = None
        self.ball_end: pg.Vector2 | None = None
        self.ball_pos: pg.Vector2 | None = None
        self.ball_t: float = 0.0
        self.ball_duration: float = 0.4  # 球飛到怪身上的時間

        # 怪逃跑動畫相關（平移走）
        self.escape_active: bool = False
        self.escape_speed: float = 2500.0  # 每秒平移速度(px/s)

    @override
    def enter(self) -> None:
        Logger.info("[CatchScene] Enter")
        self.state = "appear"
        self.reward_coins = 0
        self.ball_active = False
        self.escape_active = False

        # 從 mon_list 隨機抽怪
        self.enemy_mon = random.choice(self.game_manager.mon_list)
        sprite_path = self.enemy_mon["sprite_path_ani"]

        # 建立動畫：每張 0.18 秒 → loop 約 0.9
        self.enemy_anim = Animation(
            image_path=sprite_path,
            rows=["idle"],
            n_keyframes=4,
            size=(96 * 3, 96 * 3),   # 放大三倍
            loop=0.9
        )

        # 怪物位置
        self.enemy_anim.rect.center = (
            GameSettings.SCREEN_WIDTH // 2 - 80,
            GameSettings.SCREEN_HEIGHT // 2 - 100
        )

        # 建按鈕
        btn_w, btn_h = 140, 48
        gap = 30
        y = GameSettings.SCREEN_HEIGHT - btn_h - 40
        cx = GameSettings.SCREEN_WIDTH // 2

        self.catch_btn = Button(
            img_path="UI/raw/UI_Flat_Button02a_3.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_2.png",
            x=cx - btn_w - gap // 2,
            y=y,
            width=btn_w,
            height=btn_h,
            on_click=self._on_catch_clicked   # 先進入丟球動畫，不直接判定
        )

        self.run_btn = Button(
            img_path="UI/raw/UI_Flat_Button02a_3.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_2.png",
            x=cx + gap // 2,
            y=y,
            width=btn_w,
            height=btn_h,
            on_click=self._on_run
        )

    @override
    def exit(self) -> None:
        Logger.info("[CatchScene] Exit")

    # 按下 CATCH：開始丟球動畫
    def _on_catch_clicked(self) -> None:
        # 只在 appear/failed 時可以丟球
        if self.state not in ("appear", "failed"):
            return

        bag = self.game_manager.bag

        # 先檢查有沒有球
        pokeball = None
        for item in bag._items_data:
            if item.get("name") == "Pokeball":
                pokeball = item
                break

        if pokeball is None or pokeball.get("count", 0) <= 0:
            self.state = "no_ball"
            return

        # 有球 → 開始丟球動畫
        self.state = "throwing"
        self.ball_active = True
        self.ball_t = 0.0

        # 丟球起點：畫面下方偏中間
        start_x = GameSettings.SCREEN_WIDTH // 2 - 160
        start_y = GameSettings.SCREEN_HEIGHT - 120

        # 終點：怪物中心上方一點點
        ex, ey = self.enemy_anim.rect.center
        end_x = ex
        end_y = ey - 40

        self.ball_start = pg.Vector2(start_x, start_y)
        self.ball_end = pg.Vector2(end_x, end_y)
        self.ball_pos = self.ball_start.copy()

    def _catch_pokemon(self) -> bool:
        bag = self.game_manager.bag
        if not self.enemy_mon:
            self.state = "failed"
            return False

        # 找 Pokeball（這裡再檢查一次，避免 race condition）
        pokeball = None
        for item in bag._items_data:
            if item.get("name") == "Pokeball":
                pokeball = item
                break

        if pokeball is None or pokeball.get("count", 0) <= 0:
            self.state = "no_ball"
            return False

        # 扣 1 顆球
        pokeball["count"] -= 1

        # 成功機率
        catch_rate = 0.5

        if random.random() <= catch_rate:
            # 加進背包
            bag._monsters_data.append(dict(self.enemy_mon))

            # 隨機 Coins（3~10）
            reward = random.randint(3, 10)
            self.reward_coins = reward

            # Coins + reward
            coins = None
            for item in bag._items_data:
                if item.get("name") == "Coins":
                    coins = item
                    break

            if coins:
                coins["count"] += reward
            else:
                bag._items_data.append({
                    "name": "Coins",
                    "count": reward,
                    "sprite_path": "ingame_ui/coin.png"
                })

            self.state = "caught"
            return True

        # 失敗 → 有機率怪逃跑（平移走）
        escape_rate = 0.4  # 40% 機率逃跑
        if random.random() <= escape_rate:
            self.state = "escaped"
            self.escape_active = True
        else:
            self.state = "failed"

        return False

    def _on_run(self) -> None:
        scene_manager.change_scene("game")

    @override
    def update(self, dt: float) -> None:
        if self.enemy_anim:
            self.enemy_anim.update(dt)

        if self.catch_btn:
            self.catch_btn.update(dt)
        if self.run_btn:
            self.run_btn.update(dt)

        # 丟球動畫
        if self.ball_active and self.ball_start and self.ball_end:
            self.ball_t += dt / self.ball_duration
            if self.ball_t >= 1.0:
                self.ball_t = 1.0
                self.ball_active = False
                # 球停在螢幕正中央
                self.ball_pos = pg.Vector2(
                    GameSettings.SCREEN_WIDTH // 2,
                    GameSettings.SCREEN_HEIGHT // 2
                )
                # 球到怪身上 → 真正做抓怪判定
                self._catch_pokemon()
            else:
                self.ball_pos = self.ball_start.lerp(self.ball_end, self.ball_t)

        # 怪物逃跑平移（往右滑出畫面）
        if self.escape_active and self.enemy_anim:
            self.enemy_anim.rect.x -= int(self.escape_speed * dt)
            # 真的跑出畫面外就可以關掉動畫
            if self.enemy_anim.rect.left > GameSettings.SCREEN_WIDTH:
                self.escape_active = False


    def _draw_status_box(self, screen: pg.Surface, mon: dict, x: int, y: int):
        box_w, box_h = 220, 60
        rect = pg.Rect(x - box_w, y, box_w, box_h)

        pg.draw.rect(screen, (255, 255, 255), rect)
        pg.draw.rect(screen, (0, 0, 0), rect, 2)

        name = self.small_font.render(mon["name"], True, (0, 0, 0))
        lv = self.small_font.render(f"Lv.{mon['level']}", True, (0, 0, 0))

        screen.blit(name, (rect.x + 8, rect.y + 5))
        screen.blit(lv, (rect.right - lv.get_width() - 8, rect.y + 5))

        hp = mon["hp"]
        max_hp = mon["max_hp"]
        ratio = hp / max_hp if max_hp > 0 else 0

        bar_x = rect.x + 8
        bar_y = rect.y + 30
        bar_w = rect.w - 16

        pg.draw.rect(screen, (120, 120, 120), (bar_x, bar_y, bar_w, 12))
        pg.draw.rect(screen, (0, 200, 0), (bar_x, bar_y, int(bar_w * ratio), 12))

    @override
    def draw(self, screen: pg.Surface) -> None:

        # 背景
        bg = pg.transform.scale(self.bg, (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        screen.blit(bg, (0, 0))

        # 抓到時不畫怪；escaped 時讓它平移
        if self.enemy_anim and self.state not in ("caught",):
            self.enemy_anim.draw(screen)

        # 球：丟球中 或 抓到後（球停在中間）
        if (self.ball_active or self.state == "caught") and self.ball_pos:
            ball_rect = self.ball_img.get_rect(center=(self.ball_pos.x, self.ball_pos.y))
            screen.blit(self.ball_img, ball_rect)

        if self.enemy_mon and self.state not in ("caught", "escaped"):
            self._draw_status_box(
                screen, self.enemy_mon,
                x=GameSettings.SCREEN_WIDTH // 2 + 100,
                y=40
            )

        # 下方對話框
        box_h = 120
        rect = pg.Rect(
            0,
            GameSettings.SCREEN_HEIGHT - box_h,
            GameSettings.SCREEN_WIDTH,
            box_h
        )

        pg.draw.rect(screen, (0, 0, 0), rect)
        pg.draw.rect(screen, (255, 255, 255), rect, 2)

        lines: list[str] = []

        if self.state == "appear":
            lines.append(f"Wild {self.enemy_mon['name']} appeared!")
            lines.append("Press CATCH to throw a Pokeball.")

        elif self.state == "throwing":
            lines.append(f"You threw a Pokeball at {self.enemy_mon['name']}!")
            lines.append("...")

        elif self.state == "caught":
            lines.append(f"You caught {self.enemy_mon['name']}!")
            lines.append(f"You received +{self.reward_coins} Coins!")
            lines.append("Press RUN to go back.")

        elif self.state == "failed":
            lines.append(f"Oh no! {self.enemy_mon['name']} broke free!")
            lines.append("Try CATCH again or RUN.")

        elif self.state == "no_ball":
            lines.append("You are out of Pokeballs!")
            lines.append("Press RUN to return.")

        elif self.state == "escaped":
            lines.append(f"The wild {self.enemy_mon['name']} ran away!")
            lines.append("Press RUN to go back.")

        # 畫文字
        y = rect.y + 10
        for text in lines:
            surf = self.font.render(text, True, (255, 255, 255))
            screen.blit(surf, (rect.x + 20, y))
            y += 28

        # 按鈕：
        # appear / failed 可以再 CATCH
        if self.state in ("appear", "failed"):
            if self.catch_btn:
                self.catch_btn.draw(screen)
                txt = self.font.render("CATCH", True, (0, 0, 0))
                btn = self.catch_btn.hitbox
                screen.blit(txt, (btn.centerx - txt.get_width() // 2,
                                  btn.centery - txt.get_height() // 2))

        # RUN
        if self.run_btn:
            self.run_btn.draw(screen)
            txt = self.font.render("RUN", True, (0, 0, 0))
            btn = self.run_btn.hitbox
            screen.blit(txt, (btn.centerx - txt.get_width() // 2,
                              btn.centery - txt.get_height() // 2))
