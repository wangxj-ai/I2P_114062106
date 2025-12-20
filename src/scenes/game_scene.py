import time
import pygame as pg
from typing import override

from src.scenes.scene import Scene
from src.core import GameManager, OnlineManager
from src.utils import Logger, PositionCamera, GameSettings, Position, Direction
from src.core.services import sound_manager
from src.sprites import Sprite, Animation
from src.interface.components import Button
from src.core.services import scene_manager, input_manager

from src.scenes.setting_overlay import PauseOverlay
from src.scenes.setting_scene import SettingScene
from src.scenes.backpack_scene import BackpackScene
from src.scenes.catch_scene import CatchScene
from src.scenes.shop_overlay import ShopOverlay

from src.entities.shop_npc import ShopNPC
from src.scenes.mini_map import MiniMap
from src.maps import Map
from src.core.managers.navigation_manager import NavigationManager
from src.interface.components.chat_overlay import ChatOverlay
import random


class GameScene(Scene):
    """
    遊戲主場景
    - 地圖：draw + teleport 切換 + minimap surface 更新
    - 世界互動：battle (Z) / bush (C) / shop NPC (Z)
    - UI/Overlay：設定、背包、商店、導航、聊天室
    - Online：回報自己狀態、渲染同地圖玩家、聊天訊息與頭上泡泡
    """
    game_manager: GameManager
    online_manager: OnlineManager | None

    def __init__(self, game_manager):
        super().__init__()
        self.game_manager = game_manager
        self.font = pg.font.Font("assets/fonts/Minecraft.ttf", 16)

        # Map 初始化
        self.current_map_key = self.game_manager.current_map_key
        raw_map = self.game_manager.get_current_map_dict()
        self.current_map = Map.from_dict(raw_map)

        # NPC / 草叢提示
        self.npc_in_front = None
        self.warning_sprite = Sprite("exclamation.png", (40, 40))

        self.in_bush = False
        self.bush_hint_sprite = Sprite("exclamation.png", (20, 20))

        # Setting Overlay
        self.setting_overlay = PauseOverlay(show_back_button=True)
        self.setting_scene = SettingScene(
            is_overlay=True,
            on_back=self.setting_overlay.close,
            game_manager=self.game_manager
        )
        self.setting_overlay.set_content(self.setting_scene)

        # Backpack Overlay
        self.bag_overlay = PauseOverlay()
        self.bag_overlay.set_content(BackpackScene(self.game_manager))

        # UI Buttons
        self.btn_overlay = Button(
            "UI/button_setting.png", "UI/button_setting_hover.png",
            x=GameSettings.SCREEN_WIDTH - 60, y=10,
            width=50, height=50,
            on_click=self.setting_overlay.toggle
        )
        self.backpack = Button(
            "UI/button_backpack.png", "UI/button_backpack_hover.png",
            x=GameSettings.SCREEN_WIDTH - 120, y=10,
            width=50, height=50,
            on_click=self.bag_overlay.toggle
        )
        self.nav_btn = Button(
            img_path="UI/raw/UI_Flat_Button02a_3.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_2.png",
            x=GameSettings.SCREEN_WIDTH - 180,
            y=10,
            width=50,
            height=50,
            on_click=self._toggle_navigation
        )


        # Shop NPC + Overlay
        self.shop_overlay = ShopOverlay(self.game_manager)
        self.shop_npc = ShopNPC(
            x=19, y=28,
            image_path="character/ow4.png",
            on_interact=self.shop_overlay.open
        )

        # Heal Zone
        self.in_heal_zone = False
        self._heal_tick = 0.0          # 計時器：控制多久回一次血
        self.HEAL_INTERVAL = 0.5       # 每 0.5 秒回一次
        self.HEAL_AMOUNT = 2           # 每次回 2 滴
        # + 號特效
        self._plus_fx = []          # [(Position, age)]
        self._plus_timer = 0.0

        raw = pg.image.load(
            "assets/images/UI/raw/UI_Flat_IconCross01b.png"
        ).convert_alpha()

        self._plus_img = pg.transform.rotate(raw, 45)
        self._plus_img = pg.transform.smoothscale(self._plus_img, (16, 16))
        
        # Mini Map
        self.minimap = MiniMap(
            map_surface=self.current_map._surface,
            scale=0.08,
            pos=(10, 10)
        )

        # Online Manager
        self.online_manager = OnlineManager() if GameSettings.IS_ONLINE else None

        # online player
        self.online_anims: dict[int, Animation] = {}
        self.online_last_pos: dict[int, tuple[float, float]] = {}
        self.online_move_timer: dict[int, float] = {}
        self.online_dirs: dict[int, str] = {}
        self._online_snapshot: list[dict] = []  # draw 用的

        # Navigation
        places = self.game_manager.places
        self.navi = NavigationManager(
            game_manager=self.game_manager,
            places=places,
            show_path=True,
            auto_move=True
        )

        # Chat Overlay (offline 給空 list)
        if self.online_manager:
            self.chat_overlay = ChatOverlay(
                send_callback=self.online_manager.send_chat,
                get_messages=lambda n: self.online_manager.get_recent_chat(n),
                font_path="assets/fonts/Minecraft.ttf"
            )
        else:
            self.chat_overlay = ChatOverlay(
                send_callback=None,
                get_messages=lambda n: [],
                font_path="assets/fonts/Minecraft.ttf"
            )

        # Chat bubbles
        self._chat_bubbles: dict[int, tuple[str, float]] = {}
        self._last_chat_id_seen: int = 0
        self._bubble_font = pg.font.Font("assets/fonts/Minecraft.ttf", 14)

    def get_player_front_rect(self) -> pg.Rect:

        player = self.game_manager.player
        if not player:
            return pg.Rect(0, 0, 0, 0)
        rect = player.animation.rect.copy()
        rect.y -= GameSettings.TILE_SIZE
        rect.height = GameSettings.TILE_SIZE
        return rect

    def get_entity_front_rect(
        self,
        base_rect: pg.Rect,
        facing: Direction | str,
        tiles: int = 1
    ) -> pg.Rect:
        """ 取得 entity 面前 tiles 格的矩形。 """

        r = base_rect.copy()
        dist = GameSettings.TILE_SIZE * tiles

        # Direction 可能是 enum，也可能是字串，所以統一轉大寫字串
        facing_str = facing.name if isinstance(facing, Direction) else str(facing)
        facing_str = facing_str.upper()

        if facing_str == "UP":
            r.y -= dist
            r.height = dist
        elif facing_str == "DOWN":
            r.y += base_rect.height
            r.height = dist
        elif facing_str == "LEFT":
            r.x -= dist
            r.width = dist
        elif facing_str == "RIGHT":
            r.x += base_rect.width
            r.width = dist

        return r

    def _toggle_navigation(self):
        self.navi.toggle()

    @override
    def enter(self):
        sound_manager.play_bgm("RBY 103 Pallet Town.ogg")
        if self.online_manager:
            self.online_manager.enter()

    @override
    def exit(self):
        if self.online_manager:
            self.online_manager.exit()


    @override
    def handle_event(self, event: pg.event.Event):
        pass


    @override
    def update(self, dt: float):

        # 1) Chat：T 開啟聊天視窗 + 更新輸入狀態
        if input_manager.key_pressed(pg.K_t):
            self.chat_overlay.open()

        self.chat_overlay.update(dt)

        # 2) Online chat -> 更新頭上泡泡資料（不管聊天室有沒有打開）
        if self.online_manager:
            try:
                msgs = self.online_manager.get_recent_chat(50)
                max_id = self._last_chat_id_seen
                now = time.monotonic()

                for m in msgs:
                    m_id = int(m.get("id", 0))
                    if m_id <= self._last_chat_id_seen:
                        continue

                    sender = int(m.get("from", -1))
                    text = str(m.get("text", ""))

                    if sender >= 0 and text:
                        # 保存最新訊息，顯示 5 秒
                        self._chat_bubbles[sender] = (text, now + 5.0)

                    if m_id > max_id:
                        max_id = m_id

                self._last_chat_id_seen = max_id
            except Exception:
                pass

        # 3) 聊天視窗開著：暫停其他遊戲操作（只讓 overlay 更新）
        if self.chat_overlay.is_open:
            self.setting_overlay.update(dt)
            self.bag_overlay.update(dt)
            return

        self.setting_overlay.update(dt)
        self.bag_overlay.update(dt)

        # 若 overlay 開著：只更新按鈕，並停止玩家/世界更新
        if self.setting_overlay.is_open or self.bag_overlay.is_open:
            self.btn_overlay.update(dt)
            self.backpack.update(dt)
            return

        # 5) 世界邏輯：玩家、敵人、背包（道具冷卻等）
        player = self.game_manager.player
        if player:
            player.update(dt)

        for enemy in self.game_manager.current_enemy_trainers:
            enemy.update(dt)

        self.game_manager.bag.update(dt)

        # 6) 地圖切換（Teleport / 進出建物等）
        old_key = self.current_map_key
        self.game_manager.try_switch_map()
        new_key = self.game_manager.current_map_key

        if new_key != old_key:
            # 更新 minimap
            self.current_map_key = new_key
            current_map = self.game_manager.current_map
            self.minimap.set_map_surface(current_map._surface)

        # 7) Online：回報自己位置（只要 player 存在 & online 啟用）
        if player and self.online_manager:
            self.online_manager.update(
                player.position.x,
                player.position.y,
                self.game_manager.current_map.path_name,
                player.get_direction_str().lower(),
                player.is_moving
            )

        # 8) Online：更新其他玩家的動畫狀態
        if self.online_manager and player:
            cur_map = self.game_manager.current_map.path_name

            # 只保留同一張地圖的玩家
            raw_players = self.online_manager.get_list_players()
            online_players: list[dict] = []
            for p in raw_players:
                if "id" not in p:
                    continue
                if p.get("map") != cur_map:
                    continue
                online_players.append(p)

            # 存快照給 draw 用（避免 draw 再去呼叫 online_manager）
            if online_players:
                self._online_snapshot = online_players

            active_ids: set[int] = set()

            for p in online_players:
                pid = int(p["id"])
                x = float(p.get("x", 0))
                y = float(p.get("y", 0))
                active_ids.add(pid)

                prev_x, prev_y = self.online_last_pos.get(pid, (x, y))
                self.online_last_pos[pid] = (x, y)  # 更新成最新位置（給泡泡/下一幀用）

                # 第一次看到這個 pid：建立動畫
                if pid not in self.online_anims:
                    self.online_anims[pid] = Animation(
                        "character/ow5.png",
                        ["down", "left", "right", "up"],
                        4,
                        (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
                    )
                    self.online_move_timer[pid] = 0.0
                    self.online_dirs[pid] = "down"

                anim = self.online_anims[pid]
                anim.update_pos(Position(x, y))

                dx = x - prev_x
                dy = y - prev_y

                dir_raw = str(p.get("dir", "")).lower().strip()
                has_dir = bool(dir_raw)

                moved = (dx * dx + dy * dy) > 0.1

                if has_dir:
                    if "up" in dir_raw:
                        dir_name = "up"
                    elif "down" in dir_raw:
                        dir_name = "down"
                    elif "left" in dir_raw:
                        dir_name = "left"
                    elif "right" in dir_raw:
                        dir_name = "right"
                    else:
                        dir_name = self.online_dirs.get(pid, "down")
                else:
                    # 備援推估方向
                    if moved:
                        if abs(dy) >= abs(dx):
                            dir_name = "down" if dy > 0 else "up"
                        else:
                            dir_name = "right" if dx > 0 else "left"
                    else:
                        dir_name = self.online_dirs.get(pid, "down")

                # moving 欄位如果 server 有給就用，否則用 moved 推估
                if "moving" in p:
                    is_moving = bool(p.get("moving", False))
                else:
                    is_moving = moved

                # 更新動畫狀態
                self.online_dirs[pid] = dir_name
                anim.switch(dir_name)
                anim.update(dt)

            # 清掉已離線或不在同地圖的玩家
            '''
            stale_ids = [pid for pid in self.online_anims.keys() if pid not in active_ids]
            for sid in stale_ids:
                self.online_anims.pop(sid, None)
                self.online_last_pos.pop(sid, None)
                self.online_move_timer.pop(sid, None)
                self.online_dirs.pop(sid, None)
            '''
        # 9) NPC 互動：玩家是否走進「敵訓練師面前」
        self.npc_in_front = None
        if player:
            pr = player.animation.rect
            for npc in self.game_manager.current_enemy_trainers:
                npc_front = self.get_entity_front_rect(
                    npc.animation.rect, npc.direction, tiles=1
                )
                if pr.colliderect(npc_front):
                    self.npc_in_front = npc
                    break

        # 按 Z 進 battle
        if self.npc_in_front and input_manager.key_pressed(pg.K_z):
            scene_manager.change_scene("battle")
            return

        # 10) Bush 偵測：站草叢 + 按 C 進 CatchScene
        self.in_bush = False
        if player:
            for b in self.game_manager.current_map.bush_rects:
                if player.animation.rect.colliderect(b):
                    self.in_bush = True
                    break

        if self.in_bush and input_manager.key_pressed(pg.K_c):
            scene_manager.change_scene("catch")

        # Heal Zone Detection + Auto Heal
        self.in_heal_zone = False
        if player:
            for r in getattr(self.game_manager.current_map, "heal_rects", []):
                if player.animation.rect.colliderect(r):
                    self.in_heal_zone = True
                    break

        if self.in_heal_zone:
            self._heal_tick += dt
            self._plus_timer += dt
            if self._heal_tick >= self.HEAL_INTERVAL:
                self._heal_tick = 0.0
            if self._plus_timer >= 0.2:
                self._plus_timer = 0.0

                bag = self.game_manager.bag

                for mon in bag._monsters_data:
                    before = mon["hp"]
                    mon["hp"] = min(mon["max_hp"], mon["hp"] + self.HEAL_AMOUNT)
                    print(mon["name"], before, "->", mon["hp"])
                
                # 偵測
                active_heal_rect = None
                for r in getattr(self.game_manager.current_map, "heal_rects", []):
                    if player.animation.rect.colliderect(r):
                        active_heal_rect = r
                        break
                r = active_heal_rect
                if r:
                    x = random.randint(r.left, r.right)
                    y = random.randint(r.top, r.bottom)
                    self._plus_fx.append([Position(x, y), 0.0])
        else:           
            # 離開 heal 區域就清掉 tick
            self._heal_tick = 0.0
            self._plus_timer = 0.0

        for fx in self._plus_fx:
            fx[0].y -= 25 * dt   # 往上飄
            fx[1] += dt

        self._plus_fx = [fx for fx in self._plus_fx if fx[1] < 0.6]

        # 11) Shop NPC：商店 overlay 開啟時，先更新 overlay，暫停其他互動
        if self.shop_overlay.visible:
            self.shop_overlay.update(dt)
            return

        # Z 互動（shop NPC）
        if player and input_manager.key_pressed(pg.K_z):
            self.shop_npc.try_interact(player.animation.rect)

        # 12) UI Buttons
        self.btn_overlay.update(dt)
        self.backpack.update(dt)

        if self.current_map_key == "map.tmx":
            self.nav_btn.update(dt)
            self.navi.update(dt)


    def _draw_chat_bubbles(self, screen: pg.Surface, camera: PositionCamera) -> None:
        """畫所有在線玩家（含自己）的聊天泡泡"""
        if not self.online_manager:
            return

        now = time.monotonic()

        # 1) 移除過期泡泡
        expired = [pid for pid, (_, ts) in self._chat_bubbles.items() if ts <= now]
        for pid in expired:
            self._chat_bubbles.pop(pid, None)

        if not self._chat_bubbles:
            return

        local_pid = self.online_manager.player_id if self.online_manager else -1

        # 2) 本地玩家泡泡（用 game_manager.player.position）
        if self.game_manager.player and local_pid in self._chat_bubbles:
            text, _ = self._chat_bubbles[local_pid]
            self._draw_chat_bubble_for_pos(
                screen, camera, self.game_manager.player.position, text, self._bubble_font
            )

        # 3) 其他玩家泡泡（用 online_last_pos）
        for pid, (text, _) in self._chat_bubbles.items():
            if pid == local_pid:
                continue

            pos_xy = self.online_last_pos.get(pid)
            if not pos_xy:
                continue

            px, py = pos_xy
            self._draw_chat_bubble_for_pos(
                screen, camera, Position(px, py), text, self._bubble_font
            )

    def _draw_chat_bubble_for_pos(
        self,
        screen: pg.Surface,
        camera: PositionCamera,
        world_pos: Position,
        text: str,
        font: pg.font.Font
    ) -> None:
        """在 world_pos 角色頭上畫一個文字泡泡"""
        # 世界座標 -> 螢幕座標
        pos = camera.transform_position_as_position(world_pos)

        text_surf = font.render(text, True, (0, 0, 0))
        padding = 4
        w = text_surf.get_width() + padding * 2
        h = text_surf.get_height() + padding * 2

        # 泡泡位置：角色頭上（往上偏移一格）
        x = pos.x
        y = pos.y - h - 4

        # 白底 + 黑框（半透明）
        bubble = pg.Surface((w, h), pg.SRCALPHA)
        bubble.fill((255, 255, 255, 230))
        pg.draw.rect(bubble, (0, 0, 0), bubble.get_rect(), 2)

        screen.blit(bubble, (x, y))
        screen.blit(text_surf, (x + padding, y + padding))


    @override
    def draw(self, screen: pg.Surface):

        if self.game_manager.player:
            camera = self.game_manager.player.camera
        else:
            camera = PositionCamera(0, 0)

        self.game_manager.current_map.draw(screen, camera)

        if self.game_manager.player:
            self.game_manager.player.draw(screen, camera)

        for enemy in self.game_manager.current_enemy_trainers:
            enemy.draw(screen, camera)

        self.shop_npc.draw(screen, camera)

        # NPC 警告驚嘆號
        if self.npc_in_front and self.game_manager.player:
            cam = self.game_manager.player.camera
            npc_rect = self.npc_in_front.animation.rect
            pos = cam.transform_position_as_position(
                Position(npc_rect.centerx, npc_rect.top - 40)
            )
            self.warning_sprite.update_pos(pos)
            self.warning_sprite.draw(screen)

        # 草叢提示
        if self.in_bush and self.game_manager.player:
            cam = self.game_manager.player.camera
            pr = self.game_manager.player.animation.rect
            pos = cam.transform_position_as_position(
                Position(pr.centerx, pr.top - 20)
            )
            self.bush_hint_sprite.update_pos(pos)
            self.bush_hint_sprite.draw(screen)

        # 7) Navigation path
        self.navi.draw(screen)

        # 8) 線上玩家 + 頭上泡泡
        if self.online_manager and self.game_manager.player:
            camera = self.game_manager.player.camera
            for p in getattr(self, "_online_snapshot", []):
                pid = int(p["id"])
                anim = self.online_anims.get(pid)
                if anim:
                    anim.draw(screen, camera)

            # 玩家畫完後畫泡泡
            self._draw_chat_bubbles(screen, camera)

        # 小地圖
        if self.game_manager.player:
            self.minimap.draw(screen, self.game_manager.player.position)

        # 10) 導航按鈕（只在 map.tmx）
        if self.current_map_key == "map.tmx":
            self.nav_btn.draw(screen)
            txt = self.font.render("NAVI", True, (0, 0, 0))
            hb = self.nav_btn.hitbox
            screen.blit(
                txt,
                (hb.centerx - txt.get_width() // 2,
                 hb.centery - txt.get_height() // 2)
            )

        
        if self.setting_overlay.is_open:
            self.setting_scene.draw(screen)

        self.game_manager.bag.draw(screen)
        self.btn_overlay.draw(screen)
        self.backpack.draw(screen)
        self.setting_overlay.draw(screen)
        self.bag_overlay.draw(screen)
        self.chat_overlay.draw(screen)
        self.shop_overlay.draw(screen)

        for pos, age in self._plus_fx:
            p = camera.transform_position_as_position(pos)
            img = self._plus_img.copy()
            img.set_alpha(int(255 * (1 - age / 0.6)))
            screen.blit(img, (p.x - 8, p.y - 8))