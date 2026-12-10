# Runbook do assistente

## Rodar

```bash
pip install -r requirements.txt
streamlit run app.py           # baixa o modelo (220 MB) na primeira vez; depois indexa em cerca de 30 s
```

Na interface, a resposta só usa documentos `vigente: sim` e não usa relatos de clientes (falhas 1 e 3 do protocolo).

## Adicionar ou mudar um documento

1. Crie o `.md` em `base/<área>/`, com o cabeçalho `titulo`, `area`, `vigente` e `atualizado`, e as seções em `##`. Cada seção vira um pedaço: escreva cada uma para ser lida sozinha.
2. **Documento que substitui outro:** marque o antigo com `vigente: nao`, ou apague-o. Sem isso, 2 de 5 respostas de preço citaram a tabela velha.
3. **Relato de cliente, ticket ou e-mail:** use a área `relatos`, que a interface não usa como fonte.
4. Se a mudança cria uma resposta nova, acrescente a pergunta em `avaliacao/perguntas.jsonl`, no conjunto `dev`.
5. Abra o PR: o CI roda a avaliação inteira e barra a mudança se a fonte entre as 3 primeiras cair abaixo de 90% ou a resposta correta abaixo de 65%.

## Acompanhar

Cada consulta grava uma linha em `logs/consultas.jsonl`: horário, hash da pergunta, buscador, confiança, se respondeu, fontes citadas e latência. **O texto da pergunta não é gravado**, porque o vendedor pode colar dado de cliente.

```bash
python -m rag.saude            # termina com código 1 se houver alerta
```

| Alerta | Provável causa | O que fazer |
| --- | --- | --- |
| mais de 30% das consultas sem resposta | falta documento, ou o limiar está alto para o tipo de pergunta real | ler os documentos mais citados e as perguntas relatadas pelo time; escrever o documento que falta |
| p95 acima de 500 ms | máquina lenta ou base muito maior | ver o número de pedaços; acima de 100 mil, trocar a varredura por um índice HNSW (decisão 2) |

## Alguém relatou uma resposta errada

1. Pegue o texto exato da pergunta com quem relatou e calcule o hash: `python -c "import hashlib; print(hashlib.sha256('<pergunta>'.encode()).hexdigest()[:12])"`.
2. Ache a linha no registro: confiança, fontes e citações.
3. **Fonte errada:** o documento certo não tem as palavras que o time usa. Acrescente um parágrafo com esses termos.
4. **Fonte certa e frase errada:** é limite da resposta extrativa (decisão 4). Reescreva a seção para o fato ficar numa frase só.
5. Acrescente a pergunta à avaliação, para o erro não voltar.

## Trocar o limiar

O limiar só é escolhido de novo no conjunto `dev` (`python -m rag.avaliar` grava `resultados/limiares.json`). **Não ajuste olhando o teste.** No teste, nenhum limiar separa as perguntas com resposta das sem resposta (gráfico 2 do README).
