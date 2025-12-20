import pygame as pg
import json
from src.utils import GameSettings
from src.utils.definition import Monster, Item


class Bag:
    _monsters_data: list[Monster]
    _items_data: list[Item]

    def __init__(self, monsters_data: list[Monster] | None = None,
                 items_data: list[Item] | None = None):
        self._monsters_data = monsters_data if monsters_data else []
        self._items_data = items_data if items_data else []

    # ========= 商店 / 道具操作 =========
    def add_item(self, name: str, count: int = 1, sprite_path: str | None = None):
        """同 name 的道具會疊加數量，而不是多一行"""
        for it in self._items_data:
            if it["name"] == name:
                it["count"] += count
                return

        # 找不到才新增一筆
        self._items_data.append({
            "name": name,
            "count": count,
            "sprite_path": sprite_path,
        })

    def get_count(self, name: str) -> int:
        for it in self._items_data:
            if it["name"] == name:
                return it["count"]
        return 0

    def remove_item(self, name: str, count: int = 1):
        """減少道具數量，不會減成負的，數量 <= 0 就移除那筆"""
        for it in self._items_data:
            if it["name"] == name:
                it["count"] -= count
                if it["count"] <= 0:
                    self._items_data.remove(it)
                return

    # ========= 金錢（Coins） =========
    def get_money(self) -> int:
        """用 name == 'Coins' 的數量當作金錢"""
        return self.get_count("Coins")

    def add_money(self, delta: int):
        """金錢增減（Coins 數量增減）"""
        if delta == 0:
            return

        # 先拿現在有多少 Coins
        current = self.get_money()
        new_value = current + delta

        # 不讓他變成負數
        if new_value < 0:
            new_value = 0

        # 算出真正要加多少（可能被截斷）
        real_delta = new_value - current

        if real_delta == 0:
            return

        # 直接透過 add_item 疊加 / 建立
        self.add_item("Coins", real_delta, sprite_path="ingame_ui/coin.png")
    
    #
    def consume_item(self, name: str, count: int = 1) -> bool:
        """
        嘗試消耗指定數量的道具。
        - 數量足夠 → 扣掉，回傳 True
        - 不足 / 沒有這個道具 → 不動，回傳 False
        """
        for it in self._items_data:
            if it["name"] == name:
                if it["count"] < count:
                    return False
                it["count"] -= count
                if it["count"] <= 0:
                    self._items_data.remove(it)
                return True
        return False

    # ========= 其他（目前沒用到的 GUI 接口） =========
    def update(self, dt: float):
        pass

    def draw(self, screen: pg.Surface):
        pass

    # ========= 存檔 / 讀檔 =========
    def to_dict(self) -> dict[str, object]:
        return {
            "monsters": list(self._monsters_data),
            "items": list(self._items_data)
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "Bag":
        monsters = data.get("monsters") or []
        items = data.get("items") or []
        bag = cls(monsters, items)
        return bag
