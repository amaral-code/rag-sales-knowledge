"""streamlit run app.py: assistente para vendas e suporte, com citação clicável de cada frase."""
import json

import streamlit as st

from rag import base
from rag.indice import Indice
from rag.resposta import responder

REPO = "https://github.com/amaral-code/rag-sales-knowledge/blob/main/base"
REGISTRO = base.RAIZ / "logs" / "consultas.jsonl"


def ancora(secao: str) -> str:
    """Âncora que o GitHub gera para um título: minúsculas, sem pontuação, espaços viram hífens."""
    s = "".join(c for c in secao.lower() if c.isalnum() or c in " -")
    return s.replace(" ", "-")


@st.cache_resource(show_spinner="Indexando a base…")
def indice() -> Indice:
    return Indice(base.partir(base.ler()))


@st.cache_data
def limiar() -> float:
    arq = base.RAIZ / "resultados" / "limiares.json"
    return json.loads(arq.read_text(encoding="utf-8"))["hibrido"] if arq.exists() else 0.0


st.set_page_config(page_title="Base de conhecimento NovaTech", page_icon="📚")
st.title("Base de conhecimento NovaTech")
st.caption("Respostas copiadas dos documentos oficiais, sempre com a fonte. Sem fonte, sem resposta.")

pergunta = st.text_input("Sua pergunta", placeholder="Ex.: até quanto de desconto posso dar sem aprovação?")
if pergunta:
    r = responder(indice(), pergunta, "hibrido", limiar(), {"so_vigentes": True, "sem_areas": ["relatos"]}, registro=REGISTRO)
    if r.abstem:
        st.warning(r.texto)
    else:
        for i, c in enumerate(r.citacoes, 1):
            st.markdown(f"{c['frase']} [[{i}]]({REPO}/{c['doc']}.md#{ancora(c['secao'])})")
        st.markdown("**Fontes**")
        for i, c in enumerate(r.citacoes, 1):
            st.markdown(f"{i}. [{c['titulo']} › {c['secao']}]({REPO}/{c['doc']}.md#{ancora(c['secao'])})")
    with st.expander("Como a resposta foi encontrada"):
        st.write(f"Confiança {r.confianca:.2f} (limiar {limiar():.2f}) · {r.ms:.0f} ms")
        st.dataframe(r.trechos, hide_index=True)
