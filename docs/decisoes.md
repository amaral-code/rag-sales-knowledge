# Decisões de arquitetura

## 1. Embeddings locais em vez de Amazon Bedrock

**Contexto.** O PDF sugere Bedrock Knowledge Bases. A conta AWS da série não foi ativada com cartão de crédito, e a regra da série é não cadastrar cartão.

**Decisão.** Embeddings multilíngues rodando localmente (`paraphrase-multilingual-MiniLM-L12-v2`, 220 MB, ONNX via fastembed).

**Custo.** Um modelo menor do que os da Bedrock (384 dimensões). Não há chamada de rede, a resposta sai em milissegundos, nenhum dado sai da máquina e o CI roda o sistema inteiro.

## 2. DuckDB como índice vetorial

**Contexto.** São 110 pedaços e 273 frases. Um banco vetorial dedicado (Chroma, pgvector, OpenSearch) teria custo de operação sem ganho de velocidade nesse tamanho.

**Decisão.** Os vetores ficam numa coluna `FLOAT[384]` do DuckDB, e a busca é feita em SQL com `array_cosine_similarity`, varrendo tudo.

**Quando trocar.** Acima de cerca de 100 mil pedaços, ou com várias pessoas escrevendo ao mesmo tempo, passar para pgvector ou para a extensão VSS do DuckDB com índice HNSW.

## 3. Sem LangChain

O fluxo é curto: partir os documentos, buscar, extrair e citar, em cerca de 200 linhas. Escrito direto, cada etapa pode ser testada e medida sozinha. Uma biblioteca de orquestração esconderia a parte que a avaliação mede.

## 4. Resposta extrativa, sem modelo de linguagem

**Contexto.** Não há chave de API de modelo de linguagem neste ambiente, e o projeto não cadastra cartão.

**Decisão.** A resposta é montada com frases copiadas da base, sempre com citação.

**Custo.** A resposta é menos fluida, e uma pergunta que precisa juntar 2 documentos fica pela metade. **Ganho:** a resposta não inventa nenhum número que não esteja na base. A avaliação mede a busca e a citação, que continuam valendo quando um modelo gerador for posto no lugar do extrator.

## 5. Abstenção por limiar

Sem um modelo para julgar se a resposta está na base, a abstenção usa a similaridade da melhor seção. O limiar é escolhido nas 21 perguntas de desenvolvimento, e a avaliação mede quanto ele erra no teste.
