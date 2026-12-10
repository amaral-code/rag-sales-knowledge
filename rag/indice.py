"""Índice: embeddings no DuckDB (FLOAT[384] + array_cosine_similarity) e BM25 em memória."""
import time
from pathlib import Path

import duckdb
import numpy as np
from fastembed import TextEmbedding
from rank_bm25 import BM25Okapi

from rag.base import Pedaco, frases, normalizar

MODELO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DIM = 384
PARADAS = set("a o e de da do das dos em no na nos nas um uma uns umas pra para por com que se ao aos as os eu ele ela "
              "voces a gente tem ter qual quais quanto quantos quantas como onde quando isso esse essa dele dela".split())
_modelo = None


def modelo() -> TextEmbedding:
    global _modelo
    if _modelo is None:
        _modelo = TextEmbedding(MODELO, cache_dir=str(Path.home() / ".cache" / "fastembed"))
    return _modelo


def vetores(textos: list[str]) -> np.ndarray:
    v = np.array(list(modelo().embed(textos)), dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def palavras(texto: str) -> list[str]:
    return [w for w in "".join(c if c.isalnum() else " " for c in normalizar(texto)).split() if w not in PARADAS]


class Indice:
    def __init__(self, pedacos: list[Pedaco]):
        t = time.perf_counter()
        self.pedacos = pedacos
        self.frases = [(p.id, f) for p in pedacos for f in frases(p.texto)]
        self.v_frases = vetores([f"{self.pedacos[i].secao}: {f}" for i, f in self.frases])
        self.db = duckdb.connect()
        self.db.execute(f"create table pedacos (id integer, doc varchar, area varchar, vigente boolean, v float[{DIM}])")
        v = vetores([p.para_indice for p in pedacos])
        self.db.executemany("insert into pedacos values (?, ?, ?, ?, ?)",
                            [(p.id, p.doc, p.area, p.vigente, v[i].tolist()) for i, p in enumerate(pedacos)])
        self.bm25 = BM25Okapi([palavras(p.para_indice) for p in pedacos])
        self.segundos_indexacao = time.perf_counter() - t

    def _onde(self, filtro: dict | None) -> tuple[str, list]:
        if not filtro:
            return "", []
        conds, args = [], []
        if filtro.get("so_vigentes"):
            conds.append("vigente")
        if filtro.get("sem_areas"):
            conds.append("area not in (" + ",".join("?" * len(filtro["sem_areas"])) + ")")
            args += list(filtro["sem_areas"])
        return ("where " + " and ".join(conds)) if conds else "", args

    def por_embedding(self, qv: np.ndarray, k: int, filtro: dict | None = None) -> list[tuple[int, float]]:
        onde, args = self._onde(filtro)
        sql = (f"select id, array_cosine_similarity(v, ?::float[{DIM}]) as s from pedacos {onde} "
               "order by s desc limit ?")
        return [(int(i), float(s)) for i, s in self.db.execute(sql, [qv.tolist(), *args, k]).fetchall()]

    def por_bm25(self, pergunta: str, k: int, filtro: dict | None = None) -> list[tuple[int, float]]:
        s = self.bm25.get_scores(palavras(pergunta))
        if filtro:
            onde, args = self._onde(filtro)
            permitidos = {int(i) for (i,) in self.db.execute(f"select id from pedacos {onde}", args).fetchall()}
            s = np.where([i in permitidos for i in range(len(s))], s, -np.inf)
        ordem = np.argsort(-s)[:k]
        return [(int(i), float(s[i])) for i in ordem if np.isfinite(s[i])]
