"""Lê os documentos de base/ e os divide em pedaços (seção, janela de palavras ou documento inteiro)."""
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "base"


@dataclass(frozen=True)
class Documento:
    id: str  # caminho relativo sem .md, ex.: precos/tabela-de-precos
    titulo: str
    area: str
    vigente: bool
    corpo: str


@dataclass(frozen=True)
class Pedaco:
    id: int
    doc: str
    titulo: str
    secao: str
    texto: str
    area: str
    vigente: bool

    @property
    def para_indice(self) -> str:
        return f"{self.titulo} › {self.secao}\n{self.texto}"


def normalizar(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"\s+", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")).strip()


def ler(pasta: Path = BASE, extras: tuple[Path, ...] = ()) -> list[Documento]:
    docs = []
    for raiz in (pasta, *extras):
        for p in sorted(raiz.rglob("*.md")):
            meta, corpo = re.match(r"^---\n(.*?)\n---\n(.*)$", p.read_text(encoding="utf-8"), re.S).groups()
            m = dict(linha.split(": ", 1) for linha in meta.splitlines())
            docs.append(Documento(p.relative_to(raiz).with_suffix("").as_posix(), m["titulo"], m["area"], m["vigente"] == "sim", corpo))
    return docs


def _tabelas_em_linhas(texto: str) -> str:
    """Cada linha de tabela vira 'coluna: valor; coluna: valor', que se lê sozinha."""
    saida, cab = [], None
    for linha in texto.splitlines():
        if linha.startswith("|"):
            celulas = [c.strip() for c in linha.strip("|").split("|")]
            if all(re.fullmatch(r":?-+:?", c) for c in celulas):
                continue
            if cab is None:
                cab = celulas
                continue
            saida.append("; ".join(f"{h}: {c}" for h, c in zip(cab, celulas, strict=False)) + ".")
        else:
            cab = None
            saida.append(linha)
    return "\n".join(saida)


def _limpar(texto: str) -> str:
    texto = _tabelas_em_linhas(texto)
    texto = re.sub(r"\*\*(.+?)\*\*", r"\1", texto)
    texto = re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", texto, flags=re.M)
    return re.sub(r"\n{2,}", "\n", texto).strip()


def secoes(doc: Documento) -> list[tuple[str, str]]:
    partes = re.split(r"^## (.+)$", doc.corpo, flags=re.M)
    return [(titulo.strip(), _limpar(texto)) for titulo, texto in zip(partes[1::2], partes[2::2], strict=True)]


def partir(docs: list[Documento], modo: str = "secao", palavras: int = 40) -> list[Pedaco]:
    out = []
    for d in docs:
        if modo == "documento":
            blocos = [("documento inteiro", "\n".join(t for _, t in secoes(d)))]
        elif modo == "secao":
            blocos = secoes(d)
        elif modo == "janela":
            ws = " ".join(t for _, t in secoes(d)).split()
            blocos = [(f"trecho {i // palavras + 1}", " ".join(ws[i:i + palavras])) for i in range(0, len(ws), palavras)]
        else:
            raise ValueError(modo)
        out += [Pedaco(len(out) + i, d.id, d.titulo, s, t, d.area, d.vigente) for i, (s, t) in enumerate(blocos)]
    return out


def frases(texto: str) -> list[str]:
    """Frases e linhas de tabela: a unidade que a resposta extrativa copia."""
    out = []
    for linha in texto.splitlines():
        out += [f.strip() for f in re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9\"])", linha) if len(f.strip()) > 3]
    return out
