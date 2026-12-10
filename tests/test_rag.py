import json
import random

import numpy as np
import pytest

from rag import base, historico, saude
from rag.avaliar import bagunçar, perguntas, wilson
from rag.indice import vetores
from rag.resposta import NAO_SEI, buscar, responder


def test_base_tem_42_documentos_e_toda_secao_tem_texto():
    docs = base.ler()
    assert len(docs) == 42
    for d in docs:
        s = base.secoes(d)
        assert s and all(t for _, t in s), d.id


def test_tabela_vira_linhas_que_se_leem_sozinhas():
    d = next(d for d in base.ler() if d.id == "precos/tabela-de-precos")
    texto = dict(base.secoes(d))["Planos da plataforma"]
    assert "Plano: NovaCRM Pro; Preço mensal: R$ 1.290; Usuários incluídos: até 25" in texto
    assert "---" not in texto


def test_toda_pergunta_aponta_para_documento_que_contem_o_fato():
    docs = {d.id: base.normalizar(d.corpo) for d in base.ler()}
    qs = perguntas()
    assert len(qs) == 62 and sum(not q["fontes"] for q in qs) == 12
    for q in qs:
        for f in q["fontes"]:
            assert f in docs, f
        if q["fontes"]:
            assert any(base.normalizar(fa) in " ".join(docs[f] for f in q["fontes"]) for fa in q["fatos"]), q["id"]


def test_historico_e_regenerado_igual_dos_tickets():
    antes = {p: p.read_text(encoding="utf-8") for p in (base.BASE / "historico").glob("*.md")}
    historico.gerar()
    assert {p: p.read_text(encoding="utf-8") for p in antes} == antes


def test_cosseno_no_duckdb_bate_com_numpy(indice):
    q = vetores(["prazo do reembolso"])[0]
    r = indice.por_embedding(q, 3)
    todos = vetores([p.para_indice for p in indice.pedacos]) @ q
    assert [i for i, _ in r] == list(np.argsort(-todos)[:3])
    assert r[0][1] == pytest.approx(float(todos.max()), abs=1e-4)


def test_filtros_tiram_a_area(indice):
    q = vetores(["preço do plano"])[0]
    assert all(indice.pedacos[i].area != "precos" for i, _ in indice.por_embedding(q, 50, {"sem_areas": ["precos"]}))
    assert all(indice.pedacos[i].area != "precos" for i, _ in indice.por_bm25("preço do plano", 50, {"sem_areas": ["precos"]}))


def test_hibrido_soma_as_posicoes_dos_dois_buscadores(indice):
    p = "Qual o preço mensal do Pro?"
    qv = vetores([p])[0]
    emb = [i for i, _ in indice.por_embedding(qv, 20)]
    bm = [i for i, _ in indice.por_bm25(p, 20)]
    esperado = {i: sum(1 / (61 + lst.index(i)) for lst in (emb, bm) if i in lst) for i in set(emb) | set(bm)}
    topo = sorted(esperado, key=lambda i: -esperado[i])[:5]
    assert [i for i, _ in buscar(indice, p, qv, "hibrido")] == topo


def test_resposta_so_copia_frases_da_base_e_cita(indice):
    corpo = {d.id: base.normalizar(" ".join(t for _, t in base.secoes(d))) for d in base.ler()}
    for q in perguntas("dev")[:8]:
        r = responder(indice, q["pergunta"])
        for c in r.citacoes:
            assert base.normalizar(c["frase"]) in corpo[c["doc"]]
            assert f"[{c['titulo']} › {c['secao']}]" in r.texto


def test_abstem_abaixo_do_limiar_e_registra_sem_texto(indice, tmp_path):
    arq = tmp_path / "log.jsonl"
    r = responder(indice, "Qual a cotação do bitcoin hoje? meu CPF é 123", limiar=0.99, registro=arq)
    assert r.abstem and r.texto == NAO_SEI and not r.citacoes
    linha = json.loads(arq.read_text(encoding="utf-8"))
    assert "pergunta" not in linha and "123" not in json.dumps(linha) and len(linha["pergunta_sha"]) == 12


def test_saude_alerta_quando_muita_consulta_fica_sem_resposta(tmp_path):
    arq = tmp_path / "log.jsonl"
    linhas = [json.dumps({"ms": 40, "abstem": i < 4, "confianca": 0.5, "citacoes": []}) for i in range(10)]
    arq.write_text("\n".join(linhas), encoding="utf-8")
    s = saude.resumo(arq)
    assert s["consultas"] == 10 and s["sem_resposta"] == 0.4 and len(s["alertas"]) == 1


def test_auxiliares_da_avaliacao():
    assert bagunçar("Qual o preço mensal do Pro?", random.Random(1)) != "qual o preco mensal do pro?"
    assert "ç" not in bagunçar("Cobrança indevida", random.Random(1))
    lo, hi = wilson(26, 35)
    assert lo < 26 / 35 < hi


def test_app_responde_com_citacao_clicavel():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(base.RAIZ / "app.py"), default_timeout=180).run()
    at.text_input[0].input("Quem aprova 25% de desconto?").run()
    md = " ".join(m.value for m in at.markdown)
    assert "diretor comercial" in md
    assert "https://github.com/amaral-code/rag-sales-knowledge/blob/main/base/precos/politica-de-descontos.md#" in md
