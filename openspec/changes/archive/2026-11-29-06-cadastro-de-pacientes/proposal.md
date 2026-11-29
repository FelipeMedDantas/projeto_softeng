# Proposal

## Why

O sistema já possui pacientes fictícios de seed, mas não oferece cadastro, validação de CPF, busca ou edição pela equipe. Esta change estabelece um fluxo administrativo auditável que prepara dados confiáveis para a priorização futura sem implementar pontuação ou atendimentos.

## What Changes

- Validar, sanitizar e formatar CPF e dados demográficos do paciente, calculando idade de forma determinística e identificando condições legais de prioridade.
- Implementar cadastro, edição, busca por nome/CPF e consulta por identificador, usando somente o repositório central em memória e registrando auditoria sem expor CPF em logs desnecessários.
- Exigir `recepcao` ou `admin` para criar/editar e permitir consulta por `medico`; manter validação de perfil no serviço.
- Oferecer a gestão de pacientes na área de recepção em `/recepcao` e reutilizar a área em `/admin` para administração. `/recepcao` permanece restrita à `recepcao`, conforme a matriz já especificada.
- Preservar os seis pacientes totais definidos por `base-projeto`; quatro registros fictícios do conjunto representarão idoso, gestante, criança e adulto sem prioridade legal.
- Não implementar cálculo de pontuação, abertura ou gestão de atendimentos/fila.

## Capabilities

### New Capabilities
- `cadastro-de-pacientes`: gestão segura de cadastro, consulta, atualização e classificação demográfica de pacientes.

### Modified Capabilities
- Nenhuma. A matriz de rotas e o requisito-base de seis pacientes seedados permanecem inalterados.

## Impact

- Código previsto: modelo e utilitários de CPF/idade em `app/dominio/`, persistência/seed em `app/dados/repositorio.py` e `app/dados/seed.py`, novo `app/servicos/pacientes.py`, e áreas de pacientes em `app/paginas/recepcao.py` e `app/paginas/admin.py`.
- Interface prevista: busca, formulário de cadastro/edição, lista com idade/prioridades, mensagens curtas em português, alto contraste e layout responsivo.
- Dados de CPF de seed permanecem artificiais e válidos matematicamente, somente para desenvolvimento local; validade matemática não prova que nunca foram atribuídos, conforme `docs/suposicoes.md`.
- Sem banco externo, dependências novas ou mudanças na capability de rotas.