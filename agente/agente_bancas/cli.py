"""Linha de comando do agente.

Exemplos:
  agente importar-prova prova.pdf --gabarito gabarito.pdf --banca "FGV" --orgao "Pref. X" --cargo "Professor" --ano 2024
  agente importar-edital conteudo.txt --id italva-analista --nome "Italva - Analista de Compras" --banca "FGV"
  agente classificar --edital italva-analista --modo ia
  agente ranking --edital italva-analista
  agente exportar --saida ../app/src/data/banco.json
  agente enviar
"""

from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import sys

from .armazem import Armazem
from .classificar import classificar_com_ia, classificar_por_regras
from .edital import distribuicao_por_regras, topicos_com_ia, topicos_por_regras
from .extrair import extrair_texto
from .modelos import Edital, Prova, ler_distribuicao, slug
from .ranking import ConfigRanking, calcular_ranking, relatorio_markdown
from .separar import aplicar_gabarito, ler_gabarito, separar
from .simulado import gerar_simulado


def importar_prova(arm: Armazem, pdf, banca, orgao, cargo, ano, gabarito=None, fonte=None,
                   disciplina=None, prova_id=None, modo="auto", ocr=None) -> Prova:
    texto = extrair_texto(pdf, ocr=ocr)
    questoes = separar(texto, modo=modo)
    if gabarito:
        aplicar_gabarito(questoes, ler_gabarito(extrair_texto(gabarito, ocr=ocr)))
    if disciplina:
        for q in questoes:
            q.disciplina = q.disciplina or disciplina
    prova_id = prova_id or slug(f"{banca}-{ano}-{orgao}-{cargo}")
    prova = Prova(id=prova_id, banca=banca, orgao=orgao, cargo=cargo, ano=int(ano), fonte=fonte, questoes=questoes)
    caminho = arm.salvar_prova(prova)
    com_gab = sum(1 for q in questoes if q.gabarito or q.anulada)
    print(f"✔ {len(questoes)} questões salvas em {caminho} ({com_gab} com gabarito)")
    if len(questoes) == 0:
        print("  Nenhuma questão encontrada. Tente --modo ia ou --ocr.", file=sys.stderr)
    return prova


def importar_edital(arm: Armazem, arquivo, edital_id, nome, banca=None, cargo=None, data_prova=None,
                    distribuicao=None, modo="regras", ocr=None) -> Edital:
    texto = extrair_texto(arquivo, ocr=ocr)
    if modo == "ia":
        if not cargo:
            raise RuntimeError("Informe o cargo para o modo ia achar o conteúdo programático certo.")
        topicos, dist = topicos_com_ia(texto, edital_id, cargo)
    else:
        topicos, dist = topicos_por_regras(texto, edital_id), distribuicao_por_regras(texto)
    dist.update(ler_distribuicao(distribuicao))
    # Mantém classificações e simulados de uma importação anterior do mesmo edital
    try:
        antigo = arm.edital(edital_id)
        mesmos = [t.topico for t in antigo.topicos] == [t.topico for t in topicos]
        classificacoes = antigo.classificacoes if mesmos else {}
        simulados = antigo.simulados if mesmos else []
    except FileNotFoundError:
        classificacoes, simulados = {}, []
    edital = Edital(id=edital_id, nome=nome, banca=banca, cargo=cargo, data_prova=data_prova, topicos=topicos,
                    classificacoes=classificacoes, distribuicao=dist, simulados=simulados)
    caminho = arm.salvar_edital(edital)
    disciplinas = list(dict.fromkeys(t.disciplina for t in topicos))
    print(f"✔ {len(topicos)} tópicos em {len(disciplinas)} disciplinas salvos em {caminho}")
    for d in disciplinas:
        qtd = f" · {dist[d]} questões na prova" if d in dist else ""
        print(f"  - {d}: {sum(1 for t in topicos if t.disciplina == d)} tópicos{qtd}")
    return edital


