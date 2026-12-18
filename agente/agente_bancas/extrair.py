"""Extrai o texto de PDFs de provas, editais e gabaritos.

Usa PyMuPDF (rápido, funciona em PDFs digitais) e trata o layout de duas colunas,
comum em cadernos de prova. Para PDFs escaneados (imagem), usa o Docling com OCR
se ele estiver instalado (`pip install agente-bancas[ocr]`).
"""

from __future__ import annotations

from pathlib import Path
import sys

import pymupdf

# Abaixo disso, em média, a página provavelmente é uma imagem escaneada.
MIN_CARACTERES_POR_PAGINA = 80


def _achar_calha(palavras: list, largura: float) -> float | None:
    """Procura a faixa vertical vazia entre duas colunas (a "calha")."""
    total = len(palavras)
    if total < 20:
        return None
    melhor, melhor_nota = None, -1.0
    for g in range(int(largura * 0.35), int(largura * 0.65), 2):
        cruzam = sum(1 for w in palavras if w[0] < g < w[2])
        if cruzam > total * 0.03:
            continue
        esq = sum(1 for w in palavras if w[2] <= g)
        dir_ = sum(1 for w in palavras if w[0] >= g)
        if min(esq, dir_) < total * 0.15:
            continue
        nota = min(esq, dir_) - abs(g - largura / 2) * 0.01 - cruzam * 5
        if nota > melhor_nota:
            melhor, melhor_nota = float(g), nota
    return melhor


def _linhas(palavras: list) -> list[str]:
    """Agrupa palavras em linhas pela altura e devolve o texto em ordem de leitura."""
    linhas: list[list] = []
    for w in sorted(palavras, key=lambda w: (w[1], w[0])):
        if linhas and abs(linhas[-1][0][1] - w[1]) <= 3:
            linhas[-1].append(w)
        else:
            linhas.append([w])
    return [" ".join(x[4] for x in sorted(l, key=lambda x: x[0])) for l in linhas]


def _texto_da_pagina(pagina: "pymupdf.Page") -> str:
    """Lê a página respeitando duas colunas, quando houver."""
    palavras = pagina.get_text("words")
    if not palavras:
        return ""
    calha = _achar_calha(palavras, pagina.rect.width)
    if calha is None:
        return "\n".join(_linhas(palavras))
    # Linhas com alguma palavra atravessando a calha são de largura total (títulos, cabeçalhos).
    alturas_largas = [w[1] for w in palavras if w[0] < calha < w[2]]
    larga = [w for w in palavras if any(abs(w[1] - y) <= 3 for y in alturas_largas)]
    resto = [w for w in palavras if w not in larga]
    topo = min((w[1] for w in resto), default=0)
    cabecalho = [w for w in larga if w[1] < topo]
    rodape = [w for w in larga if w[1] >= topo]
    esquerda = [w for w in resto if w[0] < calha]
    direita = [w for w in resto if w[0] >= calha]
    return "\n".join(_linhas(cabecalho) + _linhas(esquerda) + _linhas(direita) + _linhas(rodape))


def _texto_com_docling(caminho: Path) -> str:
    try:
        from docling.document_converter import DocumentConverter
    except ImportError as e:  # pragma: no cover - depende de instalação opcional
        raise RuntimeError(
            "Este PDF parece escaneado e precisa de OCR. Instale com: pip install 'agente-bancas[ocr]'"
        ) from e
    resultado = DocumentConverter().convert(str(caminho))  # pragma: no cover
    return resultado.document.export_to_markdown()  # pragma: no cover


def extrair_texto(caminho: str | Path, ocr: bool | None = None) -> str:
    """Devolve o texto do PDF (ou do .txt/.md) indicado.

    ocr=None decide sozinho; True força o Docling; False nunca usa OCR.
    """
    caminho = Path(caminho)
    if caminho.suffix.lower() in {".txt", ".md"}:
        return caminho.read_text(encoding="utf-8")
    if ocr is True:
        return _texto_com_docling(caminho)

    with pymupdf.open(caminho) as doc:
        paginas = [_texto_da_pagina(p) for p in doc]
    texto = "\n\n".join(paginas)

    media = len(texto) / max(1, len(paginas))
    if ocr is None and media < MIN_CARACTERES_POR_PAGINA:
        print(f"[aviso] {caminho.name} tem pouco texto ({media:.0f} caracteres/página); tentando OCR.", file=sys.stderr)
        try:
            return _texto_com_docling(caminho)
        except RuntimeError as e:
            print(f"[aviso] {e}", file=sys.stderr)
    return texto
