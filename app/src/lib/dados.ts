import "server-only";
import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import bancoLocal from "@/data/banco.json";
import type { Edital, Filtros, OpcoesFiltro, Questao, SimuladoEdital, Topico } from "./tipos";

/**
 * Fonte de dados do app.
 * - Com NEXT_PUBLIC_SUPABASE_URL e NEXT_PUBLIC_SUPABASE_ANON_KEY: lê do Supabase.
 * - Sem elas: lê de src/data/banco.json (gerado por `agente exportar`).
 */

const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
const chave = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
const supabase: SupabaseClient | null = url && chave ? createClient(url, chave) : null;

export const usandoSupabase = supabase !== null;

type BancoLocal = { questoes: Questao[]; editais: Edital[] };
const local = bancoLocal as unknown as BancoLocal;
for (const e of local.editais) {
  e.distribuicao ??= {};
  e.simulados ??= [];
}

export const POR_PAGINA = 10;

function normalizar(s: string) {
  return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

function filtrarLocal(f: Filtros): Questao[] {
  const busca = f.busca ? normalizar(f.busca) : null;
  return local.questoes.filter(
    (q) =>
      (!f.banca || q.banca === f.banca) &&
      (!f.ano || String(q.ano) === f.ano) &&
      (!f.disciplina || q.disciplina === f.disciplina) &&
      (!f.assunto || q.assunto === f.assunto) &&
      (!f.cargo || q.cargo === f.cargo) &&
      (!busca || normalizar(q.enunciado).includes(busca)),
  );
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function aplicarFiltros(consulta: any, f: Filtros) {
  if (f.banca) consulta = consulta.eq("banca", f.banca);
  if (f.ano) consulta = consulta.eq("ano", Number(f.ano));
  if (f.disciplina) consulta = consulta.eq("disciplina", f.disciplina);
  if (f.assunto) consulta = consulta.eq("assunto", f.assunto);
  if (f.cargo) consulta = consulta.eq("cargo", f.cargo);
  if (f.busca) consulta = consulta.ilike("enunciado", `%${f.busca}%`);
  return consulta;
}

export async function buscarQuestoes(f: Filtros, pagina = 1): Promise<{ questoes: Questao[]; total: number }> {
  const inicio = (pagina - 1) * POR_PAGINA;
  if (!supabase) {
    const todas = filtrarLocal(f).sort((a, b) => b.ano - a.ano || a.prova_id.localeCompare(b.prova_id) || a.numero - b.numero);
    return { questoes: todas.slice(inicio, inicio + POR_PAGINA), total: todas.length };
  }
  const consulta = aplicarFiltros(supabase.from("questoes_completas").select("*", { count: "exact" }), f)
    .order("ano", { ascending: false })
    .order("prova_id")
    .order("numero")
    .range(inicio, inicio + POR_PAGINA - 1);
  const { data, count, error } = await consulta;
  if (error) throw new Error(error.message);
  return { questoes: (data ?? []) as Questao[], total: count ?? 0 };
}

function unicos(valores: (string | number | null | undefined)[]): string[] {
  return [...new Set(valores.filter((v) => v !== null && v !== undefined && v !== "").map(String))].sort((a, b) =>
    a.localeCompare(b, "pt-BR", { numeric: true }),
  );
}

export async function opcoesDeFiltro(): Promise<OpcoesFiltro> {
  let linhas: Pick<Questao, "banca" | "ano" | "disciplina" | "assunto" | "cargo">[];
  if (!supabase) {
    linhas = local.questoes;
  } else {
    const { data, error } = await supabase
      .from("questoes_completas")
      .select("banca, ano, disciplina, assunto, cargo")
      .limit(20000);
    if (error) throw new Error(error.message);
    linhas = data ?? [];
  }
  return {
    bancas: unicos(linhas.map((l) => l.banca)),
    anos: unicos(linhas.map((l) => l.ano)).reverse(),
    disciplinas: unicos(linhas.map((l) => l.disciplina)),
    assuntos: unicos(linhas.map((l) => l.assunto)),
    cargos: unicos(linhas.map((l) => l.cargo)),
  };
}

function sortear<T>(lista: T[], n: number): T[] {
  const copia = [...lista];
  for (let i = copia.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copia[i], copia[j]] = [copia[j], copia[i]];
  }
  return copia.slice(0, n);
}

export async function sortearQuestoes(f: Filtros, n: number): Promise<Questao[]> {
  if (!supabase) return sortear(filtrarLocal(f).filter((q) => !q.anulada && q.gabarito), n);
  const { data: ids, error } = await aplicarFiltros(
    supabase.from("questoes_completas").select("id").eq("anulada", false).not("gabarito", "is", null),
    f,
  ).limit(3000);
  if (error) throw new Error(error.message);
  const escolhidos = sortear((ids ?? []) as { id: string }[], n).map((r) => r.id);
  if (!escolhidos.length) return [];
  const { data, error: e2 } = await supabase.from("questoes_completas").select("*").in("id", escolhidos);
  if (e2) throw new Error(e2.message);
  return sortear((data ?? []) as Questao[], n);
}

export async function listarEditais(): Promise<Edital[]> {
  if (!supabase) return local.editais;
  const { data, error } = await supabase.from("editais").select("*").order("created_at", { ascending: false });
  if (error) throw new Error(error.message);
  return ((data ?? []) as Edital[]).map((e) => ({ ...e, distribuicao: e.distribuicao ?? {}, topicos: [], simulados: [] }));
}

export async function buscarEdital(id: string): Promise<Edital | null> {
  if (!supabase) return local.editais.find((e) => e.id === id) ?? null;
  const { data: e, error } = await supabase.from("editais").select("*").eq("id", id).maybeSingle();
  if (error) throw new Error(error.message);
  if (!e) return null;
  const { data: topicos, error: e2 } = await supabase
    .from("edital_topicos")
    .select("*")
    .eq("edital_id", id)
    .order("ordem");
  if (e2) throw new Error(e2.message);
  const { data: simulados, error: e3 } = await supabase
    .from("simulados")
    .select("id, nome, questoes, automatico")
    .eq("edital_id", id)
    .order("created_at");
  if (e3) throw new Error(e3.message);
  return {
    ...(e as Edital),
    distribuicao: (e as Edital).distribuicao ?? {},
    topicos: (topicos ?? []) as Topico[],
    simulados: (simulados ?? []) as SimuladoEdital[],
  };
}

/** Busca as questões pelos ids, na mesma ordem da lista. */
export async function questoesPorIds(ids: string[]): Promise<Questao[]> {
  let lista: Questao[];
  if (!supabase) {
    lista = local.questoes.filter((q) => ids.includes(q.id));
  } else {
    const { data, error } = await supabase.from("questoes_completas").select("*").in("id", ids);
    if (error) throw new Error(error.message);
    lista = (data ?? []) as Questao[];
  }
  const porId = new Map(lista.map((q) => [q.id, q]));
  return ids.map((id) => porId.get(id)).filter((q): q is Questao => !!q);
}

export async function contarQuestoes(): Promise<number> {
  if (!supabase) return local.questoes.length;
  const { count } = await supabase.from("questoes").select("id", { count: "exact", head: true });
  return count ?? 0;
}
