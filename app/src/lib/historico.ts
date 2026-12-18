"use client";

/** Histórico de respostas guardado no navegador (até o login com Supabase ser ligado). */

export type Resposta = {
  questaoId: string;
  disciplina: string | null;
  assunto: string | null;
  banca: string;
  resposta: string;
  acertou: boolean;
  quando: string;
};

const CHAVE = "estudo:respostas";

export function lerHistorico(): Resposta[] {
  try {
    return JSON.parse(localStorage.getItem(CHAVE) ?? "[]");
  } catch {
    return [];
  }
}

export function registrarResposta(r: Omit<Resposta, "quando">) {
  try {
    const lista = lerHistorico();
    lista.push({ ...r, quando: new Date().toISOString() });
    localStorage.setItem(CHAVE, JSON.stringify(lista.slice(-5000)));
  } catch {
    /* navegador sem armazenamento: segue sem salvar */
  }
}

export function limparHistorico() {
  try {
    localStorage.removeItem(CHAVE);
  } catch {
    /* ignora */
  }
}
