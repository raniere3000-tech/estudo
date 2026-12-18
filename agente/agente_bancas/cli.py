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
from .edital import topicos_com_ia, topicos_por_regras
from .extrair import extrair_texto
from .modelos import Edital, Prova, slug
from .ranking import ConfigRanking, calcular_ranking, relatorio_markdown
from .separar import aplicar_gabarito, ler_gabarito, separar


def cmd_importar_prova(a: argparse.Namespace) -> None:
    arm = Armazem(a.dados)
    texto = extrair_texto(a.pdf, ocr=a.ocr)
    questoes = separar(texto, modo=a.modo)
    if a.gabarito:
        aplicar_gabarito(questoes, ler_gabarito(extrair_texto(a.gabarito, ocr=a.ocr)))
    if a.disciplina:
        for q in questoes:
            q.disciplina = q.disciplina or a.disciplina
    prova_id = a.id or slug(f"{a.banca}-{a.ano}-{a.orgao}-{a.cargo}")
    prova = Prova(id=prova_id, banca=a.banca, orgao=a.orgao, cargo=a.cargo, ano=a.ano, fonte=a.fonte, questoes=questoes)
    caminho = arm.salvar_prova(prova)
    com_gab = sum(1 for q in questoes if q.gabarito or q.anulada)
    print(f"✔ {len(questoes)} questões salvas em {caminho} ({com_gab} com gabarito)")
    if len(questoes) == 0:
        print("  Nenhuma questão encontrada. Tente --modo ia ou --ocr.", file=sys.stderr)


def cmd_importar_edital(a: argparse.Namespace) -> None:
    arm = Armazem(a.dados)
    texto = extrair_texto(a.arquivo, ocr=a.ocr)
    if a.modo == "ia":
        if not a.cargo:
            sys.exit("Informe --cargo para o modo ia achar o conteúdo programático certo.")
        topicos = topicos_com_ia(texto, a.id, a.cargo)
    else:
        topicos = topicos_por_regras(texto, a.id)
    edital = Edital(id=a.id, nome=a.nome, banca=a.banca, cargo=a.cargo, data_prova=a.data_prova, topicos=topicos)
    caminho = arm.salvar_edital(edital)
    disciplinas = sorted({t.disciplina for t in topicos})
    print(f"✔ {len(topicos)} tópicos em {len(disciplinas)} disciplinas salvos em {caminho}")
    for d in disciplinas:
        print(f"  - {d}: {sum(1 for t in topicos if t.disciplina == d)} tópicos")


def _provas_filtradas(arm: Armazem, a: argparse.Namespace) -> list[Prova]:
    provas = arm.provas()
    if getattr(a, "bancas", None):
        alvo = {slug(b) for b in a.bancas}
        provas = [p for p in provas if slug(p.banca) in alvo]
    if getattr(a, "desde", None):
        provas = [p for p in provas if p.ano >= a.desde]
    return provas


def cmd_classificar(a: argparse.Namespace) -> None:
    arm = Armazem(a.dados)
    edital = arm.edital(a.edital)
    provas = _provas_filtradas(arm, a)
    itens = [(p.questao_id(q), q) for p in provas for q in p.questoes if not q.anulada]
    if not itens:
        sys.exit("Nenhuma questão importada. Use 'agente importar-prova' primeiro.")
    if a.modo == "ia":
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
    print(f"✔ {len(novas)} de {len(itens)} questões ligadas a tópicos do edital '{edital.id}' (modo {a.modo})")


def cmd_ranking(a: argparse.Namespace) -> None:
    arm = Armazem(a.dados)
    edital = arm.edital(a.edital)
    provas = arm.provas()
    cfg = ConfigRanking(
        ano_referencia=a.ano_ref or date.today().year,
        banca_alvo=a.banca or edital.banca,
        meia_vida=a.meia_vida,
        fator_outra_banca=a.fator_outra_banca,
    )
    calcular_ranking(edital, provas, cfg)
    arm.salvar_edital(edital)
    total = sum(len(p.questoes) for p in provas)
    md = relatorio_markdown(edital, cfg, total)
    caminho = arm.salvar_relatorio(f"{edital.id}.md", md)
    print(md)
    print(f"\n✔ Relatório salvo em {caminho}")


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
    p.add_argument("--data-prova")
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