def cmd_importar_prova(a: argparse.Namespace) -> None:
    importar_prova(Armazem(a.dados), a.pdf, a.banca, a.orgao, a.cargo, a.ano, gabarito=a.gabarito, fonte=a.fonte,
                   disciplina=a.disciplina, prova_id=a.id, modo=a.modo, ocr=a.ocr)


def cmd_importar_edital(a: argparse.Namespace) -> None:
    importar_edital(Armazem(a.dados), a.arquivo, a.id, a.nome, banca=a.banca, cargo=a.cargo,
                    data_prova=a.data_prova, distribuicao=a.distribuicao, modo=a.modo, ocr=a.ocr)


def _provas_filtradas(arm: Armazem, a: argparse.Namespace) -> list[Prova]:
    provas = arm.provas()
    if getattr(a, "bancas", None):
        alvo = {slug(b) for b in a.bancas}
        provas = [p for p in provas if slug(p.banca) in alvo]
    if getattr(a, "desde", None):
        provas = [p for p in provas if p.ano >= a.desde]
    return provas


def classificar_edital(arm: Armazem, edital: Edital, provas: list[Prova], modo: str = "regras",
                       so_novas: bool = False) -> dict:
    itens = [(p.questao_id(q), q) for p in provas for q in p.questoes if not q.anulada]
    if so_novas:
        itens = [(qid, q) for qid, q in itens if qid not in edital.classificacoes]
    if not itens:
        return {}
    if modo == "ia":
        novas = classificar_com_ia(itens, edital.topicos)
    else:
        novas = classificar_por_regras(itens, edital.topicos)
    edital.classificacoes.update(novas)
    arm.salvar_edital(edital)

    # Preenche o "assunto" das questões com o tópico do edital (usado nos filtros do app).
    nome_topico = {t.id: t.topico for t in edital.topicos}
    for p in provas:
        mudou = False
        for q in p.questoes:
            c = novas.get(p.questao_id(q))
            if c and not q.assunto:
                q.assunto = nome_topico[c["topico_id"]]
                mudou = True
        if mudou:
            arm.salvar_prova(p)
    print(f"✔ {len(novas)} de {len(itens)} questões ligadas a tópicos do edital '{edital.id}' (modo {modo})")
    return novas


def cmd_classificar(a: argparse.Namespace) -> None:
    arm = Armazem(a.dados)
    provas = _provas_filtradas(arm, a)
    if not provas:
        sys.exit("Nenhuma questão importada. Use 'agente importar-prova' primeiro.")
    classificar_edital(arm, arm.edital(a.edital), provas, a.modo)


def _config(a: argparse.Namespace, edital: Edital) -> ConfigRanking:
    return ConfigRanking(
        ano_referencia=getattr(a, "ano_ref", None) or date.today().year,
        banca_alvo=getattr(a, "banca", None) or edital.banca,
        meia_vida=getattr(a, "meia_vida", 3.0),
        fator_outra_banca=getattr(a, "fator_outra_banca", 0.35),
    )


def ranking_edital(arm: Armazem, edital: Edital, provas: list[Prova], cfg: ConfigRanking, mostrar=True) -> str:
    calcular_ranking(edital, provas, cfg)
    arm.salvar_edital(edital)
    total = sum(len(p.questoes) for p in provas)
    md = relatorio_markdown(edital, cfg, total)
    caminho = arm.salvar_relatorio(f"{edital.id}.md", md)
    if mostrar:
        print(md)
    print(f"✔ Ranking de '{edital.id}' salvo em {caminho}")
    return md


def simulado_edital(arm: Armazem, edital: Edital, provas: list[Prova], cfg: ConfigRanking,
                    total: int = 40, semente: int | None = None, substituir: bool = True) -> dict:
    sim = gerar_simulado(edital, provas, cfg, total=total, semente=semente)
    faltaram = sim.pop("faltaram")
    if substituir:
        # Mantém só os simulados criados à mão; o automático é refeito
        edital.simulados = [s for s in edital.simulados if not s.get("automatico")]
        sim["id"] = f"{edital.id}-auto"
        sim["nome"] = f"Simulado do cargo — {edital.cargo or edital.nome}"
    sim["automatico"] = substituir
    edital.simulados.append(sim)
    arm.salvar_edital(edital)
    print(f"✔ Simulado '{sim['nome']}' com {len(sim['questoes'])} questões")
    for d, n in faltaram.items():
        print(f"  ! {d}: faltaram {n} questões (importe mais provas dessa disciplina)", file=sys.stderr)
    return sim


