"""A spoken-out-loud safety gate shown before any mode that moves the arm."""

from __future__ import annotations

from typing import Callable

WORKSPACE_CLEAR_PROMPT = (
    "\nLe bras va bouger tout seul (balayage/téléopération). "
    "Dégagez l'espace de travail et ne le retenez pas.\n"
    "Tapez 'oui' pour continuer, autre chose pour annuler : "
)


def confirm_workspace_clear(prompt: Callable[[str], str] = input) -> bool:
    return prompt(WORKSPACE_CLEAR_PROMPT).strip().lower() == "oui"
