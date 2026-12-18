import Link from "next/link";
import { contarQuestoes, listarEditais, usandoSupabase } from "@/lib/dados";

export const dynamic = "force-dynamic";

export default async function Inicio() {
  const [total, editais] = await Promise.all([contarQuestoes(), listarEditais()]);
  const cards = [
    { href: "/questoes", titulo: "Resolver questões", texto: "Filtre por banca, ano, disciplina e assunto e veja o gabarito na hora." },
    { href: "/simulado", titulo: "Fazer um simulado", texto: "Questões sorteadas, com tempo e nota no final." },
    { href: "/editais", titulo: "O que mais cai", texto: "Ranking dos assuntos de cada edital, calculado pelo agente a partir de provas anteriores." },
    { href: "/desempenho", titulo: "Meu desempenho", texto: "Acertos por disciplina e por assunto." },
  ];
  return (
    <div className="space-y-8">
      <section className="space-y-2 pt-4">
        <h1 className="font-serif text-3xl font-bold leading-tight sm:text-4xl">Estude pelo que a banca cobra.</h1>
        <p className="text-black/70">
          {total} questões no banco · {editais.length} {editais.length === 1 ? "edital analisado" : "editais analisados"}
        </p>
        {!usandoSupabase && (
          <p className="rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-900">
            Modo de demonstração: usando os dados de exemplo (fictícios). Configure o Supabase para usar o banco real.
          </p>
        )}
      </section>
      <div className="grid gap-4 sm:grid-cols-2">
        {cards.map((c) => (
          <Link key={c.href} href={c.href} className="cartao block transition hover:border-marca/40 hover:shadow">
            <h2 className="font-semibold text-marca">{c.titulo}</h2>
            <p className="mt-1 text-sm text-black/70">{c.texto}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}
