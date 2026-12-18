"""Separa o texto de uma prova em questões e lê o gabarito.

Dois modos:
- regras: expressões regulares, sem custo, funcionam na maioria dos cadernos digitais;
- ia: pede ao Claude que devolva as questões em JSON (melhor para layouts difíceis).
O modo "auto" usa as regras e só chama a IA se encontrar poucas questões.
"""

from __future__ import annotations

import re

from .modelos import Alternativa, Questao

# Início de questão: "1.", "01)", "Questão 12", "QUESTÃO Nº 3 -"
RE_INICIO = re.compile(
    # o último caso ("12 O DNA...") é o formato de itens do Cebraspe
    r"^[ \t]*(?:QUEST[ÃA]O[ \t]*(?:N[º°o.]*[ \t]*)?)?(\d{1,3})(?:[ \t]*(?:[.)\-–—:]|$)|[ \t]+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ]))",
    re.IGNORECASE | re.MULTILINE,
)
# Alternativa: "(A) texto", "A) texto", "a. texto", "A - texto"
RE_ALTERNATIVA = re.compile(r"^[ \t]*\(?([A-Ea-e])[ \t]*[).\-–][ \t]*(\S.*)$", re.MULTILINE)
# Título de disciplina: linha toda em maiúsculas, sem números
RE_DISCIPLINA = re.compile(r"^[ \t]*([A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-ZÁÉÍÓÚÂÊÔÃÕÇ /,\-–]{3,60})[ \t]*$", re.MULTILINE)

PALAVRAS_QUE_NAO_SAO_DISCIPLINA = {
    "RASCUNHO", "INSTRUÇÕES", "INSTRUCOES", "ATENÇÃO", "ATENCAO", "BOA PROVA", "GABARITO",
    "TEXTO", "TEXTO I", "TEXTO II", "LEIA O TEXTO", "FIM", "CADERNO DE QUESTÕES",
}


def _limpar(t: str) -> str:
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def _disciplinas_por_posicao(texto: str) -> list[tuple[int, str]]:
    achados = []
    for m in RE_DISCIPLINA.finditer(texto):
        nome = m.group(1).strip(" -–")
        if nome.upper() in PALAVRAS_QUE_NAO_SAO_DISCIPLINA or len(nome.split()) > 8:
            continue
        achados.append((m.start(), nome.title()))
    return achados


def separar_por_regras(texto: str) -> list[Questao]:
    """Acha questões numeradas em sequência (1, 2, 3...) para evitar números soltos no texto."""
    candidatos = list(RE_INICIO.finditer(texto))
    inicios: list[tuple[int, int, int]] = []  # (numero, pos_inicio, pos_fim_marcador)
    esperado = None
    for m in candidatos:
        n = int(m.group(1))
        if esperado is None:
            if n in (1, 2) or (n <= 120 and not inicios):
                inicios.append((n, m.start(), m.end()))
                esperado = n + 1
        elif n == esperado:
            inicios.append((n, m.start(), m.end()))
            esperado = n + 1

    disciplinas = _disciplinas_por_posicao(texto)
    questoes: list[Questao] = []
    for i, (n, ini, fim_marcador) in enumerate(inicios):
        fim = inicios[i + 1][1] if i + 1 < len(inicios) else len(texto)
        bloco = texto[fim_marcador:fim]
        # Corta títulos de disciplina que aparecem no fim do bloco (pertencem à próxima questão).
        for pos, _ in disciplinas:
            if fim_marcador < pos < fim:
                resto = texto[pos:fim]
                if not RE_ALTERNATIVA.search(resto) or resto.count("\n") <= 2:
                    bloco = texto[fim_marcador:pos]
                    break

        alts = list(RE_ALTERNATIVA.finditer(bloco))
        # Só vale como múltipla escolha se as letras vierem em ordem A, B, C...
        letras = [a.group(1).upper() for a in alts]
        alternativas: list[Alternativa] = []
        enunciado = bloco
        if len(letras) >= 2 and letras[: len(letras)] == list("ABCDE"[: len(letras)]):
            enunciado = bloco[: alts[0].start()]
            for j, a in enumerate(alts):
                fim_alt = alts[j + 1].start() if j + 1 < len(alts) else len(bloco)
                texto_alt = _limpar(a.group(2) + bloco[a.end():fim_alt])
                alternativas.append(Alternativa(letra=a.group(1).upper(), texto=texto_alt))

        disciplina = None
        for pos, nome in disciplinas:
            if pos < ini:
                disciplina = nome
        q = Questao(numero=n, enunciado=_limpar(enunciado), alternativas=alternativas, disciplina=disciplina)
        if q.enunciado:
            questoes.append(q)
    return questoes


# ---------------------------------------------------------------- gabarito

