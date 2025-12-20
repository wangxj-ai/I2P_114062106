import pygame as pg
import pytmx

from src.utils import load_tmx, Position, GameSettings, PositionCamera, Teleport

class Map:
    # Map Properties
    path_name: str
    tmxdata: pytmx.TiledMap
    # Position Argument
    spawn: Position
    teleporters: list[Teleport]
    # Rendering Properties
    _surface: pg.Surface
    _collision_map: list[pg.Rect]

    def __init__(self, path: str, tp: list[Teleport], spawn: Position):
        self.path_name = path
        self.tmxdata = load_tmx(path)
        self.spawn = spawn
        self.teleporters = tp
        self.bush_rects = self._create_bush_map()
        self.heal_rects = self._create_heal_map()
        
        pixel_w = self.tmxdata.width * GameSettings.TILE_SIZE
        pixel_h = self.tmxdata.height * GameSettings.TILE_SIZE

        # Prebake the map
        self._surface = pg.Surface((pixel_w, pixel_h), pg.SRCALPHA)
        self._render_all_layers(self._surface)
        # Prebake the collision map
        self._collision_map = self._create_collision_map()
        
    def _create_bush_map(self) -> list[pg.Rect]:
        rects = []
        ts = GameSettings.TILE_SIZE

        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer):

                is_bush_layer = (
                    "bush" in layer.name.lower()
                )

                for x, y, gid in layer:
                    if gid == 0:
                        continue

                    tile_props = self.tmxdata.get_tile_properties_by_gid(gid) or {}

                    is_bush_tile = (
                        tile_props.get("is_bush") == 1
                    )

                    # 若 layer 名稱或 tile 屬性符合，就當作草叢
                    if is_bush_layer or is_bush_tile:
                        rects.append(pg.Rect(x * ts, y * ts, ts, ts))
                
        return rects
    def _create_heal_map(self) -> list[pg.Rect]:
        rects = []
        ts = GameSettings.TILE_SIZE

        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer):

                is_heal_layer = (
                    "heal" in layer.name.lower()
                )

                for x, y, gid in layer:
                    if gid == 0:
                        continue

                    tile_props = self.tmxdata.get_tile_properties_by_gid(gid) or {}

                    # 若 layer 名稱或 tile 屬性符合，就當作草叢
                    if is_heal_layer:
                        rects.append(pg.Rect(x * ts, y * ts, ts, ts))
                
        return rects
        
    def update(self, dt: float):
        return

    def draw(self, screen: pg.Surface, camera: PositionCamera):
        screen.blit(self._surface, camera.transform_position(Position(0, 0)))
        
        # Draw the hitboxes collision map
        if GameSettings.DRAW_HITBOXES:
            for rect in self._collision_map:
                pg.draw.rect(screen, (255, 0, 0), camera.transform_rect(rect), 1)
        
    def check_collision(self, rect: pg.Rect) -> bool:
        '''
        [TODO HACKATHON 4]
        Return True if collide if rect param collide with self._collision_map
        Hint: use API colliderect and iterate each rectangle to check
        '''
        for hitbox in self._collision_map:
            if rect.colliderect(hitbox):
                return True
        return False
        
        
        
    def check_teleport(self, pos: Position) -> Teleport | None:
            '''[TODO HACKATHON 6] 
            Teleportation: Player can enter a building by walking into certain tiles defined inside saves/*.json, and the map will be changed
            '''
            ts = GameSettings.TILE_SIZE
            player_x = int(pos.x // ts)
            player_y = int(pos.y // ts)
            
            # 逐一檢查地圖中的 teleport 區域
            for tp in self.teleporters:
                tx = tp.pos.x // ts 
                ty = tp.pos.y // ts 
                tw,th=1,1

                # 若玩家位置在傳送區域內，就回傳該 teleport
                if tx <= player_x < tx + tw and ty <= player_y < ty + th:
                    return tp
            #  檢查完所有傳送點之後才回傳 None
            return None

    def _render_all_layers(self, target: pg.Surface) -> None:
        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer):
                self._render_tile_layer(target, layer)
 
    def _render_tile_layer(self, target: pg.Surface, layer: pytmx.TiledTileLayer) -> None:
        for x, y, gid in layer:
            if gid == 0:
                continue
            image = self.tmxdata.get_tile_image_by_gid(gid)
            if image is None:
                continue

            image = pg.transform.scale(image, (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE))
            target.blit(image, (x * GameSettings.TILE_SIZE, y * GameSettings.TILE_SIZE))
    
    def _create_collision_map(self) -> list[pg.Rect]:
        rects = []
        ts = GameSettings.TILE_SIZE
        
        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer) and ("collision" in layer.name.lower() or "house" in layer.name.lower()):
                for x, y, gid in layer:
                    if gid != 0:
                        '''
                        [TODO HACKATHON 4]
                        rects.append(pg.Rect(...))
                        Append the collision rectangle to the rects[] array
                        Remember scale the rectangle with the TILE_SIZE from settings
                        '''
                        # 將 tile 座標 (x, y) 轉換成世界座標 (pixel)
                        rects.append(pg.Rect(x * ts, y * ts, ts, ts))
    
        return rects
        
    @classmethod
    def from_dict(cls, data: dict) -> "Map":
        tp = [Teleport.from_dict(t) for t in data["teleport"]]
        pos = Position(data["player"]["x"] * GameSettings.TILE_SIZE, data["player"]["y"] * GameSettings.TILE_SIZE)
        return cls(data["path"], tp, pos)

    def to_dict(self):
        return {
            "path": self.path_name,
            "teleport": [t.to_dict() for t in self.teleporters],
            "player": {
                "x": self.spawn.x // GameSettings.TILE_SIZE,
                "y": self.spawn.y // GameSettings.TILE_SIZE,
            }
        }
