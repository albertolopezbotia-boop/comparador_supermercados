"""Normalización de texto del dominio: minúsculas y sin acentos (sin tocar símbolos ni espacios)."""

import unicodedata


def normalizar_texto(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in t if not unicodedata.combining(c))
