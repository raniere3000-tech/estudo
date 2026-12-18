import Link from "next/link";
import FormFiltros from "@/components/FormFiltros";
import QuestaoCard from "@/components/QuestaoCard";
import { buscarQuestoes, opcoesDeFiltro, POR_PAGINA } from "@/lib/dados";
import { lerFiltros } from "@/lib/tipos";

export const dynamic = "force-dynamic";

type Params = Promise<Record<string, string | string[] | undefined>>;

export default async function PaginaQuestoes({ searchParams }: { searchParams: Params }) {
  const params = await searchParams;
  const filtros = lerFiltros(params);
  const pagina = Math.max(1, Number(params.pagina) || 1);
  const [{ questoes, total }, opcoes] = await Promise.all([buscarQuestoes(filtros, pagina), opcoesDeFiltro()]);
  const paginas = Math.max(1, Math.ceil(total / POR_PAGINA));

  const linkPagina = (p: number) => {
    const sp = new URLSearchParams(filtros as Record<string, string>);
    sp.set("pagina", String(p));
    return `/questoes?${sp}`;
  };

  return (
    <div className="space-y-5">
      <h1 className="font-serif text-2xl font-bold">Questões</h1>
      <FormFiltros acao="/questoes" filtros={filtros} opcoes={opcoes} />
      <p className="text-sm text-black/60">
        {total} {total === 1 ? "questão encontrada" : "questões encontradas"}
      </p>
      <div className="space-y-5">
        {questoes.map((q, i) => (
          <QuestaoCard key={q.id} questao={q} indice={(pagina - 1) * POR_PAGINA + i + 1} />
        ))}
      </div>
      {paginas > 1 && (
        <nav className="flex items-center justify-between">
          {pagina > 1 ? (
            <Link className="botao-claro" href={linkPagina(pagina - 1)}>
              ← Anterior
            </Link>
          ) : (
            <span />
          )}
          <span className="text-sm text-black/60">
            Página {pagina} de {paginas}
          </span>
          {pagina < paginas ? (
            <Link className="botao-claro" href={linkPagina(pagina + 1)}>
              Próxima →
            </Link>
          ) : (
            <span />
          )}
        </nav>
      )}
    </div>
  );
}
