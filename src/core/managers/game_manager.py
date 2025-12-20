from __future__ import annotations
from src.utils import Logger, GameSettings, Position, Teleport
import json, os
import pygame as pg
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.maps.map import Map
    from src.entities.player import Player
    from src.entities.enemy_trainer import EnemyTrainer
    from src.data.bag import Bag

class GameManager:
    # Entities
    player: Player | None
    enemy_trainers: dict[str, list[EnemyTrainer]]
    bag: "Bag"
    
    # Map properties
    current_map_key: str
    maps: dict[str, Map]
    places: list[dict]
    
    # Changing Scene properties
    should_change_scene: bool
    next_map: str
    last_positions: dict[str, Position]
    
    def __init__(self, maps: dict[str, Map], start_map: str, 
                 player: Player | None,
                 enemy_trainers: dict[str, list[EnemyTrainer]], 
                 bag: Bag | None = None):
                     
        from src.data.bag import Bag
        # Game Properties
        self.maps = maps
        self.current_map_key = start_map
        self.player = player
        self.enemy_trainers = enemy_trainers
        self.bag = bag if bag is not None else Bag([], [])
        self.mon_list: list[dict] = []
        # Check If you should change scene
        self.should_change_scene = False
        self.next_map = ""
        self.next_spawn = None
        self.money = 1000
        self.places = []
        self.last_positions = {}
        
    @property
    def current_map(self) -> Map:
        return self.maps[self.current_map_key]
        
    @property
    def current_enemy_trainers(self) -> list[EnemyTrainer]:
        return self.enemy_trainers[self.current_map_key]
        
    @property
    def current_teleporter(self) -> list[Teleport]:
        return self.maps[self.current_map_key].teleporters
    
    def switch_map(self, target: str, spawn: Position | None = None) -> None:
        if target not in self.maps:
            Logger.warning(f"Map '{target}' not loaded; cannot switch.")
            return
        
        if self.player is not None:
            self.last_positions[self.current_map_key] = self.player.position.copy()
        
        self.next_map = target
        self.next_spawn = spawn.copy() if spawn is not None else None
        self.should_change_scene = True
            
    def try_switch_map(self) -> None:
        if not self.should_change_scene:
            return

        self.current_map_key = self.next_map
        self.next_map = ""
        self.should_change_scene = False

        if not self.player:
            self.next_spawn = None
            return

        # 1) Teleport 指定落點
        if self.next_spawn is not None:
            spawn_x, spawn_y = self.next_spawn.x, self.next_spawn.y
        else:
            # 2) 這張圖來過：用 last_positions
            last_pos = self.last_positions.get(self.current_map_key)
            if last_pos is not None:
                spawn_x, spawn_y = last_pos.x, last_pos.y
            else:
                # 3) 第一次進：用 map.spawn
                spawn = self.maps[self.current_map_key].spawn
                spawn_x, spawn_y = spawn.x, spawn.y

        # 套用位置 + 同步 rect
        self.player.position = Position(spawn_x, spawn_y)
        if hasattr(self.player, "animation"):
            self.player.animation.rect.topleft = (spawn_x, spawn_y)

        # 用完清掉，避免下次誤用
        self.next_spawn = None
    
    def get_current_map_dict(self):
        for entry in self._raw_maps_list:
            if entry["path"] == self.current_map_key:
                return entry
        raise ValueError(f"Map '{self.current_map_key}' not found in raw JSON")
            
    def check_collision(self, rect: pg.Rect) -> bool:
        if self.maps[self.current_map_key].check_collision(rect):
            return True
        for entity in self.enemy_trainers[self.current_map_key]:
            if rect.colliderect(entity.animation.rect):
                return True

        return False
        
    def save(self, path: str) -> None:
        try:
            with open(path, "w") as f:
                json.dump(self.to_dict(), f, indent=2)
            Logger.info(f"Game saved to {path}")
        except Exception as e:
            Logger.warning(f"Failed to save game: {e}")
             
    @classmethod
    def load(cls, path: str) -> "GameManager | None":
        if not os.path.exists(path):
            Logger.error(f"No file found: {path}, ignoring load function")
            return None

        with open(path, "r") as f:
            data = json.load(f)
        return cls.from_dict(data)

    def to_dict(self) -> dict[str, object]:
        map_blocks: list[dict[str, object]] = []
        for key, m in self.maps.items():
            block = m.to_dict()
            block["enemy_trainers"] = [t.to_dict() for t in self.enemy_trainers.get(key, [])]
            map_blocks.append(block)
        return {
            "map": map_blocks,
            "current_map": self.current_map_key,
            "player": self.player.to_dict() if self.player is not None else None,
            "bag": self.bag.to_dict(),
            "money": getattr(self, "money", 0),
            "wild_monsters": getattr(self, "mon_list", []),
            "places": getattr(self, "places", []), 
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "GameManager":
        from src.maps.map import Map
        from src.entities.player import Player
        from src.entities.enemy_trainer import EnemyTrainer
        from src.data.bag import Bag

        Logger.info("Loading maps")
        maps_data = data["map"]
        maps: dict[str, Map] = {}
        trainers: dict[str, list[EnemyTrainer]] = {}

        for entry in maps_data:
            path = entry["path"]
            maps[path] = Map.from_dict(entry)

        current_map_path = data["current_map"]      # 例如 "map.tmx"

        gm = cls(
            maps=maps,
            start_map=current_map_path,
            player=None,
            enemy_trainers=trainers,
            bag=None
        )

        gm._raw_maps_list = maps_data

        Logger.info("Loading enemy trainers")
        for entry in maps_data:
            path = entry["path"]
            raw_trainers = entry.get("enemy_trainers", [])
            trainers[path] = [
                EnemyTrainer.from_dict(t, gm) for t in raw_trainers
            ]

        Logger.info("Loading Player")
        if data.get("player"):
            gm.player = Player.from_dict(data["player"], gm)
            px, py = gm.player.position.x, gm.player.position.y
            gm.player.animation.rect.topleft = (px, py)

        Logger.info("Loading bag")
        gm.bag = Bag.from_dict(data.get("bag", {}))
        gm.mon_list = data.get("wild_monsters", [])
        gm.money = data.get("money", 1000)
        gm.places = data.get("places", [])

        return gm
