# Proposal

## Why

O projeto já possui pacientes, sintomas, parâmetros e motor de priorização, mas ainda não abre atendimentos nem apresenta uma fila operável. Esta change conecta essas capacidades em fluxos de recepção auditáveis e ordenados dinamicamente.

## What Changes

- Atualizar o modelo de atendimento e as operações específicas do repositório para persistência em memória, estados, observações, horários e auditoria.
- Adicionar serviço de abertura e cancelamento com permissões, validação de paciente/sintomas, capacidade da fila, cálculo inicial e bloqueio de duplicidade ativa.
- Adicionar listagem da fila aguardando atendimento com pontuação recalculada no relógio informado e dados de paciente/sintomas.
- Popular o seed com três atendimentos fictícios aguardando para que a recepção tenha uma fila inicial ordenada.
- Integrar abertura e cancelamento com motivo à página `/recepcao`, mantendo cadastro e busca de pacientes já existentes.
- Não implementar início clínico, conclusão médica, prescrição, diagnóstico ou persistência externa.

## Capabilities

### New Capabilities
- `abertura-atendimento-e-fila`: abertura, cancelamento e listagem de atendimentos de recepção com fila dinâmica e auditável.

### Modified Capabilities
- Nenhuma. A matrícula de pacientes, o catálogo de sintomas, os parâmetros e o motor de priorização permanecem compatíveis.

## Impact

- Código: `app/dominio/modelos.py`, `app/dados/repositorio.py`, `app/dados/seed.py`, `app/servicos/atendimentos.py` e `app/paginas/recepcao.py`.
- Testes: `tests/test_atendimentos_e_fila.py`, além da suíte pytest existente.
- Dependências: nenhuma nova; dados permanecem em memória e usuários são atendidos por perfil no serviço.
