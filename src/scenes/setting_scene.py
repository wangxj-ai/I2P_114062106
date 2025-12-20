'''
[TODO HACKATHON 5]
Try to mimic the menu_scene.py or game_scene.py to create this new scene
'''
from __future__ import annotations
import pygame as pg
import os

from src.utils import GameSettings,Logger
from src.sprites import BackgroundSprite
from src.scenes.scene import Scene
from src.scenes.checkbox import Checkbox
from src.scenes.slider import Slider
from src.interface.components import Button
from src.core.services import scene_manager, sound_manager, input_manager
from typing import override, Callable, Optional
from src.core.managers.game_manager import GameManager,Logger

class SettingScene(Scene):
    esc_button: Button
    
    def __init__(
        self,
        is_overlay: bool = False,
        on_back: Optional[Callable[[], None]] = None,
        game_manager: GameManager | None = None
    ):
        super().__init__()

        self.is_overlay = is_overlay
        self.on_back = on_back
        self.game_manager = game_manager
        
        if not self.is_overlay:
            self.background = type("FakeBg", (), {
            "draw": lambda self2, screen: screen.fill((255, 180, 70))
        })()

        px = GameSettings.SCREEN_WIDTH // 2
        py = GameSettings.SCREEN_HEIGHT // 2 + 40
        
        def _default_back():
            scene_manager.change_scene("menu")
        
        def _on_load_click():
            if self.game_manager is None:
                Logger.warning("[SettingScene] No GameManager bound, cannot load.")
                return

            SAVE_PATH = os.path.join(os.getcwd(), "saves", "game0.json")
            Logger.info(f"[SettingScene] Load button clicked. Path = {SAVE_PATH}")

            # 讀取新的 GameManager 物件
            loaded = GameManager.load(SAVE_PATH)
            if loaded is None:
                Logger.warning(f"[SettingScene] Load failed: {SAVE_PATH}")
                return

            # 基本同步（地圖位置）
            self.game_manager.current_map_key = loaded.current_map_key

            # 同步玩家
            self.game_manager.player = loaded.player
            if self.game_manager.player:
                # 把 player 裡的 game_manager 連回現在這一局
                self.game_manager.player.game_manager = self.game_manager
                # 把玩家位置同步進地圖座標
                pos = self.game_manager.player.position
                self.game_manager.player.animation.rect.topleft = (pos.x, pos.y)

            # 同步 NPC
            '''self.game_manager.enemy_trainers = loaded.enemy_trainers'''

            # 同步 Bag
            '''self.game_manager.bag = loaded.bag'''

            Logger.info("[SettingScene] Game loaded successfully!")

        # ====== SAVE ======
        def _on_save_click():
            if self.game_manager is None:
                Logger.warning("[SettingScene] No GameManager bound, cannot save.")
                return

            save_dir = os.path.join(os.getcwd(), "saves")
            os.makedirs(save_dir, exist_ok=True)   # 確保資料夾存在

            SAVE_PATH = os.path.join(save_dir, "game0.json")
            Logger.info(f"[SettingScene] Save button clicked. Path = {SAVE_PATH}")

            try:
                self.game_manager.save(SAVE_PATH)
                Logger.info("[SettingScene] Game saved successfully!")
            except Exception as e:
                Logger.warning(f"[SettingScene] Failed to save game: {e}")

        # ====== UIs ======
        self.esc_button = Button(
            "UI/button_back.png", "UI/button_back_hover.png",
            px - 200, py + 20, 60, 60,
            on_click=_default_back
        )
        
        self.checkbox_1 = Checkbox(
            x=px - 200, y=py - 60, 
            text='Mute off', checked=True
        )
        self.slider_1 = Slider(
            x=px - 200, y=py - 120, 
            width=350,
            value=GameSettings.AUDIO_VOLUME,   # 0.0 ~ 1.0
        )
        # SAVE / LOAD 按鈕只在 overlay 出現
        if self.is_overlay:
            # load button
            self.load_button = Button(
                "UI/button_load.png", "UI/button_load_hover.png",
                px-120 , py + 20, 60, 60,
                on_click=_on_load_click
            )

            # save button
            self.save_button = Button(
                "UI/button_save.png", "UI/button_save_hover.png",
                px -40, py + 20, 60, 60,
                on_click=_on_save_click
            )
        else:
            self.load_button = None
            self.save_button = None

    @override
    def enter(self) -> None:
        if not self.is_overlay:
            sound_manager.play_bgm("RBY 101 Opening (Part 1).ogg")

    @override
    def exit(self) -> None:
        pass

    @override
    def update(self, dt: float) -> None:
        if (not self.is_overlay) and input_manager.key_pressed(pg.K_SPACE):
            scene_manager.change_scene("setting")
            return
        
        self.esc_button.update(dt)
        self.checkbox_1.update(dt)
        self.slider_1.update(dt)
        if self.is_overlay:
            self.load_button.update(dt)
            self.save_button.update(dt)

    @override
    def draw(self, screen: pg.Surface) -> None:
        if not self.is_overlay:
            self.background.draw(screen)

        self.checkbox_1.draw(screen)
        self.slider_1.draw(screen)
        self.esc_button.draw(screen)
        if self.is_overlay:
            self.load_button.draw(screen)
            self.save_button.draw(screen)
