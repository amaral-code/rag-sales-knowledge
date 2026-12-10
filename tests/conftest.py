import pytest

from rag import base
from rag.indice import Indice


@pytest.fixture(scope="session")
def indice():
    return Indice(base.partir(base.ler()))
