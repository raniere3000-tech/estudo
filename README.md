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

# 5) Levar para o app
agente exportar --saida ../app/src/data/banco.json   # modo demonstração, sem banco
agente enviar                                        # ou para o Supabase (SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY)
```

Testes: `cd agente && pytest` (12 testes; os exemplos em `agente/exemplos/` são fictícios).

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

## Próximos passos

- Login com Supabase Auth para salvar o desempenho na tabela `respostas` (já criada).
- Comentários/resolução das questões gerados pela IA e revisados.
- Filtros por edital ("só questões dos tópicos do meu edital").