RE_PAR = re.compile(r"\b(\d{1,3})\s*[-–:.)]?\s*(ANULADA|ANUL|[A-E]|C|E|X|\*)\b", re.IGNORECASE)


def ler_gabarito(texto: str) -> dict[int, str]:
    """Devolve {numero: 'A'..'E' | 'C' | 'E' | 'ANULADA'}.

    Aceita listas ("01 - A", "2) C") e tabelas (uma linha de números e, abaixo, uma de letras).
    """
    gab: dict[int, str] = {}
    linhas = [l.split() for l in texto.splitlines() if l.strip()]
    # Formato tabela
    for i in range(len(linhas) - 1):
        nums, letras = linhas[i], linhas[i + 1]
        if (
            len(nums) >= 3
            and all(x.isdigit() for x in nums)
            and len(letras) == len(nums)
            and all(re.fullmatch(r"[A-Ea-e]|[Xx*]|ANULADA", x, re.IGNORECASE) for x in letras)
        ):
            for n, l in zip(nums, letras):
                gab[int(n)] = _normalizar_resposta(l)
    if gab:
        return gab
    # Formato lista
    for m in RE_PAR.finditer(texto):
        gab.setdefault(int(m.group(1)), _normalizar_resposta(m.group(2)))
    return gab


def _normalizar_resposta(r: str) -> str:
    r = r.upper()
    if r in {"X", "*", "ANUL", "ANULADA"}:
        return "ANULADA"
    return r


def aplicar_gabarito(questoes: list[Questao], gabarito: dict[int, str]) -> None:
    for q in questoes:
        r = gabarito.get(q.numero)
        if r == "ANULADA":
            q.anulada = True
        elif r:
            q.gabarito = r


# ---------------------------------------------------------------- IA

FERRAMENTA_QUESTOES = {
    "name": "registrar_questoes",
    "description": "Registra as questões completas encontradas no trecho da prova.",
    "input_schema": {
        "type": "object",
        "properties": {
            "questoes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "numero": {"type": "integer"},
                        "disciplina": {"type": ["string", "null"]},
                        "enunciado": {"type": "string", "description": "Texto-base + comando da questão, sem as alternativas"},
                        "alternativas": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {"letra": {"type": "string"}, "texto": {"type": "string"}},
                                "required": ["letra", "texto"],
                            },
                        },
                    },
                    "required": ["numero", "enunciado", "alternativas"],
                },
            }
        },
        "required": ["questoes"],
    },
}

PROMPT_SEPARAR = """Você recebe um trecho do texto extraído de um caderno de prova de concurso público brasileiro.
Extraia TODAS as questões completas do trecho, sem resumir nem corrigir o texto.
- Inclua no enunciado o texto de apoio que a questão usa, quando ele estiver no trecho.
- Questões de certo/errado (estilo Cebraspe) ficam com a lista de alternativas vazia.
- Ignore instruções da prova, cabeçalhos, rodapés e números de página.
- Indique a disciplina pelo título de seção mais próximo, se houver.
Trecho:
<prova>
{trecho}
</prova>"""


def _pedacos(texto: str, tamanho: int = 14000, sobra: int = 2500) -> list[str]:
    if len(texto) <= tamanho:
        return [texto]
    pedacos, i = [], 0
    while i < len(texto):
        pedacos.append(texto[i : i + tamanho])
        i += tamanho - sobra
    return pedacos


def separar_com_ia(texto: str, llm=None) -> list[Questao]:
    from .llm import chamar_ferramenta

    chamar = llm or chamar_ferramenta
    por_numero: dict[int, Questao] = {}
    for trecho in _pedacos(texto):
        dados = chamar(PROMPT_SEPARAR.format(trecho=trecho), FERRAMENTA_QUESTOES)
        for d in dados.get("questoes", []):
            q = Questao(
                numero=int(d["numero"]),
                enunciado=d["enunciado"].strip(),
                alternativas=[Alternativa(a["letra"].upper(), a["texto"].strip()) for a in d.get("alternativas", [])],
                disciplina=d.get("disciplina"),
            )
            antiga = por_numero.get(q.numero)
            # Trechos se sobrepõem: fica a versão mais completa.
            if antiga is None or len(q.enunciado) + len(q.alternativas) * 50 > len(antiga.enunciado) + len(antiga.alternativas) * 50:
                por_numero[q.numero] = q
    return [por_numero[n] for n in sorted(por_numero)]


def separar(texto: str, modo: str = "auto", minimo: int = 5, llm=None) -> list[Questao]:
    if modo == "ia":
        return separar_com_ia(texto, llm)
    questoes = separar_por_regras(texto)
    if modo == "auto" and len(questoes) < minimo:
        try:
            return separar_com_ia(texto, llm)
        except RuntimeError:
            return questoes
    return questoes
