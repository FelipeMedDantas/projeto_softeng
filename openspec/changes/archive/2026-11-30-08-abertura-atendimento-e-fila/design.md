# Design

## Context

Ver proposal.md e `specs/abertura-atendimento-e-fila/spec.md` para motivação e comportamento. O projeto já possui Paciente, Sintoma, Atendimento básico, repositório em memória, catálogo de sintomas, parâmetros e motor puro de priorização. A recepção já mantém gestão de pacientes e pode ser ampliada no mesmo estado Reflex.

## Goals / Non-Goals

**Goals:**
- Modelar atendimentos operacionais sem migração externa e preservar compatibilidade com os campos atuais.
- Tornar abertura, fila e cancelamento transacionais sob RLock no repositório.
- Delegar pontuação ao motor da Change 07 e auditar mutações sem dados pessoais desnecessários.
- Integrar formulários e fila na página `/recepcao` com feedback em português.

**Non-Goals:**
- Não implementar início, conclusão médica, recomendação clínica ou persistência externa.
- Não aumentar ou alterar a matriz de rotas existente.
- Não permitir cancelamento por médico ou de atendimento fora de `AGUARDANDO`.

## Decisions

### Modelo compatível de Atendimento

Preservar os campos posicionais já usados (`id`, `paciente_id`, `criado_em`, `sintomas_ids`, `status`, `pontuacao`) e acrescentar campos defaulted: `observacoes`, `data_hora_chegada`, `data_hora_inicio`, `data_hora_fim`, `usuario_abertura_id`, `pontuacao_total` e `classificacao_risco`. Em `__post_init__`, `data_hora_chegada` recebe `criado_em` quando omitida e ambos mantêm o mesmo horário efetivo. Adicionar `CONCLUIDO` ao enum de status sem remover `NAO_COMPARECEU`, preservando a suíte base.

Alternativa considerada: alterar completamente o dataclass para a ordem contratual nova. Rejeitada por quebrar consumidores e testes posicionais existentes.

### Operações específicas do repositório

Adicionar métodos `listar_atendimentos`, `obter_atendimento`, `criar_atendimento_auditado`, `cancelar_atendimento_auditado` e consultas por paciente/estado. Todas usam `RLock`, verificam unicidade ativa, capacidade e estado dentro da mesma transação e registram auditoria antes de retornar. Falha de auditoria reverte a mutação.

Alternativa considerada: validar no serviço e chamar CRUD genérico. Rejeitada porque corrida entre duas requisições poderia criar duplicidade ou exceder capacidade.

### Serviço de abertura e cancelamento

O serviço valida perfil com `exigir_perfil_para_operacao`; resolve paciente e sintomas ativos; obtém parâmetros vigentes; calcula pontuação inicial via `calcular_pontuacao_atendimento`; cria o atendimento com os dados do ator obtido no backend. CPF não aparece em auditoria e motivo entra apenas em cancelamento, sem dados pessoais desnecessários.

Alternativa considerada: confiar apenas na página ou no perfil visual. Rejeitada pela exigência de autorização no serviço e pelas negativas auditáveis.

### Fila dinâmica

`listar_fila_ordenada` lista atendimentos `AGUARDANDO`, resolve paciente/sintomas e cria `ItemFilaPrioridade`. Usa `ordenar_fila_atendimentos` com o mesmo `agora` para todos os itens, calcula minutos de espera e devolve posição 1-based, nome, sintomas, critérios, pontuação detalhada e risco. Não muta os registros persistidos.

Alternativa considerada: persistir pontuação e posição em cada consulta. Rejeitada porque espera e risco devem ser recalculados dinamicamente sem alterar dados históricos.

### Seed e UI

O seed criará três atendimentos fictícios para pacientes existentes em horários distintos e com sintomas ativos. A recepção conservará o estado de pacientes e acrescentará estados primitivos para seleção de paciente/sintomas, observações, fila e motivo de cancelamento. O estado não será usado como armazenamento compartilhado; todas as mutações continuam no repositório via serviço.

Alternativa considerada: criar atendimentos no repositório genérico. Rejeitada para centralizar validação de dados e permitir idempotência específica no seed.

## Risks / Trade-offs

- [Aberturas simultâneas] → Verificação e criação sob o mesmo RLock, mantendo duplicidade e capacidade como transações únicas.
- [Falha de auditoria] → Reverter criação ou cancelamento dentro do lock.
- [Horários de seed fora do futuro] → Usar relógio local e horários relativos ao instante do seed, sem dados pessoais reais.
- [Compatibilidade do modelo] → Preservar `criado_em` e `pontuacao` como aliases, adicionar campos defaulted e não remover `NAO_COMPARECEU`.

## Migration Plan

Não há migração externa. Todos os registros existentes usam defaults no dataclass; recarregamento do seed não duplica usuários, sintomas, pacientes ou atendimentos existentes. Rollback remove os métodos auditados e novos serviços sem tocar modelos legados além dos aliases defaulted.
