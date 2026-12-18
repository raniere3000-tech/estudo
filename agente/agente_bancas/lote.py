"""Importação em lote a partir de uma planilha CSV (pode ser salva pelo Excel ou Google Planilhas).

Colunas (a ordem não importa; separador "," ou ";"):

tipo         prova | edital
arquivo      caminho do PDF/TXT (relativo à pasta da planilha)
gabarito     (prova) caminho do gabarito
banca        FGV, Cebraspe, IBFC...
orgao        (prova) órgão do concurso
cargo        cargo da prova ou do edital
ano          (prova) ano de aplicação
fonte        (prova) link oficial de onde a prova foi baixada
id           (edital: obrigatório) identificador curto, ex.: italva-analista
nome         (edital) nome para exibir
data_prova   (edital) AAAA-MM-DD
distribuicao (edital) "Português=10 | Conhecimentos Específicos=20" (use | para não confundir com o ; da planilha)
modo         auto | regras | ia (opcional)
disciplina   (prova) disciplina padrão, se a prova não tiver títulos
"""

from __future__ import annotations

import csv
from pathlib import Path
import sys

from .armazem import Armazem

OBRIGATORIAS = {
    "prova": ["arquivo", "banca", "orgao", "cargo", "ano"],
    "edital": ["arquivo", "id", "nome"],
}


def ler_planilha(caminho: str | Path) -> list[dict]:
    caminho = Path(caminho)
    texto = caminho.read_text(encoding="utf-8-sig")
    dialeto = csv.Sniffer().sniff(texto.splitlines()[0], delimiters=",;\t")
    linhas = []
    for i, linha in enumerate(csv.DictReader(texto.splitlines(), dialect=dialeto), start=2):
        linha = {(k or "").strip().lower(): (v or "").strip() for k, v in linha.items()}
        if not any(linha.values()):
            continue
        linha["_linha"] = i
        linhas.append(linha)
    return linhas


def importar_lote(arm: Armazem, planilha: str | Path, importar_prova, importar_edital, modo: str | None = None) -> tuple[int, int, list[str]]:
    """Importa todas as linhas; um erro numa linha não interrompe as outras."""
    base = Path(planilha).parent
    linhas = ler_planilha(planilha)
    provas = editais = 0
    erros: list[str] = []

    def caminho(v: str) -> str | None:
        return str((base / v).resolve()) if v else None

    # Editais primeiro, depois provas (a ordem não muda o resultado, só deixa o log mais claro)
    for linha in sorted(linhas, key=lambda l: l.get("tipo") != "edital"):
        tipo = linha.get("tipo", "").lower()
        n = linha["_linha"]
        try:
            if tipo not in OBRIGATORIAS:
                raise ValueError(f"tipo '{tipo}' inválido (use prova ou edital)")
            faltando = [c for c in OBRIGATORIAS[tipo] if not linha.get(c)]
            if faltando:
                raise ValueError(f"faltam as colunas {', '.join(faltando)}")
            if tipo == "edital":
                importar_edital(
                    arm, caminho(linha["arquivo"]), linha["id"], linha["nome"],
                    banca=linha.get("banca") or None, cargo=linha.get("cargo") or None,
                    data_prova=linha.get("data_prova") or None, distribuicao=linha.get("distribuicao") or None,
                    modo=linha.get("modo") or "regras",
                )
                editais += 1
            else:
                importar_prova(
                    arm, caminho(linha["arquivo"]), linha["banca"], linha["orgao"], linha["cargo"], int(linha["ano"]),
                    gabarito=caminho(linha.get("gabarito", "")), fonte=linha.get("fonte") or None,
                    disciplina=linha.get("disciplina") or None, prova_id=linha.get("id") or None,
                    modo=linha.get("modo") or "auto",
                )
                provas += 1
        except Exception as e:  # noqa: BLE001 - registra e segue para a próxima linha
            erros.append(f"linha {n}: {e}")
            print(f"✘ linha {n}: {e}", file=sys.stderr)

    print(f"\nLote: {provas} provas e {editais} editais importados, {len(erros)} com erro.")
    return provas, editais, erros
