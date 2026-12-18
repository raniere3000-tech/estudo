-- Esquema do banco de questões (Supabase / PostgreSQL)
-- Rode no SQL Editor do Supabase antes de usar o app ou o comando `agente enviar`.

create extension if not exists "pgcrypto";

-- Provas importadas (um caderno de prova = uma linha)
create table if not exists provas (
  id           text primary key,              -- ex.: "fgv-2024-pref-x-professor-ciencias"
  banca        text not null,
  orgao        text not null,
  cargo        text not null,
  ano          int  not null,
  fonte        text,                          -- de onde o PDF veio (site da banca/órgão)
  created_at   timestamptz default now()
);

-- Questões
create table if not exists questoes (
  id           text primary key,              -- "<prova_id>-q<numero>"
  prova_id     text not null references provas(id) on delete cascade,
  numero       int  not null,
  tipo         text not null default 'multipla' check (tipo in ('multipla', 'certo_errado')),
  disciplina   text,
  assunto      text,
  enunciado    text not null,
  alternativas jsonb not null default '[]',   -- [{"letra":"A","texto":"..."}]
  gabarito     text,                          -- "A".."E", "C"/"E" ou null
  anulada      boolean not null default false,
  created_at   timestamptz default now()
);
create index if not exists questoes_prova_idx on questoes(prova_id);
create index if not exists questoes_disciplina_idx on questoes(disciplina);

-- Editais e o conteúdo programático
create table if not exists editais (
  id           text primary key,              -- ex.: "italva-2026-analista-compras"
  nome         text not null,
  banca        text,
  cargo        text,
  data_prova   date,
  distribuicao jsonb not null default '{}',   -- {"Língua Portuguesa": 10, ...} (quadro de provas)
  created_at   timestamptz default now()
);
-- Para bancos criados antes desta coluna existir:
alter table editais add column if not exists distribuicao jsonb not null default '{}';

create table if not exists edital_topicos (
  id           text primary key,              -- "<edital_id>-t<ordem>"
  edital_id    text not null references editais(id) on delete cascade,
  disciplina   text not null,
  topico       text not null,
  ordem        int  not null,
  -- preenchidos pelo comando `agente ranking`
  questoes_encontradas int default 0,
  peso         numeric default 0,             -- % do peso total da disciplina
  chance       text                           -- 'alta' | 'media' | 'baixa'
);
create index if not exists edital_topicos_edital_idx on edital_topicos(edital_id);

-- Ligação questão x tópico do edital (feita pelo comando `agente classificar`)
create table if not exists questao_topico (
  questao_id   text not null references questoes(id) on delete cascade,
  topico_id    text not null references edital_topicos(id) on delete cascade,
  confianca    numeric,
  primary key (questao_id, topico_id)
);

-- Simulados montados pelo agente para cada edital (questões na ordem da prova)
create table if not exists simulados (
  id           text primary key,
  edital_id    text not null references editais(id) on delete cascade,
  nome         text not null,
  questoes     text[] not null default '{}',
  automatico   boolean not null default true,
  created_at   timestamptz default now()
);
create index if not exists simulados_edital_idx on simulados(edital_id);

-- Respostas dos usuários (para quando o login for ligado)
create table if not exists respostas (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null references auth.users(id) on delete cascade,
  questao_id   text not null references questoes(id) on delete cascade,
  resposta     text not null,
  acertou      boolean not null,
  created_at   timestamptz default now()
);
create index if not exists respostas_user_idx on respostas(user_id);

-- Segurança: todo mundo lê o conteúdo; só o agente (service role) escreve.
alter table provas          enable row level security;
alter table questoes        enable row level security;
alter table editais         enable row level security;
alter table edital_topicos  enable row level security;
alter table questao_topico  enable row level security;
alter table simulados       enable row level security;
alter table respostas       enable row level security;

drop policy if exists "leitura publica" on provas;
create policy "leitura publica" on provas         for select using (true);
drop policy if exists "leitura publica" on questoes;
create policy "leitura publica" on questoes       for select using (true);
drop policy if exists "leitura publica" on editais;
create policy "leitura publica" on editais        for select using (true);
drop policy if exists "leitura publica" on edital_topicos;
create policy "leitura publica" on edital_topicos for select using (true);
drop policy if exists "leitura publica" on questao_topico;
create policy "leitura publica" on questao_topico for select using (true);
drop policy if exists "leitura publica" on simulados;
create policy "leitura publica" on simulados      for select using (true);

drop policy if exists "dono le" on respostas;
create policy "dono le" on respostas for select using (auth.uid() = user_id);
drop policy if exists "dono grava" on respostas;
create policy "dono grava" on respostas for insert with check (auth.uid() = user_id);

-- Visão usada pelo app: questão + dados da prova
create or replace view questoes_completas with (security_invoker = true) as
select q.*, p.banca, p.orgao, p.cargo, p.ano
from questoes q join provas p on p.id = q.prova_id;
