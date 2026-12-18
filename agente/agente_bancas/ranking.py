"""Calcula o peso de cada tópico do edital a partir das questões já cobradas.

Para cada questão ligada a um tópico, somamos um peso:
    peso = 0,5 ^ ((ano_referência - ano_da_prova) / meia_vida) × fator_banca
- meia_vida (padrão 3 anos): uma prova de 3 anos atrás vale metade de uma deste ano;
- fator_banca: 1 para a banca do edital, 0,35 para as outras (padrão ajustável).

Dentro de cada disciplina, o peso vira porcentagem (com suavização para tópicos que
ainda não apareceram) e a "chance" compara o tópico com a média da disciplina:
alta (≥ 1,5× a média), média (≥ 0,75×) ou baixa.

Isso é uma estimativa de incidência, não uma previsão das questões.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .modelos import Edital, Prova, Topico, slug


@dataclass
class ConfigRanking:
    ano_referencia: int
    banca_alvo: str | None = None
    meia_vida: float = 3.0
    fator_outra_banca: float = 0.35
    suavizacao: float = 0.1


def peso_da_questao(ano: int, banca: str, cfg: ConfigRanking) -> float:
    idade = max(0, cfg.ano_referencia - ano)
    recencia = 0.5 ** (idade / cfg.meia_vida)
    mesma = cfg.banca_alvo is None or slug(banca) == slug(cfg.banca_alvo)
    return recencia * (1.0 if mesma else cfg.fator_outra_banca)


def calcular_ranking(edital: Edital, provas: list[Prova], cfg: ConfigRanking) -> list[Topico]:
    info = {}  # questao_id -> (ano, banca)
    for p in provas:
        for q in p.questoes:
            if not q.anulada:
                info[p.questao_id(q)] = (p.ano, p.banca)

    soma: dict[str, float] = defaultdict(float)
    contagem: dict[str, int] = defaultdict(int)
    for qid, c in edital.classificacoes.items():
        if qid not in info:
            continue
        ano, banca = info[qid]
        soma[c["topico_id"]] += peso_da_questao(ano, banca, cfg)
        contagem[c["topico_id"]] += 1

    por_disciplina: dict[str, list[Topico]] = defaultdict(list)
    for t in edital.topicos:
        por_disciplina[t.disciplina].append(t)

    for topicos in por_disciplina.values():
        a = cfg.suavizacao
        total = sum(soma[t.id] for t in topicos) + a * len(topicos)
        media = 100.0 / len(topicos)
        for t in topicos:
            t.questoes_encontradas = contagem[t.id]
            t.peso = round(100.0 * (soma[t.id] + a) / total, 1)
            if t.questoes_encontradas == 0:
                t.chance = "baixa"
            elif t.peso >= 1.5 * media:
                t.chance = "alta"
            elif t.peso >= 0.75 * media:
                t.chance = "media"
            else:
                t.chance = "baixa"
    return edital.topicos


def relatorio_markdown(edital: Edital, cfg: ConfigRanking, total_questoes: int) -> str:
    rotulo = {"alta": "🔴 Alta", "media": "🟡 Média", "baixa": "⚪ Baixa"}
    linhas = [
        f"# Ranking de assuntos — {edital.nome}",
        "",
        f"- Banca de referência: **{cfg.banca_alvo or 'todas'}**",
        f"- Questões analisadas: **{total_questoes}** (ligadas ao edital: **{len(edital.classificacoes)}**)",
        f"- Peso por recência: meia-vida de {cfg.meia_vida:g} anos, ano de referência {cfg.ano_referencia}",
        "",
        "> Estimativa de incidência com base em provas anteriores — não é previsão das questões.",
        "",
    ]
    por_disciplina: dict[str, list[Topico]] = defaultdict(list)
    for t in edital.topicos:
        por_disciplina[t.disciplina].append(t)
    for disc, topicos in por_disciplina.items():
        linhas += [f"## {disc}", "", "| Tópico | Questões | Peso | Chance |", "|---|---:|---:|---|"]
        for t in sorted(topicos, key=lambda x: -x.peso):
            linhas.append(f"| {t.topico} | {t.questoes_encontradas} | {t.peso:.1f}% | {rotulo.get(t.chance or 'baixa')} |")
        linhas.append("")
    return "\n".join(linhas)
