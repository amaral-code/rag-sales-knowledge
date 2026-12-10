"""python -m rag.historico: escreve base/historico/ a partir dos tickets reais do gerador."""
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
NOME = {"cobranca": "cobrança", "desempenho": "desempenho", "erro": "erro", "integracao": "integração", "usabilidade": "usabilidade"}


def _br(x: float, casas: int = 1) -> str:
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def gerar() -> None:
    t = pd.read_csv(RAIZ / "entrada" / "tickets.csv", parse_dates=["opened_at", "closed_at"])
    t["horas"] = (t.closed_at - t.opened_at).dt.total_seconds() / 3600
    t["problema"] = t.description.str.extract(r"^([^.]+)\.")[0]
    ini, fim = t.opened_at.min(), t.opened_at.max()
    cab = "---\ntitulo: {t}\narea: historico\nvigente: sim\natualizado: {d}\n---\n# {t}\n\n"
    linhas = [cab.format(t="Histórico de tickets por categoria", d=fim.date()),
              "## Período e volume\n\n",
              f"De {ini:%d/%m/%Y} a {fim:%d/%m/%Y} foram abertos {_br(len(t), 0)} tickets; "
              f"{_br((t.status == 'resolvido').sum(), 0)} estão resolvidos e {(t.status != 'resolvido').sum()} seguem abertos.\n\n",
              "## Tickets por categoria\n\n",
              "| Categoria | Tickets | Tempo mediano até resolver | Nota média de satisfação (1 a 5) |\n| --- | ---: | ---: | ---: |\n"]
    for c, g in t.groupby("category"):
        linhas.append(f"| {NOME[c]} | {len(g)} | {_br(g.horas.median())} horas | {_br(g.csat.mean(), 2)} |\n")
    linhas.append("\n## Problemas mais frequentes\n\n| Problema relatado | Categoria | Tickets |\n| --- | --- | ---: |\n")
    for (p, c), n in t.groupby(["problema", "category"]).size().sort_values(ascending=False).items():
        linhas.append(f"| {p} | {NOME[c]} | {n} |\n")
    (RAIZ / "base" / "historico" / "tickets-por-categoria.md").write_text("".join(linhas), encoding="utf-8")

    pr = [cab.format(t="Histórico de tickets por prioridade", d=fim.date()),
          "## Tickets e tempo de resolução por prioridade\n\n",
          "| Prioridade | Tickets | Tempo mediano até resolver |\n| --- | ---: | ---: |\n"]
    for p in ["urgente", "alta", "média", "baixa"]:
        g = t[t.priority == p]
        pr.append(f"| {p} | {len(g)} | {_br(g.horas.median())} horas |\n")
    nota = t.csat.notna()
    pr.append(f"\n## Satisfação\n\n{_br(100 * nota.mean(), 0)}% dos tickets receberam nota de satisfação. "
              f"A nota média foi {_br(t.csat.mean(), 2)} de 5.\n")
    (RAIZ / "base" / "historico" / "tickets-por-prioridade.md").write_text("".join(pr), encoding="utf-8")


if __name__ == "__main__":
    gerar()
