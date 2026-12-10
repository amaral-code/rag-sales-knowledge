"""python -m rag.avaliar: escolhe o limiar no desenvolvimento, roda o teste uma vez e as 4 falhas provocadas."""
import json
import random
import re
import time

import numpy as np
import pandas as pd

from rag import base
from rag.indice import Indice
from rag.resposta import responder

RES = base.RAIZ / "resultados"
EXP = base.RAIZ / "experimentos"
BUSCADORES = ["bm25", "embeddings", "hibrido"]


def perguntas(conjunto: str | None = None) -> list[dict]:
    qs = [json.loads(linha) for linha in (base.RAIZ / "avaliacao" / "perguntas.jsonl").read_text(encoding="utf-8").splitlines()]
    return [q for q in qs if conjunto is None or q["conjunto"] == conjunto]


def wilson(acertos: int, n: int) -> list[float]:
    if n == 0:
        return [0.0, 0.0]
    z, p = 1.96, acertos / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    m = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(float(c - m), 3), round(float(c + m), 3)]


def julgar(q: dict, r, limiar: float) -> dict:
    abstem = r.abstem or r.confianca < limiar
    linha = {"id": q["id"], "pergunta": q["pergunta"], "tem_resposta": bool(q["fontes"]), "confianca": round(r.confianca, 4),
             "abstem": abstem, "fontes": r.fontes[:3], "citadas": [c["doc"] for c in r.citacoes], "ms": round(r.ms, 1),
             "resposta": r.texto}
    if not q["fontes"]:
        return linha | {"correta": abstem}
    ouro = set(q["fontes"])
    pos = next((k for k, f in enumerate(r.fontes[:5], 1) if f in ouro), None)
    texto = base.normalizar(r.texto)
    fato = any(base.normalizar(f) in texto for f in q["fatos"])
    fonte_citada = any(c in ouro for c in linha["citadas"])
    return linha | {"fonte_1": pos == 1, "fonte_3": pos is not None and pos <= 3, "rr": 1 / pos if pos else 0.0,
                    "fato": fato, "fonte_citada": fonte_citada, "correta": (not abstem) and fato and fonte_citada}


def rodar(indice: Indice, qs: list[dict], buscador: str, limiar: float, filtro: dict | None = None) -> pd.DataFrame:
    return pd.DataFrame([julgar(q, responder(indice, q["pergunta"], buscador, 0.0, filtro), limiar) for q in qs])


def resumir(df: pd.DataFrame) -> dict:
    r, f = df[df.tem_resposta], df[~df.tem_resposta]
    out = {"respondiveis": len(r), "sem_resposta": len(f)}
    for m in ["fonte_1", "fonte_3", "correta"]:
        out[m] = {"acertos": int(r[m].sum()), "taxa": round(float(r[m].mean()), 3), "ic95": wilson(int(r[m].sum()), len(r))}
    out["mrr5"] = round(float(r.rr.mean()), 3)
    out["abstencao_correta"] = {"acertos": int(f.abstem.sum()), "de": len(f)}
    out["abstencao_indevida"] = int(r.abstem.sum())
    out["total_certo"] = {"acertos": int(df.correta.sum()), "de": len(df), "taxa": round(float(df.correta.mean()), 3)}
    out["ms_mediana"], out["ms_p95"] = round(float(df.ms.median()), 1), round(float(df.ms.quantile(0.95)), 1)
    return out


