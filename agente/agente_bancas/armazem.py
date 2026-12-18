"""Guarda provas e editais como arquivos JSON numa pasta local (padrão: ./dados)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .modelos import Edital, Prova


class Armazem:
    def __init__(self, pasta: str | os.PathLike | None = None):
        self.pasta = Path(pasta or os.environ.get("AGENTE_DADOS", "dados"))
        (self.pasta / "provas").mkdir(parents=True, exist_ok=True)
        (self.pasta / "editais").mkdir(parents=True, exist_ok=True)
        (self.pasta / "relatorios").mkdir(parents=True, exist_ok=True)

    # ---- provas ----
    def salvar_prova(self, prova: Prova) -> Path:
        caminho = self.pasta / "provas" / f"{prova.id}.json"
        caminho.write_text(json.dumps(prova.para_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return caminho

    def provas(self) -> list[Prova]:
        return [
            Prova.de_dict(json.loads(p.read_text(encoding="utf-8")))
            for p in sorted((self.pasta / "provas").glob("*.json"))
        ]

    # ---- editais ----
    def salvar_edital(self, edital: Edital) -> Path:
        caminho = self.pasta / "editais" / f"{edital.id}.json"
        caminho.write_text(json.dumps(edital.para_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return caminho

    def edital(self, edital_id: str) -> Edital:
        caminho = self.pasta / "editais" / f"{edital_id}.json"
        if not caminho.exists():
            raise FileNotFoundError(f"Edital '{edital_id}' não encontrado em {caminho.parent}")
        return Edital.de_dict(json.loads(caminho.read_text(encoding="utf-8")))

    def editais(self) -> list[Edital]:
        return [
            Edital.de_dict(json.loads(p.read_text(encoding="utf-8")))
            for p in sorted((self.pasta / "editais").glob("*.json"))
        ]

    def salvar_relatorio(self, nome: str, texto: str) -> Path:
        caminho = self.pasta / "relatorios" / nome
        caminho.write_text(texto, encoding="utf-8")
        return caminho
