---
titulo: Contatos não chegam na outra ferramenta
area: suporte
vigente: sim
atualizado: 2026-05-01
---
# Contatos não chegam na outra ferramenta

## Causa mais comum

O webhook da outra ferramenta respondeu com erro várias vezes e foi desativado. Depois de 10 falhas seguidas o NovaCRM pausa o webhook.

## Como resolver

1. Em Configurações > Integrações > Webhooks, veja se o webhook está pausado.
2. Corrija o endereço ou a autenticação do outro lado e clique em "Reativar".
3. Os contatos criados durante a pausa podem ser reenviados em "Reenviar eventos das últimas 72 horas".
