from pathlib import Path

import pymupdf
import pytest

from agente_bancas.classificar import classificar_com_ia, classificar_por_regras
from agente_bancas.edital import topicos_por_regras
from agente_bancas.extrair import extrair_texto
from agente_bancas.modelos import Edital, Prova, Questao
from agente_bancas.ranking import ConfigRanking, calcular_ranking, peso_da_questao
from agente_bancas.separar import aplicar_gabarito, ler_gabarito, separar, separar_por_regras

EXEMPLOS = Path(__file__).parent.parent / "exemplos"


def test_separa_questoes_multipla_escolha():
    qs = separar_por_regras((EXEMPLOS / "prova_exemplo_2024.txt").read_text())
    assert [q.numero for q in qs] == [1, 2, 3, 4, 5, 6]
    assert all(len(q.alternativas) == 5 for q in qs)
    assert qs[0].disciplina == "Conhecimentos Específicos"
    assert qs[4].disciplina == "Ciências"
    # título da próxima disciplina não vaza para a alternativa E da questão 4
    assert "CIÊNCIAS" not in qs[3].alternativas[-1].texto


def test_separa_formato_questao_n_e_letras_minusculas():
    qs = separar_por_regras((EXEMPLOS / "prova_exemplo_2021.txt").read_text())
    assert len(qs) == 4
    assert [a.letra for a in qs[0].alternativas] == ["A", "B", "C", "D"]


def test_ignora_numeros_fora_de_sequencia():
    texto = "1. Quanto é 2+2?\n(A) 3\n(B) 4\n2010 foi um ano.\n15. número solto\n2. Outra pergunta\n(A) sim\n(B) não"
    qs = separar_por_regras(texto)
    assert [q.numero for q in qs] == [1, 2]


def test_certo_errado_sem_alternativas():
    texto = "1 A mitocôndria realiza respiração celular.\n2 O DNA fica no ribossomo."
    qs = separar_por_regras(texto)
    assert [q.tipo for q in qs] == ["certo_errado", "certo_errado"]


def test_gabarito_tabela_e_lista():
    assert ler_gabarito("01 02 03\nC B X") == {1: "C", 2: "B", 3: "ANULADA"}
    assert ler_gabarito("1 - B\n2) E\n3: Anulada") == {1: "B", 2: "E", 3: "ANULADA"}
    qs = [Questao(1, "a"), Questao(3, "b")]
    aplicar_gabarito(qs, {1: "C", 3: "ANULADA"})
    assert qs[0].gabarito == "C" and qs[1].anulada


def test_pdf_duas_colunas(tmp_path):
    doc = pymupdf.open()
    pag = doc.new_page()
    esquerda = "1. Primeira pergunta?\n(A) um\n(B) dois\n2. Segunda pergunta?\n(A) tres\n(B) quatro"
    direita = "3. Terceira pergunta?\n(A) cinco\n(B) seis\n4. Quarta pergunta?\n(A) sete\n(B) oito"
    y = 72
    for le, ld in zip(esquerda.split("\n"), direita.split("\n")):
        pag.insert_text((40, y), le)
        pag.insert_text((320, y), ld)
        y += 40  # espaço grande: cada linha vira um bloco
    caminho = tmp_path / "prova.pdf"
    doc.save(caminho)
    qs = separar_por_regras(extrair_texto(caminho, ocr=False))
    assert [q.numero for q in qs] == [1, 2, 3, 4]


def test_edital_por_regras():
    ts = topicos_por_regras((EXEMPLOS / "edital_exemplo.txt").read_text(), "e")
    disciplinas = {t.disciplina for t in ts}
    assert disciplinas == {"Conhecimentos Específicos", "Ciências"}
    assert sum(t.disciplina == "Conhecimentos Específicos" for t in ts) == 5
    assert ts[0].id == "e-t1"


def _cenario():
    topicos = topicos_por_regras((EXEMPLOS / "edital_exemplo.txt").read_text(), "e")
    p24 = Prova("p24", "Banca Exemplo", "Pref", "Analista", 2024,
                questoes=separar_por_regras((EXEMPLOS / "prova_exemplo_2024.txt").read_text()))
    p21 = Prova("p21", "Outra Banca", "Câmara", "Analista", 2021,
                questoes=separar_por_regras((EXEMPLOS / "prova_exemplo_2021.txt").read_text()))
    return topicos, [p24, p21]


def test_classificacao_por_regras():
    topicos, provas = _cenario()
    itens = [(p.questao_id(q), q) for p in provas for q in p.questoes]
    c = classificar_por_regras(itens, topicos)
    nome = {t.id: t.topico for t in topicos}
    assert "Pregão" in nome[c["p24-q4"]["topico_id"]]
    assert "Tabela periódica" in nome[c["p24-q6"]["topico_id"]]
    assert "Contratação direta" in nome[c["p24-q2"]["topico_id"]]


def test_classificacao_ia_ignora_topico_inexistente():
    topicos, provas = _cenario()
    itens = [(provas[0].questao_id(q), q) for q in provas[0].questoes[:2]]

    def falso_llm(prompt, ferramenta):
        assert "e-t1 |" in prompt
        return {"classificacoes": [
            {"questao": "p24-q1", "topico": "e-t1", "confianca": 0.9},
            {"questao": "p24-q2", "topico": "inventado", "confianca": 0.9},
        ]}

    c = classificar_com_ia(itens, topicos, llm=falso_llm)
    assert c == {"p24-q1": {"topico_id": "e-t1", "confianca": 0.9}}


def test_peso_recencia_e_banca():
    cfg = ConfigRanking(ano_referencia=2026, banca_alvo="Banca Exemplo", meia_vida=3)
    assert peso_da_questao(2026, "Banca Exemplo", cfg) == 1
    assert peso_da_questao(2023, "banca exemplo", cfg) == pytest.approx(0.5)
    assert peso_da_questao(2026, "Outra", cfg) == pytest.approx(0.35)


def test_ranking_soma_100_por_disciplina():
    topicos, provas = _cenario()
    itens = [(p.questao_id(q), q) for p in provas for q in p.questoes]
    ed = Edital("e", "Exemplo", banca="Banca Exemplo", topicos=topicos,
                classificacoes=classificar_por_regras(itens, topicos))
    calcular_ranking(ed, provas, ConfigRanking(ano_referencia=2026, banca_alvo="Banca Exemplo"))
    for d in {t.disciplina for t in ed.topicos}:
        assert sum(t.peso for t in ed.topicos if t.disciplina == d) == pytest.approx(100, abs=0.3)
    sem_questao = [t for t in ed.topicos if t.questoes_encontradas == 0]
    assert sem_questao and all(t.chance == "baixa" for t in sem_questao)


def test_modo_auto_cai_para_regras_sem_chave(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    qs = separar("1. Pergunta?\n(A) a\n(B) b", modo="auto")
    assert len(qs) == 1
