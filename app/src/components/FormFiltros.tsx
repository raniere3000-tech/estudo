import type { Filtros, OpcoesFiltro } from "@/lib/tipos";

type Props = {
  acao: string;
  filtros: Filtros;
  opcoes: OpcoesFiltro;
  extra?: React.ReactNode;
  rotuloBotao?: string;
};

const campos: { nome: keyof OpcoesFiltro; param: keyof Filtros; rotulo: string }[] = [
  { nome: "bancas", param: "banca", rotulo: "Banca" },
  { nome: "anos", param: "ano", rotulo: "Ano" },
  { nome: "disciplinas", param: "disciplina", rotulo: "Disciplina" },
  { nome: "assuntos", param: "assunto", rotulo: "Assunto" },
  { nome: "cargos", param: "cargo", rotulo: "Cargo" },
];

/** Formulário GET: os filtros vão para a URL, então dá para salvar e compartilhar a busca. */
export default function FormFiltros({ acao, filtros, opcoes, extra, rotuloBotao = "Filtrar" }: Props) {
  return (
    <form action={acao} method="get" className="cartao grid gap-3 sm:grid-cols-3">
      {campos.map((c) => (
        <label key={c.param} className="space-y-1 text-xs font-medium text-black/70">
          {c.rotulo}
          <select name={c.param} defaultValue={filtros[c.param] ?? ""}>
            <option value="">Todos</option>
            {opcoes[c.nome].map((v) => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
          </select>
        </label>
      ))}
      <label className="space-y-1 text-xs font-medium text-black/70">
        Palavra no enunciado
        <input type="search" name="busca" defaultValue={filtros.busca ?? ""} placeholder="ex.: pregão" />
      </label>
      {extra}
      <div className="flex items-end gap-2 sm:col-span-3">
        <button className="botao" type="submit">
          {rotuloBotao}
        </button>
        <a href={acao} className="botao-claro">
          Limpar
        </a>
      </div>
    </form>
  );
}
