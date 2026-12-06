"""Escape XML text and attributes, dropping characters forbidden by XML 1.0."""

import re

_CHARACTERS = re.compile(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]|[&<>\"']")
_ENTITIES = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;"}


def xml(value: str, entities=_ENTITIES) -> str:
    return _CHARACTERS.sub(lambda match: entities.get(match[0], ""), value)
