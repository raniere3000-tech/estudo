"""Monta um simulado do cargo a partir do edital e das questões já classificadas.

1. Quantas questões de cada disciplina: o quadro de provas do edital (`distribuicao`).
   Sem ele, divide `total` entre as disciplinas pelo número de tópicos.
2. Quais questões: sorteio ponderado sem repetição. Cada tópico recebe uma fatia
   proporcional ao seu peso no ranking, dividida entre as questões dele; cada questão
   ainda é multiplicada pelo fator de banca e de recência (mesma regra do ranking).
   Assim o simulado se parece com a prova provável: mais questões dos tópicos que mais
   caem, da banca do edital e de provas recentes, sem esquecer os demais.
"""

from __future__ import annotations

from collections import defaultdict
import random

from .classificar import _mesma_disciplina
from .modelos import Edital, Prova, slug
from .ranking import ConfigRanking, peso_da_questao


def _distribuicao(edital: Edital, total: int) -> dict[str, int]:
    disciplinas = list(dict.fromkeys(t.disciplina for t in edital.topicos))
    if edital.distribuicao:
        resultado = {}
        for nome, n in edital.distribuicao.items():
            # Aceita nomes parecidos ("Português" x "Língua Portuguesa")
            alvo = next((d for d in disciplinas if slug(d) == slug(nome)), None)
            alvo = alvo or next((d for d in disciplinas if _mesma_disciplina(d, nome)), nome)
            resultado[alvo] = resultado.get(alvo, 0) + n
        return resultado
    contagem = defaultdict(int)
    for t in edital.topicos:
        contagem[t.disciplina] += 1
    soma = sum(contagem.values()) or 1
    base = {d: max(1, round(total * c / soma)) for d, c in contagem.items()}
    return base


def gerar_simulado(
    edital: Edital,
    provas: list[Prova],
    cfg: ConfigRanking,
    total: int = 40,
    semente: int | None = None,
    nome: str | None = None,
) -> dict:
    rng = random.Random(semente)
    info = {p.questao_id(q): (p, q) for p in provas for q in p.questoes}
    topico_por_id = {t.id: t for t in edital.topicos}

    # Questões válidas de cada tópico
    por_topico: dict[str, list[str]] = defaultdict(list)
    for qid, c in edital.classificacoes.items():
        if qid in info and c["topico_id"] in topico_por_id:
            _, q = info[qid]
            if q.gabarito and not q.anulada:
                por_topico[c["topico_id"]].append(qid)

    escolhidas: list[str] = []
    faltaram: dict[str, int] = {}
    for disciplina, n in _distribuicao(edital, total).items():
        candidatos: list[tuple[float, str]] = []
        for t in edital.topicos:
            if t.disciplina != disciplina or not por_topico.get(t.id):
                continue
            fatia = max(t.peso, 0.5) / len(por_topico[t.id])
            for qid in por_topico[t.id]:
                p, _ = info[qid]
                w = fatia * peso_da_questao(p.ano, p.banca, cfg)
                # Efraimidis–Spirakis: chave u^(1/w) -> sorteio ponderado sem repetição
                candidatos.append((rng.random() ** (1.0 / max(w, 1e-9)), qid))
        candidatos.sort(reverse=True)
        pegas = [qid for _, qid in candidatos[:n]]
        if len(pegas) < n:
            faltaram[disciplina] = n - len(pegas)
        escolhidas += pegas

    sim_id = f"{edital.id}-s{len(edital.simulados) + 1}"
    return {
        "id": sim_id,
        "nome": nome or f"Simulado {len(edital.simulados) + 1} — {edital.cargo or edital.nome}",
        "questoes": escolhidas,
        "faltaram": faltaram,
    }
