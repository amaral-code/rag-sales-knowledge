"""python -m rag.saude: resumo do registro de consultas (logs/consultas.jsonl)."""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from rag.base import RAIZ


def resumo(arquivo: Path) -> dict:
    linhas = [json.loads(x) for x in arquivo.read_text(encoding="utf-8").splitlines() if x.strip()]
    if not linhas:
        return {"consultas": 0}
    ms = np.array([x["ms"] for x in linhas])
    abst = np.array([x["abstem"] for x in linhas])
    conf = np.array([x["confianca"] for x in linhas])
    docs = Counter(d for x in linhas for d in x["citacoes"])
    alertas = []
    if abst.mean() > 0.30:
        alertas.append(f"{abst.mean():.0%} das consultas sem resposta: falta documento ou o limiar está alto")
    if np.percentile(ms, 95) > 500:
        alertas.append(f"p95 de {np.percentile(ms, 95):.0f} ms, acima de 500 ms")
    return {"consultas": len(linhas), "sem_resposta": round(float(abst.mean()), 3),
            "ms_mediana": round(float(np.median(ms)), 1), "ms_p95": round(float(np.percentile(ms, 95)), 1),
            "confianca_mediana": round(float(np.median(conf)), 3), "documentos_mais_citados": docs.most_common(5),
            "alertas": alertas}


if __name__ == "__main__":
    arq = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "logs" / "consultas.jsonl"
    print(json.dumps(resumo(arq), indent=2, ensure_ascii=False))
    sys.exit(1 if resumo(arq).get("alertas") else 0)
