import Link from "next/link";
import { notFound } from "next/navigation";
import { buscarEdital } from "@/lib/dados";
import type { Topico } from "@/lib/tipos";

export const dynamic = "force-dynamic";

const estilos: Record<string, { rotulo: string; classe: string; barra: string }> = {
  alta: { rotulo: "Alta", classe: "bg-erro/10 text-erro", barra: "bg-erro" },
  media: { rotulo: "Média", classe: "bg-amber-100 text-amber-800", barra: "bg-amber-500" },
  baixa: { rotulo: "Baixa", classe: "bg-black/5 text-black/60", barra: "bg-black/25" },
};

export default async function PaginaEdital({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const edital = await buscarEdital(id);
  if (!edital) notFound();

  const porDisciplina = new Map<string, Topico[]>();
  for (const t of edital.topicos) {
    porDisciplina.set(t.disciplina, [...(porDisciplina.get(t.disciplina) ?? []), t]);
  }

  return (
    <div className="space-y-6">
      <div>
        <Link href="/editais" className="text-sm text-marca">
          ← Editais
        </Link>
        <h1 className="mt-1 font-serif text-2xl font-bold">{edital.nome}</h1>
        <p className="text-sm text-black/60">
          {[
            edital.banca,
            edital.cargo,
            edital.data_prova && `prova em ${new Date(edital.data_prova + "T12:00").toLocaleDateString("pt-BR")}`,
          ]
            .filter(Boolean)
            .join(" · ")}
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Link href={`/editais/${id}/plano`} className="cartao block hover:border-marca/40">
          <p className="font-semibold text-marca">Plano de estudos</p>
          <p className="text-sm text-black/65">Semana a semana até a prova, na ordem do que mais cai.</p>
        </Link>
        <Link href={`/editais/${id}/simulado`} className="cartao block hover:border-marca/40">
          <p className="font-semibold text-marca">Simulado do cargo</p>
          <p className="text-sm text-black/65">
            {edital.simulados[0]
              ? `${edital.simulados[0].questoes.length} questões no formato da prova.`
              : "Ainda não gerado: rode o agente."}
          </p>
        </Link>
      </div>
      <p className="rounded-md bg-marca/10 px-3 py-2 text-sm text-marca-escura">
        Estimativa de incidência com base em provas anteriores. Não é previsão das questões: use para decidir a ordem de
        estudo, sem abandonar os outros tópicos.
      </p>
      {[...porDisciplina.entries()].map(([disciplina, topicos]) => {
        const maior = Math.max(...topicos.map((t) => t.peso), 1);
        return (
          <section key={disciplina} className="cartao space-y-4">
            <h2 className="font-semibold">{disciplina}</h2>
            <ol className="space-y-4">
              {[...topicos]
                .sort((a, b) => b.peso - a.peso)
                .map((t) => {
                  const e = estilos[t.chance ?? "baixa"];
                  return (
                    <li key={t.id} className="space-y-1.5">
                      <div className="flex items-start justify-between gap-3">
                        <Link
                          href={`/questoes?assunto=${encodeURIComponent(t.topico)}`}
                          className="text-sm leading-snug hover:text-marca hover:underline"
                        >
                          {t.topico}
                        </Link>
                        <span className={`shrink-0 rounded px-2 py-0.5 text-xs font-semibold ${e.classe}`}>{e.rotulo}</span>
                      </div>
                      <div className="flex items-center gap-3">
                        <div className="h-2 flex-1 overflow-hidden rounded-full bg-black/5">
                          <div className={`h-full rounded-full ${e.barra}`} style={{ width: `${(100 * t.peso) / maior}%` }} />
                        </div>
                        <span className="w-28 shrink-0 text-right text-xs text-black/60">
                          {Number(t.peso).toFixed(1)}% · {t.questoes_encontradas} {t.questoes_encontradas === 1 ? "questão" : "questões"}
                        </span>
                      </div>
                    </li>
                  );
                })}
            </ol>
          </section>
        );
      })}
    </div>
  );
}
