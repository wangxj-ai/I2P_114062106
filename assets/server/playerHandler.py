import threading
import time
from dataclasses import dataclass
from typing import Dict, Optional

TIMEOUT_TIME = 60.0
CHECK_INTERVAL_TIME = 10.0


@dataclass
class Player:
    id: int
    x: float
    y: float
    map: str
    dir: str
    moving: bool
    last_update: float

    def update(
        self,
        x: float,
        y: float,
        map: str,
        direction: Optional[str] = None,
        moving: Optional[bool] = None,
    ) -> None:
        """更新玩家座標 / 地圖 / 方向 / 移動狀態，有變動才更新 last_update。"""
        '''changed = (x != self.x) or (y != self.y) or (map != self.map)

        if direction is not None and direction != self.dir:
            changed = True
        if moving is not None and moving != self.moving:
            changed = True

        if changed:
            '''
        self.last_update = time.monotonic()

        self.x = x
        self.y = y
        self.map = map

        if direction is not None:
            self.dir = direction
        if moving is not None:
            self.moving = moving

    def is_inactive(self) -> bool:
        now = time.monotonic()
        return (now - self.last_update) >= TIMEOUT_TIME


class PlayerHandler:
    _lock: threading.Lock
    _stop_event: threading.Event
    _thread: threading.Thread | None

    players: Dict[int, Player]
    _next_id: int

    def __init__(self, *, timeout_seconds: float = 120.0, check_interval_seconds: float = 5.0):
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread = None

        self.players = {}
        self._next_id = 0

    # ---------------------------
    # Threading
    # ---------------------------
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._cleaner,
            name="PlayerCleaner",
            daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2.0)

    def _cleaner(self) -> None:
        while not self._stop_event.wait(CHECK_INTERVAL_TIME):
            now = time.monotonic()
            to_remove: list[int] = []
            with self._lock:
                for pid, p in list(self.players.items()):
                    if now - p.last_update >= TIMEOUT_TIME:
                        to_remove.append(pid)
                for pid in to_remove:
                    _ = self.players.pop(pid, None)

    # ---------------------------
    # API
    # ---------------------------
    def register(self) -> int:
        """註冊新玩家，給預設方向 & 狀態。"""
        with self._lock:
            pid = self._next_id
            self._next_id += 1
            self.players[pid] = Player(
                id=pid,
                x=0.0,
                y=0.0,
                map="",
                dir="down",
                moving=False,
                last_update=time.monotonic(),
            )
            return pid
    def unregister(self, pid: int) -> None:
        """移除玩家（斷線時呼叫）。"""
        with self._lock:
            if pid in self.players:
                self.players.pop(pid, None)
                print(f"[Server] Unregistered player {pid}")

    def update(
        self,
        pid: int,
        x: float,
        y: float,
        map_name: str,
        direction=None,
        moving=None
    ) -> bool:
        """更新指定玩家的狀態（包含方向/是否走路）。"""
        with self._lock:
            p = self.players.get(pid)
            if not p:
                return False

            # direction / moving 可能是 None，就交給 Player.update 判斷要不要覆蓋
            p.update(
                float(x),
                float(y),
                str(map_name),
                direction=str(direction) if direction is not None else None,
                moving=bool(moving) if moving is not None else None,
            )
            return True

    def list_players(self) -> dict:
        """回傳給 client 的 players dict，包含 dir / moving。"""
        with self._lock:
            player_list: dict[int, dict] = {}
            for p in self.players.values():
                player_list[p.id] = {
                    "id": p.id,
                    "x": p.x,
                    "y": p.y,
                    "map": p.map,
                    "dir": p.dir,
                    "moving": p.moving,
                }
            return player_list
