from __future__ import annotations
import pygame as pg
import random
from typing import override

from src.scenes.scene import Scene
from src.utils import GameSettings
from src.core.managers.game_manager import GameManager
from src.entities.enemy_trainer import EnemyTrainer
from src.core.services import scene_manager, input_manager
from src.interface.components import Button


class BattleScene(Scene):
    def __init__(self, game_manager: GameManager, enemy: EnemyTrainer):
        super().__init__()
        self.game_manager = game_manager
        self.enemy = enemy
        self.turn = "player"
        self.cooldown = 0.0
        self.player_shake = 0.0
        self.enemy_shake = 0.0

        # 目前場上這一隻的即時數值
        self.player_hp = 0
        self.player_atk = 0
        self.enemy_hp = 0
        self.enemy_atk = 0

        # 藥水效果
        self.defense_active = False
        self.strength_active = False

        # 底部對話框訊息（藥水使用、屬性相剋等等）
        self.action_message: str | None = None

        # 勝負畫面
        self.result_state: str | None = None  # "win" / "lose" / None
        self.result_timer: float = 0.0

        # 勝利獎勵文字
        self.reward_message: str | None = None

        # 進化演出 / 選擇用
        self.evolving: bool = False          # true 時會閃爍
        self.evolve_timer: float = 0.0       # 閃爍多久
        self.evolve_choice_pending: bool = False  # 是否正在問你要不要進化
        self.evolve_next_idx: int | None = None   # 要進化到的 sprite 編號

        self.evolve_old_name: str = ""
        self.evolve_new_name: str = ""

        self.font = pg.font.SysFont("arial", 24)
        self.small_font = pg.font.SysFont("arial", 18)

        # 背景圖
        self.bg = pg.image.load("assets/images/backgrounds/background1.png").convert()

        # 雙方隊伍及目前出場索引
        self.player_team: list[dict] = []
        self.enemy_team: list[dict] = []
        self.player_team_indices: list[int] = []   # 對應到背包裡的 index
        self.player_index: int = 0
        self.enemy_index: int = 0

        # 目前出場的怪物資料 / 圖片
        self.player_mon: dict | None = None
        self.enemy_mon: dict | None = None
        self.player_sprite: pg.Surface | None = None
        self.enemy_sprite: pg.Surface | None = None

        # 主按鈕：攻擊 / ITEM / SWITCH / 逃跑
        self.attack_btn: Button | None = None
        self.item_btn: Button | None = None
        self.switch_btn: Button | None = None
        self.run_btn: Button | None = None

        # ITEM 子選單按鈕
        self.heal_btn: Button | None = None
        self.str_btn: Button | None = None
        self.def_btn: Button | None = None
        self.item_menu_open: bool = False
        self._item_panel_rect: pg.Rect | None = None

        # SWITCH 子選單按鈕（選怪）
        self.switch_buttons: list[Button] = []
        self.switch_menu_open: bool = False
        self._switch_panel_rect: pg.Rect | None = None

        # 進化 Yes/No 按鈕
        self.evolve_yes_btn: Button | None = None
        self.evolve_no_btn: Button | None = None

        # === 選隊伍 ===
        self.select_mode: bool = False               # True 表示還在選怪
        self.selected_indices: list[int] = []        # 從背包選出來的 index（最多 3）
        self.select_buttons: list[Button] = []       # 每一隻背包怪的一個 Button
        self.select_confirm_btn: Button | None = None
        self.select_message: str | None = None       # 選隊伍畫面底部訊息
        self.select_background: pg.Surface | None = None
        self.select_focus_idx: int | None = None

        # === NEW: 沒有怪可選的提示 ===
        self.no_monsters: bool = False
        self.no_monsters_timer: float = 0.0

    @override
    def enter(self) -> None:
        # 重置狀態
        self.turn = "player"
        self.cooldown = 0.0
        self.player_shake = 0.0
        self.enemy_shake = 0.0
        self.result_state = None
        self.result_timer = 0.0
        self.evolving = False
        self.evolve_timer = 0.0
        self.evolve_choice_pending = False
        self.evolve_next_idx = None
        self.defense_active = False
        self.strength_active = False
        self.item_menu_open = False
        self.switch_menu_open = False
        self.action_message = None
        self.reward_message = None

        self.player_team = []
        self.player_team_indices = []
        self.player_index = 0
        self.player_mon = None
        self.player_sprite = None
        self.player_hp = 0
        self.player_atk = 0

        self.no_monsters = False
        self.no_monsters_timer = 0.0

        # ========== 有沒有怪可以選 ==========
        bag = self.game_manager.bag
        bag_mons = bag._monsters_data
        self.select_background = pg.image.load("assets/images/backgrounds/background4.jpg").convert()

        # 若背包沒有怪：顯示訊息「沒有怪可以選」→ 短暫停留後回 GameScene
        if not bag_mons:
            self.select_mode = False
            self.no_monsters = True
            self.no_monsters_timer = 1.5  # 停 1.5 秒再回去
            self.action_message = "No monster to choose..."
        else:
            # 有怪 → 啟動「選隊伍模式」
            self.select_mode = True
            self.selected_indices = []
            self.select_buttons.clear()
            self.select_message = "Choose up to 3 monsters."

            btn_w, btn_h = 300, 40
            start_x = 80
            start_y = 120
            gap = 10

            for i, mon in enumerate(bag_mons):
                y = start_y + i * (btn_h + gap)

                def make_cb(idx: int):
                    def _cb():
                        self._on_toggle_select_mon(idx)
                    return _cb

                btn = Button(
                    img_path="UI/raw/UI_Flat_Button02a_3.png",
                    img_hovered_path="UI/raw/UI_Flat_Button02a_2.png",
                    x=start_x,
                    y=y,
                    width=btn_w,
                    height=btn_h,
                    on_click=make_cb(i),
                )
                self.select_buttons.append(btn)

            # CONFIRM 按鈕
            confirm_w, confirm_h = 160, 45
            cx = GameSettings.SCREEN_WIDTH // 2
            cy = GameSettings.SCREEN_HEIGHT - 80
            self.select_confirm_btn = Button(
                img_path="UI/raw/UI_Flat_Button02a_3.png",
                img_hovered_path="UI/raw/UI_Flat_Button02a_2.png",
                x=cx - confirm_w // 2 + 200,
                y=cy,
                width=confirm_w,
                height=confirm_h,
                on_click=self._on_confirm_team,
            )

        # ========== 敵方隊伍：從清單隨機挑 3 隻 ==========
        enemy_mon_list = [
            {"name": "Pikachu","max_hp": 100,"level": 25,"sprite_path": "menu_sprites/menusprite1.png","element": "Electric"},
            {"name": "Charizard","max_hp": 200,"level": 36,"sprite_path": "menu_sprites/menusprite2.png","element": "Fire"},
            {"name": "Blastoise","max_hp": 180,"level": 32,"sprite_path": "menu_sprites/menusprite3.png","element": "Water"},
            {"name": "Venusaur","max_hp": 160,"level": 30,"sprite_path": "menu_sprites/menusprite4.png","element": "Grass"},
            {"name": "Gengar","max_hp": 140,"level": 28,"sprite_path": "menu_sprites/menusprite5.png","element": "Water"},
            {"name": "Dragonite","max_hp": 220,"level": 40,"sprite_path": "menu_sprites/menusprite6.png","element": "Fire"},
        ]

        self.enemy_team = []
        sample = random.sample(enemy_mon_list, k=min(3, len(enemy_mon_list)))
        for template in sample:
            enemy_level = random.randint(10, 40)
            base_tpl_level = max(1, int(template["level"]))
            base_tpl_hp = int(template["max_hp"])
            enemy_max_hp = base_tpl_hp * enemy_level // base_tpl_level
            enemy_max_hp = max(10, enemy_max_hp)

            enemy_atk = max(1, enemy_level // 2)

            mon = {
                "name": template["name"],
                "level": enemy_level,
                "hp": enemy_max_hp,
                "max_hp": enemy_max_hp,
                "sprite_path": template["sprite_path"],
                "element": template.get("element"),
                "atk": enemy_atk,
            }
            self.enemy_team.append(mon)

        self.enemy_index = 0
        self.enemy_mon = self.enemy_team[self.enemy_index]
        self.enemy_hp = self.enemy_mon["hp"]
        self.enemy_atk = self.enemy_mon["atk"]
        self.enemy_sprite = self._load_monster_sprite(self.enemy_mon)

        # ---------- 共用按鈕（Attack / Item / Switch / Run） ----------
        btn_w, btn_h = 90, 45
        gap = 30
        base_y = GameSettings.SCREEN_HEIGHT - 40 - btn_h
        center_x = GameSettings.SCREEN_WIDTH // 2

        # 四顆排成一列：ATTACK / ITEM / SWITCH / RUN
        total_w = 4 * btn_w + 3 * gap
        start_x = center_x - total_w // 2

        self.attack_btn = Button(
            img_path="UI/raw/UI_Flat_Button02a_3.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_2.png",
            x=start_x,
            y=base_y,
            width=btn_w,
            height=btn_h,
            on_click=self._on_attack
        )

        self.item_btn = Button(
            img_path="UI/raw/UI_Flat_Button02a_3.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_2.png",
            x=start_x + (btn_w + gap),
            y=base_y,
            width=btn_w,
            height=btn_h,
            on_click=self._on_toggle_item_menu,
        )

        self.switch_btn = Button(
            img_path="UI/raw/UI_Flat_Button02a_3.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_2.png",
            x=start_x + 2 * (btn_w + gap),
            y=base_y,
            width=btn_w,
            height=btn_h,
            on_click=self._on_toggle_switch_menu,
        )

        self.run_btn = Button(
            img_path="UI/raw/UI_Flat_Button02a_3.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_2.png",
            x=start_x + 3 * (btn_w + gap),
            y=base_y,
            width=btn_w,
            height=btn_h,
            on_click=self._on_run
        )

        # ---------- 道具小選單：Heal / STR / DEF ----------
        box_h = 110  # 下方對話框高度
        # 右下角 panel
        panel_w, panel_h = 220, 140
        panel_x = GameSettings.SCREEN_WIDTH - panel_w - 20
        panel_y = GameSettings.SCREEN_HEIGHT - box_h - panel_h - 20
        self._item_panel_rect = pg.Rect(panel_x, panel_y, panel_w, panel_h)

        sub_w, sub_h = panel_w - 40, 35
        sub_x = panel_x + (panel_w - sub_w) // 2
        sub_y0 = panel_y + 30  # panel 上方留 title 空間

        self.heal_btn = Button(
            img_path="UI/raw/UI_Flat_Button02a_2.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_1.png",
            x=sub_x,
            y=sub_y0,
            width=sub_w,
            height=sub_h,
            on_click=self._use_heal_potion,
        )

        self.str_btn = Button(
            img_path="UI/raw/UI_Flat_Button02a_2.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_1.png",
            x=sub_x,
            y=sub_y0 + sub_h + 8,
            width=sub_w,
            height=sub_h,
            on_click=self._use_strength_potion,
        )

        self.def_btn = Button(
            img_path="UI/raw/UI_Flat_Button02a_2.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_1.png",
            x=sub_x,
            y=sub_y0 + 2 * (sub_h + 8),
            width=sub_w,
            height=sub_h,
            on_click=self._use_defense_potion,
        )

        # ---------- 切換怪小選單（SWITCH） ----------
        self.switch_buttons.clear()
        sw_panel_w, sw_panel_h = 220, 140
        sw_panel_x = GameSettings.SCREEN_WIDTH - panel_w - 20
        sw_panel_y = GameSettings.SCREEN_HEIGHT - box_h - panel_h - 20
        self._switch_panel_rect = pg.Rect(sw_panel_x, sw_panel_y, sw_panel_w, sw_panel_h)

        sw_sub_w, sw_sub_h = sw_panel_w - 40, 35
        sw_sub_x = sw_panel_x + (sw_panel_w - sw_sub_w) // 2
        sw_sub_y0 = sw_panel_y + 30

        for i in range(3):
            y = sw_sub_y0 + i * (sw_sub_h + 8)

            def make_cb(idx: int):
                def _cb():
                    self._switch_player_mon(idx)
                return _cb

            btn = Button(
                img_path="UI/raw/UI_Flat_Button02a_2.png",
                img_hovered_path="UI/raw/UI_Flat_Button02a_1.png",
                x=sw_sub_x,
                y=y,
                width=sw_sub_w,
                height=sw_sub_h,
                on_click=make_cb(i),
            )
            self.switch_buttons.append(btn)

        # ---------- 進化選項按鈕 ----------
        choice_w, choice_h = 100, 45
        cx = GameSettings.SCREEN_WIDTH // 2
        cy = GameSettings.SCREEN_HEIGHT // 2 + 60
        self.evolve_yes_btn = Button(
            img_path="UI/raw/UI_Flat_Button02a_3.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_2.png",
            x=cx - choice_w - 10,
            y=cy,
            width=choice_w,
            height=choice_h,
            on_click=self._on_choose_evolve_yes,
        )
        self.evolve_no_btn = Button(
            img_path="UI/raw/UI_Flat_Button02a_3.png",
            img_hovered_path="UI/raw/UI_Flat_Button02a_2.png",
            x=cx + 10,
            y=cy,
            width=choice_w,
            height=choice_h,
            on_click=self._on_choose_evolve_no,
        )

    @override
    def exit(self) -> None:
        pass

    # ========== 戰前選隊伍 ==========

    def _on_toggle_select_mon(self, idx: int) -> None:
        """在選隊伍畫面中點某一隻怪：勾選 / 取消勾選"""
        self.select_focus_idx = idx

        if idx in self.selected_indices:
            self.selected_indices.remove(idx)
        else:
            if len(self.selected_indices) >= 3:
                self.select_message = "You can only choose up to 3."
                return
            self.selected_indices.append(idx)

    def _on_confirm_team(self) -> None:
        """按下 CONFIRM：用 selected_indices 建立 player_team，開始戰鬥"""
        if not self.selected_indices:
            self.select_message = "Select at least 1 monster!"
            return

        bag = self.game_manager.bag
        bag_mons = bag._monsters_data

        self.player_team = []
        self.player_team_indices = []

        for idx in self.selected_indices[:3]:
            if idx < 0 or idx >= len(bag_mons):
                continue
            base = bag_mons[idx]
            mon = dict(base)

            max_hp = int(mon.get("max_hp", mon.get("hp", 50)))
            hp = int(mon.get("hp", max_hp))
            level = int(mon.get("level", 10))
            atk = int(mon.get("atk", max(1, level // 2)))

            mon["max_hp"] = max_hp
            mon["hp"] = hp
            mon["level"] = level
            mon["atk"] = atk

            self.player_team.append(mon)
            self.player_team_indices.append(idx)

        if not self.player_team:
            self.select_message = "No valid monster selected!"
            return

        # 設定第一隻上場
        self.player_index = 0
        self.player_mon = self.player_team[self.player_index]
        self.player_hp = self.player_mon["hp"]
        self.player_atk = self.player_mon["atk"]
        self.player_sprite = self._load_monster_sprite(self.player_mon)

        # 結束選隊伍模式，正式開始戰鬥
        self.select_mode = False
        self.select_message = None

    # ========== 玩家操作 ==========

    def _on_attack(self) -> None:
        """玩家選擇攻擊"""
        if self.select_mode or self.no_monsters:
            return
        if self.turn != "player" or self.result_state is not None or self.evolve_choice_pending:
            return

        dmg, mul = self._calc_damage(self.player_mon, self.enemy_mon, self.player_atk)

        # 力量藥水：下一次攻擊 x3
        if self.strength_active:
            dmg *= 3
            self.strength_active = False

        self.enemy_hp = max(0, self.enemy_hp - dmg)
        self.enemy_mon["hp"] = self.enemy_hp
        self.enemy_shake = 0.2

        # 顯示「效果絕佳 / 效果不佳 / 沒有效果」
        effect_msg = self._effectiveness_text(mul)
        self.action_message = effect_msg

        # 敵人這隻倒了
        if self.enemy_hp <= 0:
            self._on_enemy_fainted()
            return

        # 換成敵人回合
        self.turn = "enemy"
        self.cooldown = 1.0

    def _on_run(self) -> None:
        """玩家逃跑"""
        if self.select_mode or self.no_monsters:
            return
        if self.turn != "player" or self.result_state is not None or self.evolve_choice_pending:
            return

        self._sync_back_to_bag()
        scene_manager.change_scene("game")

    def _on_toggle_item_menu(self) -> None:
        """按下 ITEM：開關道具小選單"""
        if self.select_mode or self.no_monsters:
            return
        if self.turn != "player" or self.result_state is not None or self.evolve_choice_pending:
            return
        self.item_menu_open = not self.item_menu_open
        if self.item_menu_open:
            self.switch_menu_open = False

    def _on_toggle_switch_menu(self) -> None:
        """按下 SWITCH：開關換怪小選單"""
        if self.select_mode or self.no_monsters:
            return
        if self.turn != "player" or self.result_state is not None or self.evolve_choice_pending:
            return
        self.switch_menu_open = not self.switch_menu_open
        if self.switch_menu_open:
            self.item_menu_open = False

    # ---------- 三種藥水（用藥水也算一回合） ----------
    def _use_heal_potion(self) -> None:
        """使用 Heal Potion：回復 HP（消耗本回合）"""
        if self.select_mode or self.no_monsters:
            return
        if self.turn != "player" or self.result_state is not None or self.evolve_choice_pending:
            return

        bag = self.game_manager.bag
        if not bag.consume_item("Heal Potion", 1):
            print("No Heal Potion left!")
            self.action_message = "No Heal Potion left!"
            return

        heal_amount = 30
        self.player_hp = min(self.player_mon["max_hp"], self.player_hp + heal_amount)
        self.player_mon["hp"] = self.player_hp

        print(f"Used Heal Potion! +{heal_amount} HP, now {self.player_hp}/{self.player_mon['max_hp']}")
        self.action_message = f"Healed +{heal_amount} HP"

        # 用藥水也算一回合 → 進入敵人回合
        self.item_menu_open = False
        self.turn = "enemy"
        self.cooldown = 1.0

    def _use_strength_potion(self) -> None:
        """使用 Strength Potion"""
        if self.select_mode or self.no_monsters:
            return
        if self.turn != "player" or self.result_state is not None or self.evolve_choice_pending:
            return

        bag = self.game_manager.bag
        if not bag.consume_item("Strength Potion", 1):
            print("No Strength Potion left!")
            self.action_message = "No Strength Potion left!"
            return

        self.strength_active = True
        print("Used Strength Potion! Next attack damage x3.")
        self.action_message = "Next attack x3!"

        self.item_menu_open = False
        self.turn = "enemy"
        self.cooldown = 1.0

    def _use_defense_potion(self) -> None:
        """使用 Defense Potion"""
        if self.select_mode or self.no_monsters:
            return
        if self.turn != "player" or self.result_state is not None or self.evolve_choice_pending:
            return

        bag = self.game_manager.bag
        if not bag.consume_item("Defense Potion", 1):
            print("No Defense Potion left!")
            self.action_message = "No Defense Potion left!"
            return

        self.defense_active = True
        print("Used Defense Potion! Next enemy attack damage will be reduced.")
        self.action_message = "Defense up! Next hit reduced."

        self.item_menu_open = False
        self.turn = "enemy"
        self.cooldown = 1.0

    def _switch_player_mon(self, idx: int) -> None:
        if self.select_mode or self.no_monsters:
            return
        if self.turn != "player" or self.result_state is not None or self.evolve_choice_pending:
            return
        if idx < 0 or idx >= len(self.player_team):
            return
        if idx == self.player_index:
            return

        target = self.player_team[idx]
        if target["hp"] <= 0:
            print("That monster has fainted and cannot fight!")
            return

        self.player_index = idx
        self.player_mon = target
        self.player_hp = target["hp"]
        self.player_atk = target.get("atk", max(1, target.get("level", 10) // 2))
        self.player_sprite = self._load_monster_sprite(self.player_mon)

        # 換怪不算一回合
        self.action_message = None
        self.switch_menu_open = False

    # ========== 進化選擇 ==========
    def _on_choose_evolve_yes(self) -> None:
        """玩家按下要進化"""
        if not self.evolve_choice_pending or not self.player_mon:
            return

        cur_idx = self._get_sprite_index(self.player_mon)
        next_idx = self.evolve_next_idx

        if not next_idx or next_idx == cur_idx:
            self.evolve_choice_pending = False
            self.evolve_next_idx = None
            return

        self._apply_evolution(self.player_mon, cur_idx, next_idx)

        self.player_hp = self.player_mon["hp"]
        self.player_atk = self.player_mon["atk"]
        self.player_sprite = self._load_monster_sprite(self.player_mon)

        self._sync_back_to_bag()

        self.evolve_choice_pending = False
        self.evolve_next_idx = None

    def _on_choose_evolve_no(self) -> None:
        """玩家按下不要進化"""
        if not self.evolve_choice_pending:
            return
        self.evolve_choice_pending = False
        self.evolve_next_idx = None
        self._sync_back_to_bag()

    # ========== 雙方怪物倒下時的處理 ==========

    def _give_win_rewards(self) -> None:
        """
        打贏全部敵人時給獎勵：
        - Coins
        - 再隨機給一種道具
        """
        bag = self.game_manager.bag

        # Coins
        coin_reward = random.randint(3, 10)
        coins_item = None

        for item in bag._items_data:
            if item.get("name") == "Coins":
                coins_item = item
                break

        if coins_item:
            coins_item["count"] += coin_reward
        else:
            bag._items_data.append({
                "name": "Coins",
                "count": coin_reward,
                "sprite_path": "ingame_ui/coin.png",
            })

        # 隨機道具
        reward_items = [
            ("Pokeball", "ingame_ui/ball.png"),
            ("Heal Potion", "ingame_ui/potion.png"),
            ("Strength Potion", "ingame_ui/potion.png"),
            ("Defense Potion", "ingame_ui/potion.png"),
        ]
        item_name, sprite_path = random.choice(reward_items)
        item_count = random.randint(2, 5)

        target_item = None
        for item in bag._items_data:
            if item.get("name") == item_name:
                target_item = item
                break

        if target_item:
            target_item["count"] += item_count
        else:
            bag._items_data.append({
                "name": item_name,
                "count": item_count,
                "sprite_path": sprite_path,
            })

        self.reward_message = f"+{coin_reward} Coins & +{item_count} {item_name}!"

    def _on_enemy_fainted(self) -> None:
        """敵方目前這一隻被打倒"""
        self.enemy_mon["hp"] = 0

        self._reward_on_kill()

        alive_indices = [i for i, m in enumerate(self.enemy_team) if m["hp"] > 0]

        if not alive_indices:
            self._give_win_rewards()
            self.result_state = "win"
            self.result_timer = 2.0
            self.action_message = None
            return

        self.enemy_index = alive_indices[0]
        self.enemy_mon = self.enemy_team[self.enemy_index]
        self.enemy_hp = self.enemy_mon["hp"]
        self.enemy_atk = self.enemy_mon.get("atk", max(1, self.enemy_mon.get("level", 10) // 2))
        self.enemy_sprite = self._load_monster_sprite(self.enemy_mon)

        self.turn = "enemy"
        self.cooldown = 1.0
        self.action_message = None

    def _on_player_fainted(self) -> None:
        """我方目前這一隻被打倒"""
        self.player_mon["hp"] = 0

        alive_indices = [i for i, m in enumerate(self.player_team) if m["hp"] > 0]
        if not alive_indices:
            self.result_state = "lose"
            self.result_timer = 2.0
            self._sync_back_to_bag()
            self.action_message = None
            return

        self.player_index = alive_indices[0]
        self.player_mon = self.player_team[self.player_index]
        self.player_hp = self.player_mon["hp"]
        self.player_atk = self.player_mon.get("atk", max(1, self.player_mon.get("level", 10) // 2))
        self.player_sprite = self._load_monster_sprite(self.player_mon)

        self.turn = "player"
        self.action_message = None

    # ========== 元素相剋 & 傷害計算 ==========

    def _element_multiplier(self, atk_elem: str | None, def_elem: str | None) -> float:
        """
        簡單版相剋表：
        Water > Fire, Fire > Grass, Grass > Water, Electric > Water
        其他 → 1.0
        """
        chart: dict[str, dict[str, float]] = {
            "Water":   {"Fire": 3.0, "Grass": 0.2},
            "Fire":    {"Grass": 3.0, "Water": 0.2},
            "Grass":   {"Water": 3.0, "Fire": 0.2},
            "Electric": {"Water": 3.0},
        }
        if not atk_elem or not def_elem:
            return 1.0
        return chart.get(atk_elem, {}).get(def_elem, 1.0)

    def _effectiveness_text(self, mul: float) -> str | None:
        if mul == 0:
            return None
        if mul > 1.0:
            return "Super effective!"
        if mul < 1.0:
            return "Not effective..."
        return None

    def _calc_damage(self, attacker: dict, defender: dict, base_atk: int) -> tuple[int, float]:
        """
        把 element 相剋套進去，算出實際傷害
        回傳：(傷害, 相剋倍率)
        """
        atk_elem = attacker.get("element")
        def_elem = defender.get("element")
        mul = self._element_multiplier(atk_elem, def_elem)

        dmg = max(1, base_atk)
        dmg = int(dmg * mul)
        dmg = max(1, dmg)
        return dmg, mul

    # ========== 進化 ==========

    def _get_sprite_index(self, mon: dict) -> int:
        path = mon.get("sprite_path", "")
        if "menusprite" not in path:
            return 0
        digits = "".join(ch for ch in path if ch.isdigit())
        if not digits:
            return 0
        return int(digits)

    def _set_sprite_index(self, mon: dict, idx: int) -> None:
        mon["sprite_path"] = f"menu_sprites/menusprite{idx}.png"

    def _find_evolution_target(self, mon: dict) -> int | None:
        level = int(mon.get("level", 1))
        idx = self._get_sprite_index(mon)
        if idx <= 0:
            return None

        CHAINS = [
            [1, 2, 3],
            [7, 8, 9],
            [10, 11],
            [12, 13, 14],
            [15, 16],
        ]

        chain = None
        for ch in CHAINS:
            if idx in ch:
                chain = ch
                break
        if chain is None:
            return None

        cur_pos = chain.index(idx)
        if cur_pos == len(chain) - 1:
            return None

        min_level = 10 + cur_pos * 20
        if level < min_level:
            return None

        return chain[cur_pos + 1]

    def _apply_evolution(self, mon: dict, old_idx: int, new_idx: int) -> None:
        self.evolve_old_name = mon.get("name", "???")

        self._set_sprite_index(mon, new_idx)

        level = int(mon.get("level", 1))
        max_hp = int(mon.get("max_hp", mon.get("hp", 50)))
        atk = int(mon.get("atk", max(1, level // 2)))
        bonus_hp = 30
        bonus_atk = 5

        new_max_hp = max_hp + bonus_hp
        mon["max_hp"] = new_max_hp
        mon["hp"] = new_max_hp
        mon["atk"] = atk + bonus_atk

        mon["evolution_stage"] = int(mon.get("evolution_stage", 0)) + 1

        self.evolve_new_name = mon.get("name", self.evolve_old_name)

        self.evolving = True
        self.evolve_timer = 2.0

    def _reward_on_kill(self) -> None:
        if not self.player_mon:
            return

        level = int(self.player_mon.get("level", 1)) + 1
        self.player_mon["level"] = level

        self.player_hp = int(self.player_mon.get("hp", self.player_hp))
        self.player_atk = int(self.player_mon.get("atk", self.player_atk))
        self.player_sprite = self._load_monster_sprite(self.player_mon)

        next_idx = self._find_evolution_target(self.player_mon)
        if next_idx is not None:
            self.evolve_choice_pending = True
            self.evolve_next_idx = next_idx
        else:
            self.evolve_choice_pending = False
            self.evolve_next_idx = None

        self._sync_back_to_bag()

    # ========== 把目前隊伍寫回背包 ==========
    def _sync_back_to_bag(self) -> None:
        """用 player_team_indices 對應回正確的背包格子"""
        bag = self.game_manager.bag
        if not bag._monsters_data:
            return
        for i, mon in enumerate(self.player_team):
            if i >= len(self.player_team_indices):
                break
            bag_idx = self.player_team_indices[i]
            if bag_idx < 0 or bag_idx >= len(bag._monsters_data):
                continue
            bag_mon = bag._monsters_data[bag_idx]
            bag_mon["hp"] = mon.get("hp", bag_mon.get("hp", 0))
            bag_mon["max_hp"] = mon.get("max_hp", bag_mon.get("max_hp", 0))
            bag_mon["level"] = mon.get("level", bag_mon.get("level", 1))
            bag_mon["sprite_path"] = mon.get("sprite_path", bag_mon.get("sprite_path"))
            if "atk" in mon:
                bag_mon["atk"] = mon["atk"]
            if "evolution_stage" in mon:
                bag_mon["evolution_stage"] = mon["evolution_stage"]
            if "element" in mon:
                bag_mon["element"] = mon["element"]

    # ========== 載入怪物圖片 ==========
    def _load_monster_sprite(self, mon: dict) -> pg.Surface:
        path = mon["sprite_path"]

        if "menu_sprites/menusprite" in path:
            filename = path.replace("menu_sprites/menusprite", "")
            path = f"sprites/sprite{filename}"

        if not path.startswith("assets/"):
            path = "assets/images/" + path

        try:
            sprite = pg.image.load(path).convert_alpha()
        except Exception as e:
            print(f"[BattleScene] Failed to load sprite: {e}")
            sprite = pg.Surface((64, 64), pg.SRCALPHA)
            sprite.fill((0, 255, 0))

        scale = 3
        w, h = sprite.get_size()
        return pg.transform.scale(sprite, (w * scale, h * scale))

    # ========== 畫狀態框（有顯示屬性） ==========
    def _draw_status_box(
        self, screen: pg.Surface, mon: dict, x: int, y: int,
        align_right: bool = False
    ):
        box_w, box_h = 220, 70
        if align_right:
            rect = pg.Rect(x - box_w, y, box_w, box_h)
        else:
            rect = pg.Rect(x, y, box_w, box_h)

        pg.draw.rect(screen, (255, 255, 255), rect)
        pg.draw.rect(screen, (0, 0, 0), rect, 2)

        name = mon.get("name", "???")
        elem = mon.get("element")
        display_name = f"{name} ({elem})" if elem else name

        name_text = self.small_font.render(display_name, True, (0, 0, 0))
        level_text = self.small_font.render(f"Lv.{mon['level']}", True, (0, 0, 0))

        screen.blit(name_text, (rect.x + 8, rect.y + 5))
        screen.blit(level_text, (rect.right - level_text.get_width() - 8, rect.y + 5))

        hp = mon["hp"]
        max_hp = mon["max_hp"]
        ratio = max(0.0, min(1.0, hp / max_hp)) if max_hp > 0 else 0

        bar_x = rect.x + 8
        bar_y = rect.y + 30
        bar_w = rect.w - 16
        bar_h = 12

        pg.draw.rect(screen, (100, 100, 100), (bar_x, bar_y, bar_w, bar_h))
        pg.draw.rect(screen, (0, 200, 0), (bar_x, bar_y, int(bar_w * ratio), bar_h))

        hp_text = self.small_font.render(f"{hp}/{max_hp}", True, (0, 0, 0))
        screen.blit(hp_text, (bar_x, bar_y + bar_h + 2))

    # ========== 每幀更新 ==========

    @override
    def update(self, dt: float) -> None:
        # 沒有怪可選 → 顯示一段時間後回 GameScene
        if self.no_monsters:
            self.no_monsters_timer -= dt
            if self.no_monsters_timer <= 0:
                scene_manager.change_scene("game")
            return

        # 戰前選隊伍模式
        if self.select_mode:
            for btn in self.select_buttons:
                btn.update(dt)
            if self.select_confirm_btn:
                self.select_confirm_btn.update(dt)
            return

        # 進化動畫時間
        if self.evolving:
            self.evolve_timer -= dt
            if self.evolve_timer <= 0:
                self.evolving = False

        # 若正在詢問進化
        if self.evolve_choice_pending:
            if self.evolve_yes_btn:
                self.evolve_yes_btn.update(dt)
            if self.evolve_no_btn:
                self.evolve_no_btn.update(dt)
            return

        # 勝負畫面：倒數後離開
        if self.result_state is not None:
            self.result_timer -= dt
            if self.result_timer <= 0:
                self._sync_back_to_bag()
                scene_manager.change_scene("game")
            return

        # 抖動時間
        if self.player_shake > 0:
            self.player_shake = max(0.0, self.player_shake - dt)
        if self.enemy_shake > 0:
            self.enemy_shake = max(0.0, self.enemy_shake - dt)

        # ===== 敵人回合 =====
        if self.turn == "enemy":
            self.cooldown -= dt
            if self.cooldown <= 0:
                dmg, mul = self._calc_damage(self.enemy_mon, self.player_mon, self.enemy_atk)

                if self.defense_active:
                    dmg = max(1, dmg // 2)
                    self.defense_active = False

                self.player_hp = max(0, self.player_hp - dmg)
                self.player_mon["hp"] = self.player_hp
                self.player_shake = 0.2

                self.action_message = self._effectiveness_text(mul)

                if self.player_hp <= 0:
                    self._on_player_fainted()
                    return

                self.turn = "player"
            return

        # ===== 玩家回合 =====
        if self.turn == "player":
            if self.attack_btn:
                self.attack_btn.update(dt)
            if self.item_btn:
                self.item_btn.update(dt)
            if self.switch_btn:
                self.switch_btn.update(dt)
            if self.run_btn:
                self.run_btn.update(dt)

            if self.item_menu_open:
                if self.heal_btn:
                    self.heal_btn.update(dt)
                if self.str_btn:
                    self.str_btn.update(dt)
                if self.def_btn:
                    self.def_btn.update(dt)

            if self.switch_menu_open:
                for btn in self.switch_buttons:
                    btn.update(dt)

    # ========== 畫面顯示 ==========

    @override
    def draw(self, screen: pg.Surface) -> None:
        bg = pg.transform.scale(self.bg, (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        screen.blit(bg, (0, 0))

        # ===== 沒有怪可選：顯示提示後 return =====
        if self.no_monsters:
            msg = self.font.render("No monster to choose...", True, (255, 255, 255))
            screen.blit(
                msg,
                (GameSettings.SCREEN_WIDTH // 2 - msg.get_width() // 2,
                 GameSettings.SCREEN_HEIGHT // 2 - msg.get_height() // 2),
            )
            return

        # ===== 如果還在選隊伍 → 畫選隊伍畫面後直接 return =====
        if self.select_mode:
            bg2 = pg.transform.scale(
                    self.select_background,
                    (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT)
                )
            screen.blit(bg2, (0, 0))
            
            title = self.font.render("Choose your team (up to 3)", True, (255, 255, 255))
            screen.blit(title, (60, 60))

            bag = self.game_manager.bag
            bag_mons = bag._monsters_data

            for i, btn in enumerate(self.select_buttons):
                btn.draw(screen)
                if i >= len(bag_mons):
                    continue
                mon = bag_mons[i]
                name = mon.get("name", "???")
                lv = mon.get("level", 1)
                selected = (i in self.selected_indices)
                color = (255, 255, 0) if selected else (0, 0, 0)
                label = self.small_font.render(f"{name} Lv.{lv}", True, color)
                hb = btn.hitbox
                screen.blit(label, (hb.centerx - label.get_width() // 2,
                                    hb.centery - label.get_height() // 2))

            if self.select_confirm_btn:
                self.select_confirm_btn.draw(screen)
                text = self.font.render("CONFIRM", True, (0, 0, 0))
                hb = self.select_confirm_btn.hitbox
                screen.blit(text, (hb.centerx - text.get_width() // 2,
                                   hb.centery - text.get_height() // 2))

            # 下方訊息
            if self.select_message:
                msg = self.font.render(self.select_message, True, (255, 255, 255))
                screen.blit(msg, (60, GameSettings.SCREEN_HEIGHT - 120))
            if self.select_focus_idx is not None and 0 <= self.select_focus_idx < len(bag_mons):
                mon = bag_mons[self.select_focus_idx]

                sprite = self._load_monster_sprite(mon)

                # 敵方怪顯示方式：左半邊
                sw = sprite.get_width()
                sh = sprite.get_height()
                left_half = pg.Rect(0, 0, sw // 2, sh)
                cropped = sprite.subsurface(left_half).copy()

                draw = pg.transform.scale(
                    cropped,
                    (500,500)
                )

                screen.blit(draw, (650, 110))
            return

        # ===== 戰鬥畫面 =====
        ticks = pg.time.get_ticks()

        # 我方怪
        if self.player_sprite and self.player_mon:
            sw = self.player_sprite.get_width()
            sh = self.player_sprite.get_height()
            right_half = pg.Rect(sw // 2, 0, sw // 2, sh)

            base_x = 220
            base_y = GameSettings.SCREEN_HEIGHT - sh - 120

            dx = 0
            if self.player_shake > 0:
                dx = -5 if (ticks // 50) % 2 == 0 else 5

            if (not self.evolving) or ((ticks // 100) % 2 == 0):
                screen.blit(self.player_sprite, (base_x + dx, base_y), right_half)

        # 敵方怪
        if self.enemy_sprite and self.enemy_mon:
            sw = self.enemy_sprite.get_width()
            sh = self.enemy_sprite.get_height()
            left_half = pg.Rect(0, 0, sw // 2, sh)

            base_x = GameSettings.SCREEN_WIDTH - (sw // 2) - 220
            base_y = 150

            dx = 0
            if self.enemy_shake > 0:
                dx = 5 if (ticks // 50) % 2 == 0 else -5

            screen.blit(self.enemy_sprite, (base_x + dx, base_y), left_half)

        # 狀態框
        if self.player_mon:
            self._draw_status_box(
                screen,
                self.player_mon,
                x=40,
                y=GameSettings.SCREEN_HEIGHT - 200,
                align_right=False,
            )

        if self.enemy_mon:
            self._draw_status_box(
                screen,
                self.enemy_mon,
                x=GameSettings.SCREEN_WIDTH - 40,
                y=40,
                align_right=True,
            )

        # 下方對話框
        box_h = 110
        box_rect = pg.Rect(
            0,
            GameSettings.SCREEN_HEIGHT - box_h,
            GameSettings.SCREEN_WIDTH,
            box_h,
        )
        pg.draw.rect(screen, (0, 0, 0), box_rect)
        pg.draw.rect(screen, (255, 255, 255), box_rect, 2)

        lines: list[str] = []

        if self.evolve_choice_pending:
            name = self.player_mon["name"] if self.player_mon else "Your Pokemon"
            lines.append(f"{name} can evolve!")
            lines.append("Evolve now?")
        elif self.evolving:
            lines.append("Your Pokemon is evolving!")
            name = self.player_mon["name"] if self.player_mon else "Your Pokemon"
            lines.append(f"{name} became stronger!")
        elif self.result_state is not None:
            if self.result_state == "win":
                lines.append("You defeated all enemy monsters!")
                if self.reward_message:
                    lines.append(self.reward_message)
            else:
                lines.append("All your monsters fainted...")
        elif self.turn == "player":
            if self.action_message:
                lines.append(self.action_message)
            else:
                lines.append("What will you do?")
        else:
            if self.action_message:
                lines.append(self.action_message)
            else:
                lines.append("Enemy is thinking...")
                lines.append("Enemy will attack soon...")

        y = box_rect.y + 10
        for text in lines:
            surf = self.font.render(text, True, (255, 255, 255))
            x = box_rect.x + 20
            screen.blit(surf, (x, y))
            y += 30

        # 玩家操作按鈕
        if self.evolve_choice_pending:
            if self.evolve_yes_btn:
                self.evolve_yes_btn.draw(screen)
                yes_txt = self.font.render("EVOLVE", True, (0, 0, 0))
                hb = self.evolve_yes_btn.hitbox
                screen.blit(
                    yes_txt,
                    (hb.centerx - yes_txt.get_width() // 2,
                     hb.centery - yes_txt.get_height() // 2)
                )
            if self.evolve_no_btn:
                self.evolve_no_btn.draw(screen)
                no_txt = self.font.render("SKIP", True, (0, 0, 0))
                hb = self.evolve_no_btn.hitbox
                screen.blit(
                    no_txt,
                    (hb.centerx - no_txt.get_width() // 2,
                     hb.centery - no_txt.get_height() // 2)
                )

        elif self.result_state is None and self.turn == "player":
            if self.attack_btn:
                self.attack_btn.draw(screen)
            if self.item_btn:
                self.item_btn.draw(screen)
            if self.switch_btn:
                self.switch_btn.draw(screen)
            if self.run_btn:
                self.run_btn.draw(screen)

            # ATTACK 圖示
            img = pg.image.load("assets/images/ingame_ui/options1.png").convert_alpha()
            img = pg.transform.scale(img, (40, 40))
            btn = self.attack_btn.hitbox
            screen.blit(img, (btn.centerx - img.get_width() // 2,
                              btn.centery - img.get_height() // 2))

            # ITEM
            if self.item_btn:
                t = self.font.render("ITEM", True, (0, 0, 0))
                hb = self.item_btn.hitbox
                screen.blit(
                    t,
                    (hb.centerx - t.get_width() // 2,
                     hb.centery - t.get_height() // 2)
                )

            # SWITCH
            if self.switch_btn:
                t = self.font.render("SWITCH", True, (0, 0, 0))
                hb = self.switch_btn.hitbox
                screen.blit(
                    t,
                    (hb.centerx - t.get_width() // 2,
                     hb.centery - t.get_height() // 2)
                )

            # RUN
            text = self.font.render("RUN", True, (0, 0, 0))
            btn2 = self.run_btn.hitbox
            screen.blit(text, (btn2.centerx - text.get_width() // 2,
                               btn2.centery - text.get_height() // 2))

            # ITEM 小選單
            if self._item_panel_rect and self.item_menu_open:
                if self.heal_btn:
                    self.heal_btn.draw(screen)
                    t = self.small_font.render("HEAL", True, (0, 0, 0))
                    hb = self.heal_btn.hitbox
                    screen.blit(
                        t,
                        (hb.centerx - t.get_width() // 2,
                         hb.centery - t.get_height() // 2)
                    )

                if self.str_btn:
                    self.str_btn.draw(screen)
                    t = self.small_font.render("STR (atk x3)", True, (0, 0, 0))
                    hb = self.str_btn.hitbox
                    screen.blit(
                        t,
                        (hb.centerx - t.get_width() // 2,
                         hb.centery - t.get_height() // 2)
                    )

                if self.def_btn:
                    self.def_btn.draw(screen)
                    t = self.small_font.render("DEF (dmg x1/2)", True, (0, 0, 0))
                    hb = self.def_btn.hitbox
                    screen.blit(
                        t,
                        (hb.centerx - t.get_width() // 2,
                         hb.centery - t.get_height() // 2)
                    )

            # SWITCH 小選單
            if self._switch_panel_rect and self.switch_menu_open:
                for i, btn_sw in enumerate(self.switch_buttons):
                    if i >= len(self.player_team):
                        continue
                    btn_sw.draw(screen)
                    mon = self.player_team[i]
                    label = self.small_font.render(
                        f"{mon['name']}", True, (0, 0, 0)
                    )
                    hb = btn_sw.hitbox
                    screen.blit(
                        label,
                        (hb.centerx - label.get_width() // 2,
                         hb.centery - label.get_height() // 2),
                    )

        # 中央 YOU WIN / YOU LOSE
        if self.result_state == "win":
            big_font = pg.font.Font("assets/fonts/Minecraft.ttf", 80)
            text = big_font.render("YOU WIN!", True, (0, 128, 255))
            screen.blit(
                text,
                (GameSettings.SCREEN_WIDTH // 2 - text.get_width() // 2,
                 GameSettings.SCREEN_HEIGHT // 2 - text.get_height() // 2),
            )
        elif self.result_state == "lose":
            big_font = pg.font.Font("assets/fonts/Minecraft.ttf", 80)
            text = big_font.render("YOU LOSE...", True, (255, 80, 80))
            screen.blit(
                text,
                (GameSettings.SCREEN_WIDTH // 2 - text.get_width() // 2,
                 GameSettings.SCREEN_HEIGHT // 2 - text.get_height() // 2),
            )