def cmd_ranking(a: argparse.Namespace) -> None:
    arm = Armazem(a.dados)
    edital = arm.edital(a.edital)
    ranking_edital(arm, edital, arm.provas(), _config(a, edital))


def cmd_gerar_simulado(a: argparse.Namespace) -> None:
    arm = Armazem(a.dados)
    edital = arm.edital(a.edital)
    simulado_edital(arm, edital, arm.provas(), _config(a, edital), total=a.total, semente=a.semente,
                    substituir=not a.adicionar)


def cmd_processar(a: argparse.Namespace) -> None:
    """Para cada edital: classifica as questões, calcula o ranking e monta o simulado do cargo."""
    arm = Armazem(a.dados)
    provas = arm.provas()
    if not provas:
        sys.exit("Nenhuma prova importada ainda.")
    editais = [arm.edital(a.edital)] if a.edital else arm.editais()
    if not editais:
        sys.exit("Nenhum edital importado ainda.")
    for edital in editais:
        print(f"\n=== {edital.nome} ===")
        classificar_edital(arm, edital, provas, a.modo, so_novas=not a.refazer)
        cfg = _config(a, edital)
        ranking_edital(arm, edital, provas, cfg, mostrar=False)
        simulado_edital(arm, edital, provas, cfg, total=a.total)
    if a.exportar:
        a.saida = a.exportar
        cmd_exportar(a)


def cmd_importar_lote(a: argparse.Namespace) -> None:
    from .lote import importar_lote

    arm = Armazem(a.dados)
    importar_lote(arm, a.planilha, importar_prova, importar_edital, modo=a.modo)
    if a.processar:
        a.edital, a.refazer, a.exportar = None, False, a.exportar
        cmd_processar(a)


