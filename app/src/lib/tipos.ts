export type Alternativa = { letra: string; texto: string };

export type Questao = {
  id: string;
  prova_id: string;
  numero: number;
  tipo: "multipla" | "certo_errado";
  disciplina: string | null;
  assunto: string | null;
  enunciado: string;
  alternativas: Alternativa[];
  gabarito: string | null;
  anulada: boolean;
  banca: string;
  orgao: string;
  cargo: string;
  ano: number;
};

export type Topico = {
  id: string;
  disciplina: string;
  topico: string;
  ordem: number;
  questoes_encontradas: number;
  peso: number;
  chance: "alta" | "media" | "baixa" | null;
};

export type SimuladoEdital = {
  id: string;
  nome: string;
  questoes: string[];
  automatico?: boolean;
};

export type Edital = {
  id: string;
  nome: string;
  banca: string | null;
  cargo: string | null;
  data_prova: string | null;
  /** disciplina -> nº de questões na prova */
  distribuicao: Record<string, number>;
  topicos: Topico[];
  simulados: SimuladoEdital[];
};

export type Filtros = {
  banca?: string;
  ano?: string;
  disciplina?: string;
  assunto?: string;
  cargo?: string;
  busca?: string;
};

export type OpcoesFiltro = {
  bancas: string[];
  anos: string[];
  disciplinas: string[];
  assuntos: string[];
  cargos: string[];
};

export const CAMPOS_FILTRO = ["banca", "ano", "disciplina", "assunto", "cargo", "busca"] as const;

export function lerFiltros(params: Record<string, string | string[] | undefined>): Filtros {
  const f: Filtros = {};
  for (const c of CAMPOS_FILTRO) {
    const v = params[c];
    const s = Array.isArray(v) ? v[0] : v;
    if (s) f[c] = s;
  }
  return f;
}
