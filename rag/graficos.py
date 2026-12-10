"""python -m rag.graficos: gráficos do README a partir de resultados/."""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from rag.base import RAIZ

RES, IMG = RAIZ / "resultados", RAIZ / "imagens"
TEXTO, TEXTO2, GRADE = "#191919", "#666666", "#eeeeee"
COR = {"bm25": "#9c9c9c", "embeddings": "#f47230", "hibrido": "#257de0"}
NOME = {"bm25": "BM25 (palavras)", "embeddings": "embeddings", "hibrido": "híbrido"}


def _eixo(ax):
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color("#cccccc")
    ax.tick_params(colors=TEXTO2)
    ax.set_axisbelow(True)


def metricas():
    r = json.loads((RES / "avaliacao.json").read_text(encoding="utf-8"))
    nomes = [("fonte_1", "fonte certa em 1º"), ("fonte_3", "fonte certa entre as 3"), ("correta", "resposta certa com fonte")]
    fig, ax = plt.subplots(figsize=(8, 3.8), dpi=150)
    _eixo(ax)
    ax.grid(axis="x", color=GRADE)
    y = np.arange(len(nomes))[::-1]
    for k, b in enumerate(["bm25", "embeddings", "hibrido"]):
        for i, (m, _) in enumerate(nomes):
            s = r[b]["teste"][m]
            yy = y[i] + (1 - k) * 0.26
            ax.barh(yy, 100 * s["taxa"], height=0.24, color=COR[b], label=NOME[b] if i == 0 else None)
            ax.text(100 * s["taxa"] + 1, yy, f"{s['acertos']}/35", va="center", fontsize=8, color=TEXTO)
    ax.set_yticks(y, [n for _, n in nomes], color=TEXTO)
    ax.set_xlim(0, 112)
    ax.set_xlabel("% das 35 perguntas de teste que têm resposta na base", color=TEXTO2)
    ax.set_title("O híbrido acha a fonte; a resposta extrativa perde no caminho", color=TEXTO, loc="left", fontsize=12)
    ax.legend(frameon=False, labelcolor=TEXTO, loc="lower right", fontsize=8)
    fig.tight_layout()
    fig.savefig(IMG / "1-metricas.png")


def confianca():
    d = pd.read_csv(RES / "teste_por_pergunta.csv")
    d = d[d.buscador == "hibrido"]
    lim = json.loads((RES / "limiares.json").read_text(encoding="utf-8"))["hibrido"]
    fig, ax = plt.subplots(figsize=(8, 2.8), dpi=150)
    _eixo(ax)
    ax.spines["left"].set_visible(False)
    rng = np.random.default_rng(0)
    for k, (tem, rot, cor) in enumerate([(True, "têm resposta (35)", "#257de0"), (False, "não têm resposta (6)", "#f47230")]):
        x = d[d.tem_resposta == tem].confianca
        ax.scatter(x, np.full(len(x), k) + rng.uniform(-0.12, 0.12, len(x)), s=60, color=cor, edgecolor="white", linewidth=1.5, zorder=3)
        ax.text(0.17, k, rot, va="center", color=TEXTO, fontsize=9)
    ax.axvline(lim, color=TEXTO2, linestyle="--", linewidth=1)
    ax.text(lim + 0.005, 1.45, f"limiar escolhido no desenvolvimento ({lim:.2f})", color=TEXTO2, fontsize=8)
    ax.set_yticks([])
    ax.set_xlim(0.15, 0.9)
    ax.set_ylim(-0.5, 1.7)
    ax.set_xlabel("similaridade da melhor seção com a pergunta (híbrido, 41 perguntas de teste)", color=TEXTO2)
    ax.set_title("Nenhum limiar separa o que está na base do que não está", color=TEXTO, loc="left", fontsize=12)
    fig.tight_layout()
    fig.savefig(IMG / "2-confianca.png")


if __name__ == "__main__":
    IMG.mkdir(exist_ok=True)
    metricas()
    confianca()
