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


# ---------------------------------------------------------------- lote, simulado, distribuição

from agente_bancas.armazem import Armazem
from agente_bancas.cli import importar_edital, importar_prova, main
from agente_bancas.edital import distribuicao_por_regras
from agente_bancas.lote import importar_lote
from agente_bancas.modelos import ler_distribuicao
from agente_bancas.simulado import gerar_simulado


def test_distribuicao_no_titulo_e_no_texto():
    texto = "LÍNGUA PORTUGUESA (10 QUESTÕES):\nCrase. Vírgula.\n\nConhecimentos Específicos - 20 questões:\n1. Lei. 2. Pregão."
    assert distribuicao_por_regras(texto) == {"Língua Portuguesa": 10, "Conhecimentos Específicos": 20}
    assert ler_distribuicao("Português=10 | Matemática = 5; Lixo") == {"Português": 10, "Matemática": 5}


def _edital_classificado():
    topicos, provas = _cenario()
    itens = [(p.questao_id(q), q) for p in provas for q in p.questoes]
    for p in provas:
        aplicar_gabarito(p.questoes, {q.numero: "A" for q in p.questoes})
    ed = Edital("e", "Exemplo", banca="Banca Exemplo", cargo="Analista", topicos=topicos,
                classificacoes=classificar_por_regras(itens, topicos),
                distribuicao={"Conhecimentos Específicos": 3, "ciencias": 2})
    cfg = ConfigRanking(ano_referencia=2026, banca_alvo="Banca Exemplo")
    calcular_ranking(ed, provas, cfg)
    return ed, provas, cfg


def test_simulado_respeita_distribuicao_e_nao_repete():
    ed, provas, cfg = _edital_classificado()
    sim = gerar_simulado(ed, provas, cfg, semente=1)
    disc = {}
    info = {p.questao_id(q): q for p in provas for q in p.questoes}
    for qid in sim["questoes"]:
        d = next(t.disciplina for t in ed.topicos if t.id == ed.classificacoes[qid]["topico_id"])
        disc[d] = disc.get(d, 0) + 1
    assert disc == {"Conhecimentos Específicos": 3, "Ciências": 2}  # "ciencias" casou com "Ciências"
    assert len(set(sim["questoes"])) == len(sim["questoes"])
    assert all(info[q].gabarito for q in sim["questoes"])


def test_simulado_avisa_quando_faltam_questoes():
    ed, provas, cfg = _edital_classificado()
    ed.distribuicao = {"Ciências": 50}
    sim = gerar_simulado(ed, provas, cfg, semente=1)
    assert sim["faltaram"]["Ciências"] == 50 - len(sim["questoes"])


def test_simulado_prefere_banca_do_edital():
    ed, provas, cfg = _edital_classificado()
    ed.distribuicao = {"Conhecimentos Específicos": 1}
    contagem = {"p24": 0, "p21": 0}
    for s in range(300):
        q = gerar_simulado(ed, provas, cfg, semente=s)["questoes"][0]
        contagem[q.split("-")[0]] += 1
    assert contagem["p24"] > contagem["p21"] * 2


def test_lote_completo_com_processar(tmp_path, capsys):
    import shutil
    for f in EXEMPLOS.iterdir():
        shutil.copy(f, tmp_path)
    (tmp_path / "lote_exemplo.csv").write_text(
        (EXEMPLOS / "lote_exemplo.csv").read_text() + "prova;nao_existe.pdf;;X;Y;Z;2020\nprova;a.pdf;;;;;\n",
        encoding="utf-8",
    )
    dados = tmp_path / "dados"
    saida = tmp_path / "banco.json"
    main(["--dados", str(dados), "importar-lote", str(tmp_path / "lote_exemplo.csv"),
          "--processar", "--exportar", str(saida)])
    out = capsys.readouterr()
    assert "2 provas e 1 editais importados, 2 com erro" in out.out
    import json
    banco = json.loads(saida.read_text())
    ed = banco["editais"][0]
    assert ed["distribuicao"] == {"Conhecimentos Específicos": 4, "Ciências": 3}
    assert ed["data_prova"] == "2027-02-14"
    assert len(ed["simulados"]) == 1 and len(ed["simulados"][0]["questoes"]) == 7
    assert "classificacoes" not in ed

    # Rodar de novo não duplica o simulado automático
    main(["--dados", str(dados), "processar"])
    assert len(Armazem(dados).edital("exemplo-analista").simulados) == 1


def test_envio_supabase_monta_requisicoes(monkeypatch):
    import httpx
    from agente_bancas.supabase_sync import Supabase

    chamadas = []

    def responder(req: httpx.Request):
        chamadas.append((req.method, req.url.path, req.url.params.get("on_conflict"), req.content))
        return httpx.Response(201)

    sb = Supabase(url="https://x.supabase.co", chave="k")
    sb.cliente = httpx.Client(transport=httpx.MockTransport(responder))
    ed, provas, cfg = _edital_classificado()
    ed.simulados = [dict(gerar_simulado(ed, provas, cfg, semente=1), automatico=True)]
    ed.simulados[0].pop("faltaram")
    assert sb.enviar_prova(provas[0]) == 6
    sb.enviar_edital(ed)
    caminhos = [(m, c.split("/")[-1]) for m, c, *_ in chamadas]
    assert caminhos == [("POST", "provas"), ("POST", "questoes"), ("POST", "editais"), ("POST", "edital_topicos"),
                        ("POST", "questao_topico"), ("DELETE", "simulados"), ("POST", "simulados")]
    assert b'"distribuicao"' in chamadas[2][3]
