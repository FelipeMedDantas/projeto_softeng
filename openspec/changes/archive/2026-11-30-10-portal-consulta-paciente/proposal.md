# Proposal

## Why

Pacientes precisam acompanhar seu próprio atendimento sem autenticação de funcionário da equipe. Esta change oferece uma consulta pública mínima por CPF e código do atendimento, preservando privacidade e reutilizando o motor e a fila já implementados.

## What Changes

- Tornar a rota `/paciente` acessível diretamente a visitantes, mantendo dados e ações disponíveis somente para o atendimento consultado pelo próprio paciente.
- Adicionar consulta pública segura por CPF sanitizado e código normalizado do atendimento, com resposta genérica para CPF/código inválidos ou incompatíveis.
- Exibir posição, risco, critérios, espera e estimativa somente quando o atendimento estiver `AGUARDANDO`; fornecer orientação para `EM_ATENDIMENTO`, `CONCLUIDO` e `CANCELADO`.
- Exibir o código do atendimento na recepção e nos cards da fila para informar o paciente.
- Registrar consulta realizada em auditoria sem armazenar CPF integral, senha ou token nos detalhes do evento.

## Capabilities

### New Capabilities
- `portal-consulta-paciente`: consulta pública autônoma e privada da situação de um atendimento por CPF e código.

### Modified Capabilities
- Nenhuma spec adicional será criada; a mudança da proteção de `/paciente` será registrada como requisito da nova capability.

## Impact

- Arquivos previstos: `app/dados/repositorio.py`, `app/servicos/atendimentos.py`, `app/paginas/paciente.py`, `app/paginas/recepcao.py`, `app/paginas/endpoints_autenticacao.py` e `app/dominio/autorizacao.py`.
- Testes previstos: `tests/test_portal_consulta_paciente.py`.
- Sem banco externo, login de equipe para o paciente, consulta por número de chamada público ou exposição da fila completa.
