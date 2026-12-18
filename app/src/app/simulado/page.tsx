import FormFiltros from "@/components/FormFiltros";
import Simulado from "@/components/Simulado";
import { opcoesDeFiltro, sortearQuestoes } from "@/lib/dados";
import { lerFiltros } from "@/lib/tipos";

export const dynamic = "force-dynamic";

type Params = Promise<Record<string, string | string[] | undefined>>;

export default async function PaginaSimulado({ searchParams }: { searchParams: Params }) {
  const params = await searchParams;
  const filtros = lerFiltros(params);
  const iniciar = params.iniciar === "1";
  const quantidade = Math.min(100, Math.max(1, Number(params.quantidade) || 10));
  const minutos = Math.min(300, Math.max(0, Number(params.minutos) || 0));
  const opcoes = await opcoesDeFiltro();

  if (iniciar) {
    const questoes = await sortearQuestoes(filtros, quantidade);
    return (
      <div className="space-y-5">
        <h1 className="font-serif text-2xl font-bold">Simulado</h1>
        {questoes.length === 0 ? (
          <p className="cartao">Nenhuma questão com gabarito para esses filtros.</p>
        ) : (
          <Simulado questoes={questoes} minutos={minutos} />
        )}
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <h1 className="font-serif text-2xl font-bold">Montar simulado</h1>
      <p className="text-sm text-black/70">Escolha os filtros. As questões são sorteadas e o gabarito aparece só no final.</p>
      <FormFiltros
        acao="/simulado"
        filtros={filtros}
        opcoes={opcoes}
        rotuloBotao="Começar simulado"
        extra={
          <>
            <input type="hidden" name="iniciar" value="1" />
            <label className="space-y-1 text-xs font-medium text-black/70">
              Número de questões
              <input type="number" name="quantidade" min={1} max={100} defaultValue={10} />
            </label>
            <label className="space-y-1 text-xs font-medium text-black/70">
              Tempo em minutos (0 = sem limite)
              <input type="number" name="minutos" min={0} max={300} defaultValue={0} />
            </label>
          </>
        }
      />
    </div>
  );
}
