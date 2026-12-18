# Estudo: agente de bancas + app de questões

Projeto em duas partes:

| Pasta | O que é |
|---|---|
| `agente/` | Agente em Python que lê provas em PDF, separa as questões, liga cada uma ao edital e calcula os assuntos que mais caem |
| `app/` | Site em Next.js para resolver questões (filtros, gabarito, simulado, desempenho e ranking do edital), no estilo QConcursos |
| `supabase/` | Esquema do banco de dados (PostgreSQL no Supabase) |

```
PDF da prova + gabarito ─┐
                         ├─► agente ─► dados/ (JSON) ─► Supabase ─► app
PDF/texto do edital ─────┘                 └─► relatório do ranking (.md)
```

> O ranking é uma **estimativa de incidência** com base em provas anteriores, não uma previsão das questões.

## 1. Agente

### Jeito mais rápido: tudo de uma vez pela planilha

Coloque os PDFs numa pasta e liste-os numa planilha CSV (pode ser feita no Excel ou no
Google Planilhas e salva como CSV). Modelo: `agente/exemplos/lote_exemplo.csv`.

| tipo | arquivo | gabarito | banca | orgao | cargo | ano | fonte | id | nome | data_prova | distribuicao | modo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| edital | edital_italva.pdf | | IBAM | | Analista de Compras Públicas | | | italva-analista | Italva – Analista de Compras | 2027-02-14 | | ia |
| prova | pref_x_2024.pdf | gab_x_2024.pdf | IBAM | Pref. X | Analista | 2024 | https://... | | | | | |
| prova | camara_y_2023.pdf | gab_y_2023.pdf | FGV | Câmara Y | Analista | 2023 | https://... | | | | | |

```bash
agente importar-lote minha_pasta/lote.csv --processar --modo ia --exportar ../app/src/data/banco.json
```

Para **cada edital**, o `--processar`:
1. liga as questões de todas as bancas aos tópicos do edital;
2. calcula o ranking de assuntos (com mais peso para a banca do edital e provas recentes);
3. monta o **simulado do cargo** seguindo o quadro de provas (nº de questões por disciplina).
   O quadro vem do edital (modo `ia`), de títulos como "LÍNGUA PORTUGUESA (10 questões)" ou
   da coluna `distribuicao` (`Português=10 | Conhecimentos Específicos=20`).

Pode rodar de novo sempre que adicionar provas: o simulado automático é refeito, sem duplicar.
O **plano de estudos** é montado no app, a partir do ranking e da data da prova.

### Passo a passo (um arquivo por vez)

```bash
cd agente
pip install -e ".[dev]"          # use também [ocr] para PDFs escaneados
export ANTHROPIC_API_KEY=...     # opcional: só para os modos com IA

# 1) Importar provas antigas (repita para cada prova)
agente importar-prova prova.pdf --gabarito gabarito.pdf \
  --banca "FGV" --orgao "Prefeitura X" --cargo "Analista" --ano 2024 \
  --fonte "https://link-oficial-da-prova"

# 2) Importar o edital
#    modo regras: um .txt com o conteúdo programático copiado do edital (veja exemplos/edital_exemplo.txt)
agente importar-edital conteudo.txt --id italva-analista --nome "Italva - Analista de Compras" --banca "FGV"
#    modo ia: o PDF inteiro do edital, e o Claude acha o conteúdo do cargo
agente importar-edital edital.pdf --modo ia --cargo "Analista de Compras Públicas" --id italva-analista --nome "..."

# 3) Ligar as questões aos tópicos do edital (regras = grátis; ia = bem mais preciso)
agente classificar --edital italva-analista --modo ia

# 4) Calcular o ranking (gera dados/relatorios/<edital>.md)
agente ranking --edital italva-analista

# 5) Montar o simulado do cargo (ou faça 3+4+5 de uma vez com: agente processar)
agente gerar-simulado --edital italva-analista

# 6) Levar para o app
agente exportar --saida ../app/src/data/banco.json   # modo demonstração, sem banco
agente enviar                                        # ou para o Supabase (SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY)
```

Testes: `cd agente && pytest` (18 testes; os exemplos em `agente/exemplos/` são fictícios).

### Como o peso é calculado

Cada questão ligada a um tópico soma `0,5 ^ (idade da prova / 3 anos) × fator da banca`
(1 para a banca do edital, 0,35 para as outras). Dentro de cada disciplina o total vira 100%,
e a chance é **alta** (≥ 1,5× a média da disciplina), **média** (≥ 0,75×) ou **baixa**.
Ajuste com `--meia-vida` e `--fator-outra-banca`.

### De onde tirar as provas

Prefira os sites oficiais das bancas e dos órgãos, e guarde o link em `--fonte`.
Não use o QConcursos nem outras plataformas pagas como fonte, e leia os termos de uso
de qualquer site antes de automatizar downloads (os da PCI Concursos, por exemplo,
proíbem uso comercial e base de dados concorrente sem autorização).

## 2. App

```bash
cd app
npm install
npm run dev        # http://localhost:3000
```

Sem configuração, o app roda em **modo demonstração** com `src/data/banco.json`.
Para usar o banco real:

1. Crie um projeto em [supabase.com](https://supabase.com) e rode `supabase/schema.sql` no SQL Editor.
2. Copie `app/.env.example` para `app/.env.local` e preencha a URL e a chave **anon**.
3. Rode `agente enviar` para subir as questões.
4. Publique na Vercel apontando para a pasta `app/` e cadastre as mesmas variáveis.

Páginas: Questões (filtros + gabarito), Simulado (sorteio, tempo e nota), Editais (ranking
de assuntos), Desempenho (acertos por disciplina e assunto, salvos no navegador).

Em cada edital:
- **Simulado do cargo**: as questões escolhidas pelo agente, com tempo de prova (3 min/questão) ou sem tempo.
- **Plano de estudos**: você informa a data de início, a data da prova e as horas por semana, e o app
  divide os tópicos em semanas, do que mais cai para o que menos cai, com revisões espaçadas
  (1 e 3 semanas depois), uma reta final com o simulado e mais tempo para os assuntos em que você erra
  muito. Cada item tem um atalho para as questões daquele assunto e uma caixa para marcar como feito.

Testes do plano: `cd app && npm test`.

## Próximos passos

- Login com Supabase Auth para salvar o desempenho na tabela `respostas` (já criada).
- Comentários/resolução das questões gerados pela IA e revisados.
- Filtros por edital ("só questões dos tópicos do meu edital").
- Salvar o progresso do plano na conta (hoje fica no navegador).
