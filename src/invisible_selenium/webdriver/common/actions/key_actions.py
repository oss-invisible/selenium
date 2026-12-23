"""Builder of the keyboard's actions."""
from __future__ import annotations

from typing import Optional

from . import interaction
from .interaction import Interaction
from .key_input import KeyInput


class KeyActions(Interaction):
    def __init__(self, source: Optional[KeyInput] = None) -> None:
        super().__init__(source if source is not None else KeyInput(interaction.KEY))

    def key_down(self, letter):
        self.source.create_key_down(letter)
        return self

    def key_up(self, letter):
        self.source.create_key_up(letter)
        return self

    def pause(self, duration: float = 0):
        self.source.create_pause(duration)
        return self

    def send_keys(self, text):
        if not isinstance(text, list):
            text = str(text)
        for letter in text:
            self.key_down(letter)
            self.key_up(letter)
        return self


__all__ = ["KeyActions"]
