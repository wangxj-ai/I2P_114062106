from __future__ import annotations
import pygame as pg
from typing import Callable

from .component import UIComponent
from src.core.services import input_manager
from src.utils import Logger


class ChatOverlay(UIComponent):
    """
    簡易聊天視窗：
    - 按 T 開啟（由 GameScene 控制）
    - 這邊只負責：打字 / Enter 送出 / Esc 關閉 / 顯示歷史訊息
    """
    is_open: bool
    _input_text: str
    _cursor_timer: float
    _cursor_visible: bool
    _just_opened: bool
    _send_callback: Callable[[str], bool] | None
    _get_messages: Callable[[int], list[dict]] | None
    _font_msg: pg.font.Font
    _font_input: pg.font.Font

    def __init__(
        self,
        send_callback: Callable[[str], bool] | None = None,
        get_messages: Callable[[int], list[dict]] | None = None,
        *,
        font_path: str = "assets/fonts/Minecraft.ttf"
    ) -> None:
        self.is_open = False
        self._input_text = ""
        self._cursor_timer = 0.0
        self._cursor_visible = True
        self._just_opened = False
        self._send_callback = send_callback
        self._get_messages = get_messages

        # 字型
        try:
            self._font_msg = pg.font.Font(font_path, 14)
            self._font_input = pg.font.Font(font_path, 16)
        except Exception as e:
            Logger.warning(f"ChatOverlay font load failed: {e}")
            self._font_msg = pg.font.SysFont("arial", 14)
            self._font_input = pg.font.SysFont("arial", 16)

    # -----------------------------
    # 開關
    # -----------------------------
    def open(self) -> None:
        if not self.is_open:
            self.is_open = True
            self._cursor_timer = 0.0
            self._cursor_visible = True
            self._just_opened = True

    def close(self) -> None:
        self.is_open = False
        self._input_text = ""

    # -----------------------------
    # 輔助：加字元
    # -----------------------------
    def _append_char(self, ch: str) -> None:
        if not ch:
            return
        # 最長長度限制，避免 UI 爆掉
        if len(self._input_text) >= 120:
            return
        self._input_text += ch

    # -----------------------------
    # 處理輸入（使用 input_manager）
    # -----------------------------
    def _handle_typing(self) -> None:
        # Shift 狀態
        shift = input_manager.key_down(pg.K_LSHIFT) or input_manager.key_down(pg.K_RSHIFT)

        # Backspace
        if input_manager.key_pressed(pg.K_BACKSPACE):
            self._input_text = self._input_text[:-1]
            return

        # Space
        if input_manager.key_pressed(pg.K_SPACE):
            self._append_char(" ")

        # a-z
        for k in range(pg.K_a, pg.K_z + 1):
            if input_manager.key_pressed(k):
                ch = chr(ord("a") + (k - pg.K_a))
                self._append_char(ch.upper() if shift else ch)

        # 0-9
        for k in range(pg.K_0, pg.K_9 + 1):
            if input_manager.key_pressed(k):
                self._append_char(chr(ord("0") + (k - pg.K_0)))

        # 常用符號
        punct_map = {
            pg.K_PERIOD: ".",
            pg.K_COMMA: ",",
            pg.K_SLASH: "/",
            pg.K_SEMICOLON: ";",
            pg.K_QUOTE: "'",
            pg.K_LEFTBRACKET: "[",
            pg.K_RIGHTBRACKET: "]",
            pg.K_MINUS: "-",
            pg.K_EQUALS: "=",
            pg.K_BACKSLASH: "\\",
        }
        shift_punct_map = {
            pg.K_PERIOD: ">",
            pg.K_COMMA: "<",
            pg.K_SLASH: "?",
            pg.K_SEMICOLON: ":",
            pg.K_QUOTE: "\"",
            pg.K_LEFTBRACKET: "{",
            pg.K_RIGHTBRACKET: "}",
            pg.K_MINUS: "_",
            pg.K_EQUALS: "+",
            pg.K_BACKSLASH: "|",
        }
        for key, ch in punct_map.items():
            if input_manager.key_pressed(key):
                self._append_char(shift_punct_map.get(key, ch) if shift else ch)

        # Enter 送出
        if input_manager.key_pressed(pg.K_RETURN) or input_manager.key_pressed(pg.K_KP_ENTER):
            txt = self._input_text.strip()
            if txt and self._send_callback:
                ok = False
                try:
                    ok = bool(self._send_callback(txt))
                except Exception as e:
                    Logger.warning(f"ChatOverlay send failed: {e}")
                    ok = False
                if ok:
                    self._input_text = ""
                    # 送出後關閉（你不想關也可以註解掉）
                    self.close()

    # -----------------------------
    # Update
    # -----------------------------
    def update(self, dt: float) -> None:
        if not self.is_open:
            return

        # Esc 關閉
        if input_manager.key_pressed(pg.K_ESCAPE):
            self.close()
            return

        # 剛開啟那一幀，不吃按鍵（避免吃到 T）
        if self._just_opened:
            self._just_opened = False
        else:
            self._handle_typing()

        # 游標閃爍
        self._cursor_timer += dt
        if self._cursor_timer >= 0.5:
            self._cursor_timer = 0.0
            self._cursor_visible = not self._cursor_visible

    # -----------------------------
    # Draw
    # -----------------------------
    def draw(self, screen: pg.Surface) -> None:
        sw, sh = screen.get_size()
        x = 10
        y = sh - 100

        # 1) 歷史訊息（即使關閉也淡淡顯示）
        msgs = self._get_messages(8) if self._get_messages else []
        if msgs:
            container_w = max(100, int((sw - 20) * 0.6))
            bg = pg.Surface((container_w, 90), pg.SRCALPHA)
            bg.fill((0, 0, 0, 90 if self.is_open else 60))
            screen.blit(bg, (x, y))

            lines = list(msgs)[-5:]
            draw_y = y + 8
            for m in lines:
                # 從 server 拿到的 key 可能是 from/name/player
                sender = str(m.get("from", m.get("name", m.get("player", ""))))
                text = str(m.get("text", ""))
                surf = self._font_msg.render(f"{sender}: {text}", True, (255, 255, 255))
                screen.blit(surf, (x + 10, draw_y))
                draw_y += surf.get_height() + 4

        # 沒開就只顯示歷史訊息，不畫輸入框
        if not self.is_open:
            return

        # 2) 輸入框
        box_h = 28
        box_w = max(100, int((sw - 20) * 0.6))
        box_y = sh - box_h - 6

        bg2 = pg.Surface((box_w, box_h), pg.SRCALPHA)
        bg2.fill((0, 0, 0, 160))
        screen.blit(bg2, (x, box_y))

        txt = self._input_text
        text_surf = self._font_input.render(txt, True, (255, 255, 255))
        screen.blit(text_surf, (x + 8, box_y + 4))

        # 游標
        if self._cursor_visible:
            cx = x + 8 + text_surf.get_width() + 2
            cy = box_y + 6
            pg.draw.rect(screen, (255, 255, 255), pg.Rect(cx, cy, 2, box_h - 12))
