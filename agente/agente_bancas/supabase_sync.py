"""Envia provas, questões e editais para o Supabase (API REST do PostgREST).

Precisa de SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY no ambiente. A chave service_role
fica só na sua máquina: nunca coloque no app nem no GitHub.
"""

from __future__ import annotations

import os

import httpx

from .modelos import Edital, Prova


class Supabase:
    def __init__(self, url: str | None = None, chave: str | None = None):
        self.url = (url or os.environ.get("SUPABASE_URL", "")).rstrip("/")
        chave = chave or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
        if not self.url or not chave:
            raise RuntimeError("Defina SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY para enviar ao Supabase.")
        self.cliente = httpx.Client(
            headers={
                "apikey": chave,
                "Authorization": f"Bearer {chave}",
                "Content-Type": "application/json",
                "Prefer": "resolution=merge-duplicates,return=minimal",
            },
            timeout=60,
        )

    def upsert(self, tabela: str, linhas: list[dict], conflito: str = "id", lote: int = 500) -> None:
        for i in range(0, len(linhas), lote):
            r = self.cliente.post(
                f"{self.url}/rest/v1/{tabela}", params={"on_conflict": conflito}, json=linhas[i : i + lote]
            )
            if r.status_code >= 300:
                raise RuntimeError(f"Erro ao gravar em {tabela}: {r.status_code} {r.text[:300]}")

    def enviar_prova(self, p: Prova) -> int:
        self.upsert("provas", [{k: v for k, v in p.para_dict().items() if k != "questoes"}])
        linhas = []
        for q in p.questoes:
            d = q.para_dict()
            d["id"] = p.questao_id(q)
            d["prova_id"] = p.id
            linhas.append(d)
        self.upsert("questoes", linhas)
        return len(linhas)

    def enviar_edital(self, e: Edital) -> None:
        self.upsert(
            "editais",
            [{"id": e.id, "nome": e.nome, "banca": e.banca, "cargo": e.cargo, "data_prova": e.data_prova,
              "distribuicao": e.distribuicao}],
        )
        self.upsert(
            "edital_topicos",
            [
                {
                    "id": t.id, "edital_id": e.id, "disciplina": t.disciplina, "topico": t.topico, "ordem": t.ordem,
                    "questoes_encontradas": t.questoes_encontradas, "peso": t.peso, "chance": t.chance,
                }
                for t in e.topicos
            ],
        )
        if e.classificacoes:
            self.upsert(
                "questao_topico",
                [
                    {"questao_id": qid, "topico_id": c["topico_id"], "confianca": c.get("confianca")}
                    for qid, c in e.classificacoes.items()
                ],
                conflito="questao_id,topico_id",
            )
        if e.simulados:
            # O simulado automático é refeito a cada 'processar': apaga o antigo e grava o novo.
            self.cliente.delete(f"{self.url}/rest/v1/simulados", params={"edital_id": f"eq.{e.id}", "automatico": "eq.true"})
            self.upsert(
                "simulados",
                [
                    {"id": s["id"], "edital_id": e.id, "nome": s["nome"], "questoes": s["questoes"],
                     "automatico": bool(s.get("automatico"))}
                    for s in e.simulados
                ],
            )