def cmd_exportar(a: argparse.Namespace) -> None:
    """Gera um JSON único que o app usa quando o Supabase não está configurado."""
    arm = Armazem(a.dados)
    questoes = []
    for p in arm.provas():
        for q in p.questoes:
            d = q.para_dict()
            d.update(id=p.questao_id(q), prova_id=p.id, banca=p.banca, orgao=p.orgao, cargo=p.cargo, ano=p.ano)
            questoes.append(d)
    editais = []
    for e in arm.editais():
        d = e.para_dict()
        d.pop("classificacoes", None)
        editais.append(d)
    saida = Path(a.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps({"questoes": questoes, "editais": editais}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"✔ {len(questoes)} questões e {len(editais)} editais exportados para {saida}")


def cmd_enviar(a: argparse.Namespace) -> None:
    from .supabase_sync import Supabase

    arm = Armazem(a.dados)
    sb = Supabase()
    total = sum(sb.enviar_prova(p) for p in arm.provas())
    editais = arm.editais()
    for e in editais:
        sb.enviar_edital(e)
    print(f"✔ Enviado ao Supabase: {total} questões e {len(editais)} editais")


def montar_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="agente", description="Agente de análise de bancas de concurso")
    ap.add_argument("--dados", help="pasta dos dados (padrão: ./dados ou $AGENTE_DADOS)")
    sub = ap.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("importar-prova", help="lê o PDF de uma prova (e o gabarito) e salva as questões")
    p.add_argument("pdf")
    p.add_argument("--gabarito")
    p.add_argument("--banca", required=True)
    p.add_argument("--orgao", required=True)
    p.add_argument("--cargo", required=True)
    p.add_argument("--ano", type=int, required=True)
    p.add_argument("--fonte", help="link oficial de onde a prova foi baixada")
    p.add_argument("--disciplina", help="disciplina padrão, se a prova não tiver títulos")
    p.add_argument("--id")
    p.add_argument("--modo", choices=["auto", "regras", "ia"], default="auto")
    p.add_argument("--ocr", action="store_true", default=None, help="força OCR (PDF escaneado)")
    p.set_defaults(func=cmd_importar_prova)

    p = sub.add_parser("importar-edital", help="lê o conteúdo programático e cria os tópicos")
    p.add_argument("arquivo", help="PDF do edital (modo ia) ou .txt com o conteúdo programático")
    p.add_argument("--id", required=True)
    p.add_argument("--nome", required=True)
    p.add_argument("--banca")
    p.add_argument("--cargo")
    p.add_argument("--data-prova", help="AAAA-MM-DD")
    p.add_argument("--distribuicao", help='questões por disciplina: "Português=10; Conhecimentos Específicos=20"')
    p.add_argument("--modo", choices=["regras", "ia"], default="regras")
    p.add_argument("--ocr", action="store_true", default=None)
    p.set_defaults(func=cmd_importar_edital)

    p = sub.add_parser("classificar", help="liga as questões importadas aos tópicos do edital")
    p.add_argument("--edital", required=True)
    p.add_argument("--modo", choices=["regras", "ia"], default="regras")
    p.add_argument("--bancas", nargs="*", help="usar só provas destas bancas")
    p.add_argument("--desde", type=int, help="usar só provas a partir deste ano")
    p.set_defaults(func=cmd_classificar)

    p = sub.add_parser("ranking", help="calcula o peso e a chance de cada tópico")
    p.add_argument("--edital", required=True)
    p.add_argument("--banca", help="banca de referência (padrão: a do edital)")
    p.add_argument("--ano-ref", type=int)
    p.add_argument("--meia-vida", type=float, default=3.0)
    p.add_argument("--fator-outra-banca", type=float, default=0.35)
    p.set_defaults(func=cmd_ranking)

    p = sub.add_parser("gerar-simulado", help="monta o simulado do cargo a partir do edital")
    p.add_argument("--edital", required=True)
    p.add_argument("--total", type=int, default=40, help="nº de questões se o edital não tiver quadro de provas")
    p.add_argument("--semente", type=int, help="para sortear sempre o mesmo simulado")
    p.add_argument("--adicionar", action="store_true", help="cria um simulado extra em vez de refazer o automático")
    p.set_defaults(func=cmd_gerar_simulado)

    def opcoes_processar(p):
        p.add_argument("--modo", choices=["regras", "ia"], default="regras", help="modo da classificação")
        p.add_argument("--total", type=int, default=40)
        p.add_argument("--exportar", metavar="ARQUIVO_JSON", help="no fim, exporta para o app (ex.: ../app/src/data/banco.json)")

    p = sub.add_parser("processar", help="classifica, calcula o ranking e monta o simulado de cada edital")
    p.add_argument("--edital", help="só este edital (padrão: todos)")
    p.add_argument("--refazer", action="store_true", help="reclassifica também as questões já classificadas")
    opcoes_processar(p)
    p.set_defaults(func=cmd_processar)

    p = sub.add_parser("importar-lote", help="importa todas as provas e editais listados numa planilha CSV")
    p.add_argument("planilha")
    p.add_argument("--processar", action="store_true", help="depois de importar, roda o 'processar' em todos os editais")
    opcoes_processar(p)
    p.set_defaults(func=cmd_importar_lote)

    p = sub.add_parser("exportar", help="gera o JSON para o app funcionar sem Supabase")
    p.add_argument("--saida", default="../app/src/data/banco.json")
    p.set_defaults(func=cmd_exportar)

    p = sub.add_parser("enviar", help="envia tudo para o Supabase")
    p.set_defaults(func=cmd_enviar)
    return ap


def main(argv: list[str] | None = None) -> None:
    a = montar_parser().parse_args(argv)
    try:
        a.func(a)
    except (RuntimeError, FileNotFoundError) as e:
        sys.exit(f"Erro: {e}")


if __name__ == "__main__":
    main()
