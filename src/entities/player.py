from __future__ import annotations
import pygame as pg

from .entity import Entity, Direction, Animation
from src.core.services import input_manager
from src.utils import Position, PositionCamera, GameSettings, Logger
from src.core import GameManager
from typing import override


class Player(Entity):
    speed: float = 4.0 * GameSettings.TILE_SIZE
    game_manager: GameManager

    # 給 Online / Animation 用的方向對應表
    DIR_TO_ROW = {
        Direction.DOWN: "down",
        Direction.LEFT: "left",
        Direction.RIGHT: "right",
        Direction.UP: "up",
    }

    def __init__(self, x: float, y: float, game_manager: GameManager) -> None:
        super().__init__(x, y, game_manager)
        self.animation = Animation(
            "character/ow5.png",
            ["down", "left", "right", "up"],
            4,
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE),
        )
        # 這一幀是否在移動（給 Online 用）
        self.is_moving: bool = False

    @override
    def update(self, dt: float) -> None:
        # Calculate the distance change, and then normalize the distance
        dx = 0.0
        dy = 0.0

        if input_manager.key_down(pg.K_LEFT) or input_manager.key_down(pg.K_a):
            dx -= 1.0
            self.direction = Direction.LEFT
        if input_manager.key_down(pg.K_RIGHT) or input_manager.key_down(pg.K_d):
            dx += 1.0
            self.direction = Direction.RIGHT
        if input_manager.key_down(pg.K_UP) or input_manager.key_down(pg.K_w):
            dy -= 1.0
            self.direction = Direction.UP
        if input_manager.key_down(pg.K_DOWN) or input_manager.key_down(pg.K_s):
            dy += 1.0
            self.direction = Direction.DOWN

        # ⭐ 這一幀是否在移動（給 OnlineManager 用）
        self.is_moving = (dx != 0.0 or dy != 0.0)

        # 依方向切換動畫 row
        self.animation.switch(self.DIR_TO_ROW[self.direction])

        # normalized the distance
        if dx != 0.0 or dy != 0.0:
            length = (dx * dx + dy * dy) ** 0.5
            dx /= length
            dy /= length

        # 更新位置
        move_x = dx * self.speed * dt
        move_y = dy * self.speed * dt

        ts = GameSettings.TILE_SIZE

        def player_rect_at(x: float, y: float) -> pg.Rect:
            return pg.Rect(int(x), int(y), ts, ts)

        # 先移動 X，若撞則吸附到格線
        if move_x != 0.0:
            new_x = self.position.x + move_x
            test_rect = player_rect_at(new_x, self.position.y)
            if self.game_manager.check_collision(test_rect):
                # 依方向貼邊（避免四捨五入造成抖動）
                if move_x > 0:   # 往右撞：向左貼最近格線
                    self.position.x = (new_x // ts) * ts
                else:            # 往左撞：向右貼最近格線
                    self.position.x = ((new_x + ts - 1) // ts) * ts
            else:
                self.position.x = new_x

        # 再移動 Y，若撞則吸附到格線
        if move_y != 0.0:
            new_y = self.position.y + move_y
            test_rect = player_rect_at(self.position.x, new_y)
            if self.game_manager.check_collision(test_rect):
                if move_y > 0:   # 往下撞：向上貼最近格線
                    self.position.y = (new_y // ts) * ts
                else:            # 往上撞：向下貼最近格線
                    self.position.y = ((new_y + ts - 1) // ts) * ts
            else:
                self.position.y = new_y

        # Check teleportation
        tp = self.game_manager.current_map.check_teleport(self.position)
        if tp:
            dest = tp.destination
            self.game_manager.switch_map(dest, tp.dest_pos)
            return
        
        super().update(dt)

    @override
    def draw(self, screen: pg.Surface, camera: PositionCamera) -> None:
        super().draw(screen, camera)

    @override
    def to_dict(self) -> dict[str, object]:
        return super().to_dict()

    # 提供給 OnlineManager 用的方向字串
    def get_direction_str(self) -> str:
        return self.DIR_TO_ROW[self.direction]

    @property
    @override
    def camera(self) -> PositionCamera:
        return PositionCamera(
            int(self.position.x) - GameSettings.SCREEN_WIDTH // 2,
            int(self.position.y) - GameSettings.SCREEN_HEIGHT // 2,
        )

    @classmethod
    @override
    def from_dict(
        cls,
        data: dict[str, object],
        game_manager: GameManager,
    ) -> Player:
        return cls(
            data["x"] * GameSettings.TILE_SIZE,
            data["y"] * GameSettings.TILE_SIZE,
            game_manager,
        )
