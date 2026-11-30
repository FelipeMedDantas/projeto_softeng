# Proposal

## Why

O projeto já configura gravidade, prioridade legal, bônus de espera e limites de risco, mas ainda não calcula a pontuação nem ordena atendimentos. Esta change torna essas regras executáveis e determinísticas para permitir uso consistente em serviços e testes.

## What Changes

- Adicionar cálculo puro de pontos por sintomas nos modos `maior`, `soma` e `media`, prioridade legal não acumulável e bônus de espera limitado por parâmetro.
- Limitar a pontuação total a `[1, 10]`, classificar risco com os limites configurados e retornar os componentes da pontuação e critérios legais aplicados.
- Adicionar ordenação pura da fila por pontuação dinâmica, maior gravidade individual, precedência legal e chegada mais antiga.
- Adicionar serviço que usa os parâmetros atuais do repositório, mantendo o domínio independente de Reflex e sem alterar registros ou estado compartilhado.
- Não incluir tela, persistência adicional, triagem, diagnóstico ou recomendação clínica.

## Capabilities

### New Capabilities
- `motor-de-priorizacao`: cálculo parametrizado de pontuação, classificação de risco e ordenação determinística dos atendimentos.

### Modified Capabilities
- Nenhuma. As regras existentes de configuração e faixa visual permanecem compatíveis.

## Impact

- Código previsto: `app/dominio/priorizacao.py` e `app/servicos/priorizacao.py`.
- Testes previstos: `tests/test_motor_de_priorizacao.py`, usando entidades e parâmetros fictícios.
- Sem alterações de banco, dependências, Reflex, interface, autenticação ou matriz de permissões.