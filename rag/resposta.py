"""Busca, resposta extrativa com citação, abstenção e registro de cada consulta."""
import hashlib
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from rag.indice import Indice, vetores

RRF_K = 60
NAO_SEI = "Não encontrei isso na base de conhecimento. Confirme com o time responsável antes de responder ao cliente."


@dataclass
class Resposta:
    pergunta: str
    texto: str
    citacoes: list[dict]  # doc, titulo, secao, frase
    fontes: list[str]  # documentos em ordem de busca, sem repetição
    abstem: bool
    confianca: float
    ms: float
    buscador: str
    trechos: list[dict] = field(default_factory=list)


def buscar(indice: Indice, pergunta: str, qv: np.ndarray, buscador: str, k: int = 5, filtro: dict | None = None):
    if buscador == "embeddings":
        return indice.por_embedding(qv, k, filtro)
    if buscador == "bm25":
        return indice.por_bm25(pergunta, k, filtro)
    if buscador == "hibrido":
        pontos: dict[int, float] = {}
        for lista in (indice.por_embedding(qv, 20, filtro), indice.por_bm25(pergunta, 20, filtro)):
            for pos, (i, _) in enumerate(lista):
                pontos[i] = pontos.get(i, 0.0) + 1 / (RRF_K + pos + 1)
        return sorted(pontos.items(), key=lambda x: -x[1])[:k]
    raise ValueError(buscador)


def confianca(indice: Indice, pergunta: str, qv: np.ndarray, buscador: str, filtro: dict | None = None) -> float:
    """Embeddings e híbrido: cosseno da melhor seção. BM25: pontuação BM25 da melhor seção."""
    if buscador == "bm25":
        r = indice.por_bm25(pergunta, 1, filtro)
    else:
        r = indice.por_embedding(qv, 1, filtro)
    return r[0][1] if r else 0.0


def responder(indice: Indice, pergunta: str, buscador: str = "hibrido", limiar: float = 0.0,
              filtro: dict | None = None, n_frases: int = 2, registro: Path | None = None) -> Resposta:
    t = time.perf_counter()
    qv = vetores([pergunta])[0]
    achados = buscar(indice, pergunta, qv, buscador, 5, filtro)
    fontes = list(dict.fromkeys(indice.pedacos[i].doc for i, _ in achados))
    conf = confianca(indice, pergunta, qv, buscador, filtro)
    trechos = [{"doc": indice.pedacos[i].doc, "secao": indice.pedacos[i].secao, "pontos": round(s, 4)} for i, s in achados]
    if conf < limiar or not achados:
        r = Resposta(pergunta, NAO_SEI, [], fontes, True, conf, 0.0, buscador, trechos)
    else:
        top = {i for i, _ in achados[:3]}
        cand = [k for k, (pid, _) in enumerate(indice.frases) if pid in top]
        sims = indice.v_frases[cand] @ qv
        escolhidas = [cand[j] for j in np.argsort(-sims)[:n_frases]]
        cit = []
        for k in escolhidas:
            p = indice.pedacos[indice.frases[k][0]]
            cit.append({"doc": p.doc, "titulo": p.titulo, "secao": p.secao, "frase": indice.frases[k][1]})
        texto = "\n".join(f"{c['frase']} [{c['titulo']} › {c['secao']}]" for c in cit)
        r = Resposta(pergunta, texto, cit, fontes, False, conf, 0.0, buscador, trechos)
    r.ms = (time.perf_counter() - t) * 1000
    if registro is not None:
        registrar(r, registro)
    return r


def registrar(r: Resposta, arquivo: Path) -> None:
    """Uma linha JSON por consulta. A pergunta vai só como hash: o vendedor pode colar dado de cliente."""
    linha = {k: v for k, v in asdict(r).items() if k not in ("pergunta", "texto", "trechos")}
    linha |= {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "pergunta_sha": hashlib.sha256(r.pergunta.encode()).hexdigest()[:12],
              "pergunta_chars": len(r.pergunta), "citacoes": [c["doc"] for c in r.citacoes]}
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with arquivo.open("a", encoding="utf-8") as f:
        f.write(json.dumps(linha, ensure_ascii=False) + "\n")