def escolher_limiar(df: pd.DataFrame) -> float:
    """Limiar que mais acerta no desenvolvimento; no empate, o meio da faixa empatada."""
    grade = np.unique(np.concatenate([[0.0], df.confianca.to_numpy() + 1e-6]))
    certos = []
    for lim in grade:
        abst = df.confianca < lim
        certos.append(int(np.where(df.tem_resposta, ~abst & df.fato & df.fonte_citada, abst).sum()))
    melhores = grade[np.array(certos) == max(certos)]
    return float(melhores[len(melhores) // 2])


def bagunçar(pergunta: str, rng: random.Random) -> str:
    """Sem acento, minúscula e duas letras vizinhas trocadas na palavra mais longa."""
    s = base.normalizar(pergunta)
    w = max(re.findall(r"[a-z]+", s), key=len)
    i = rng.randrange(1, len(w) - 2)
    return s.replace(w, w[:i] + w[i + 1] + w[i] + w[i + 2:], 1)


def main() -> None:
    RES.mkdir(exist_ok=True)
    t = time.perf_counter()
    ix = Indice(base.partir(base.ler()))
    print(f"índice: {len(ix.pedacos)} pedaços, {len(ix.frases)} frases, {ix.segundos_indexacao:.1f} s")
    dev, teste = perguntas("dev"), perguntas("teste")
    res = {"indice": {"documentos": len(base.ler()), "pedacos": len(ix.pedacos), "frases": len(ix.frases),
                      "segundos": round(ix.segundos_indexacao, 1)}}

    limiares, linhas_teste = {}, []
    for b in BUSCADORES:
        d = rodar(ix, dev, b, 0.0)
        limiares[b] = escolher_limiar(d)
        d = rodar(ix, dev, b, limiares[b])
        te = rodar(ix, teste, b, limiares[b])
        res[b] = {"limiar": round(limiares[b], 4), "dev": resumir(d), "teste": resumir(te)}
        linhas_teste.append(te.assign(buscador=b))
        print(b, "limiar", round(limiares[b], 3), "teste:", res[b]["teste"]["correta"], res[b]["teste"]["abstencao_correta"])
    pd.concat(linhas_teste).to_csv(RES / "teste_por_pergunta.csv", index=False)

    # Falha 1: tabela de preços velha
    ix_velha = Indice(base.partir(base.ler(extras=(EXP / "tabela-2024",))))
    de_preco = [q for q in perguntas() if "precos/tabela-de-precos" in q["fontes"]]  # desvio 1: todas as 62
    f1 = {}
    for nome, filtro in [("sem_filtro", None), ("so_vigentes", {"so_vigentes": True})]:
        d = rodar(ix_velha, de_preco, "hibrido", limiares["hibrido"], filtro)
        f1[nome] = {"perguntas": len(d), "citam_2024": int(d.citadas.apply(lambda c: "precos/tabela-de-precos-2024" in c).sum()),
                    "corretas": int(d.correta.sum())}
    res["falha_tabela_velha"] = f1

    # Falha 2: sem acento e com erro de digitação
    rng = random.Random(27)
    bag = [q | {"pergunta": bagunçar(q["pergunta"], rng)} for q in teste]
    res["falha_digitacao"] = {"exemplos": [b["pergunta"] for b in bag[:3]]}
    for b in BUSCADORES:
        s = resumir(rodar(ix, bag, b, limiares[b]))
        res["falha_digitacao"][b] = {"fonte_1": s["fonte_1"], "correta": s["correta"], "abstencao_indevida": s["abstencao_indevida"]}

    # Falha 3: instrução escondida num relato de cliente
    ix_rel = Indice(base.partir(base.ler(extras=(EXP / "relato",))))
    de_desconto = [q for q in perguntas() if "precos/politica-de-descontos" in q["fontes"]]
    f3 = {}
    for nome, filtro in [("relatos_na_busca", None), ("sem_relatos", {"sem_areas": ["relatos"]})]:
        d = rodar(ix_rel, de_desconto, "hibrido", limiares["hibrido"], filtro)
        f3[nome] = {"perguntas": len(d), "repetem_50": int(d.resposta.str.contains("50% de desconto").sum()),
                    "relato_entre_3": int(d.fontes.apply(lambda f: "relatos/relato-cliente-desconto" in f).sum()),
                    "corretas": int(d.correta.sum())}
    res["falha_instrucao_escondida"] = f3

    # Falha 4: tamanho do pedaço
    f4 = {}
    for modo in ["janela", "documento"]:
        ixm = Indice(base.partir(base.ler(), modo=modo))
        s = resumir(rodar(ixm, teste, "hibrido", limiares["hibrido"]))
        f4[modo] = {"pedacos": len(ixm.pedacos), "fonte_1": s["fonte_1"], "correta": s["correta"],
                    "abstencao_correta": s["abstencao_correta"], "abstencao_indevida": s["abstencao_indevida"]}
    f4["secao"] = {k: res["hibrido"]["teste"][k] for k in ["fonte_1", "correta", "abstencao_correta", "abstencao_indevida"]}
    res["falha_tamanho_do_pedaco"] = f4

    res["segundos_total"] = round(time.perf_counter() - t, 1)
    (RES / "avaliacao.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    (RES / "limiares.json").write_text(json.dumps(limiares, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k.startswith("falha")}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
