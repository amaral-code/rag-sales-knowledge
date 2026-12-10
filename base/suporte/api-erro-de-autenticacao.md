---
titulo: API retorna erro de autenticação (401)
area: suporte
vigente: sim
atualizado: 2026-05-01
---
# API retorna erro de autenticação (401)

## Causa mais comum

O token OAuth expira em 60 minutos. A integração que não renova o token começa a receber erro 401 uma hora depois de funcionar.

## Como resolver

1. Confira se a integração usa o token de atualização para pedir um token novo antes de 60 minutos.
2. Se o token de atualização também expirou (ele vale 30 dias), gere novas credenciais em Configurações > API > Aplicativos.
3. Confira se o usuário dono das credenciais continua ativo: credenciais de usuário desativado param na hora.
