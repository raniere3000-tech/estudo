"""Chamada ao Claude com resposta estruturada (tool use)."""

from __future__ import annotations

import os

MODELO_PADRAO = "claude-sonnet-5-5"


def chamar_ferramenta(prompt: str, ferramenta: dict, max_tokens: int = 16000) -> dict:
    """Envia o prompt e obriga o modelo a responder chamando `ferramenta`. Devolve o input da chamada."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("Defina ANTHROPIC_API_KEY para usar o modo com IA (ou use o modo 'regras').")
    import anthropic

    cliente = anthropic.Anthropic()
    resposta = cliente.messages.create(
        model=os.environ.get("AGENTE_MODELO", MODELO_PADRAO),
        max_tokens=max_tokens,
        tools=[ferramenta],
        tool_choice={"type": "tool", "name": ferramenta["name"]},
        messages=[{"role": "user", "content": prompt}],
    )
    for bloco in resposta.content:
        if bloco.type == "tool_use":
            return bloco.input
    raise RuntimeError("O modelo não devolveu dados estruturados.")
