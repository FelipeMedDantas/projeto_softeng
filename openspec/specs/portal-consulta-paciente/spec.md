# Portal de Consulta do Paciente Specification

## Purpose

Permite ao próprio paciente consultar, sem login de funcionário, a situação do seu atendimento por CPF e código, exibindo somente informações privadas correspondentes e sem revelar dados da fila de terceiros.

## Requirements

### Requirement: Rota pública permite consulta do próprio atendimento
A rota `/paciente` SHALL ser acessível diretamente por visitante sem exigir sessão de equipe, sem retirar das demais rotas a matriz de perfis já definida.

#### Scenario: Visitante abre o portal
- **WHEN** um visitante acessa `/paciente` sem cookie de sessão de equipe
- **THEN** a página do portal é apresentada e permite informar CPF e código do atendimento

#### Scenario: Sessão de equipe não amplia dados públicos
- **WHEN** uma sessão de recepção, médico ou administração acessa `/paciente`
- **THEN** o acesso permanece limitado ao portal público e não revela a fila completa nem dados de outros pacientes

### Requirement: Consulta valida entrada e vinculação do atendimento
O serviço SHALL validar CPF matematicamente, exigir código não vazio e localizar exclusivamente o atendimento cuja identificação normalizada corresponde ao paciente titular informado.

#### Scenario: CPF válido e código correspondente
- **WHEN** CPF válido e código normalizado pertencem ao mesmo atendimento
- **THEN** o serviço retorna somente o resultado associado ao atendimento consultado

#### Scenario: CPF inválido
- **WHEN** CPF informado não possui onze dígitos válidos ou falha nos dígitos verificadores
- **THEN** o serviço retorna a mensagem genérica "Atendimento não encontrado para os dados informados." sem alterar dados

#### Scenario: Código vazio
- **WHEN** o código do atendimento está vazio ou contém somente espaços
- **THEN** o serviço retorna orientação segura para informar o código, sem consultar dados de terceiros

#### Scenario: CPF não corresponde ao código
- **WHEN** o código existe, mas o CPF informado pertence a outro paciente ou não corresponde ao atendimento
- **THEN** o serviço retorna exatamente a mensagem genérica "Atendimento não encontrado para os dados informados." sem distinguir código existente de CPF incompatível

### Requirement: Consulta aguardando informa posição privada atualizada
Quando o atendimento está `AGUARDANDO`, o resultado SHALL informar posição atual na fila, classificação de risco, critérios legais aplicáveis, tempo já aguardado e estimativa por posições à frente.

#### Scenario: Consultar atendimento aguardando
- **WHEN** o atendimento correspondente está `AGUARDANDO`
- **THEN** o resultado mostra posição ordinal, risco, critérios, minutos já aguardados e estimativa baseada em `posicoes_a_frente * 15` minutos

#### Scenario: Recalcular consulta em momento posterior
- **WHEN** a mesma consulta é feita em outro horário
- **THEN** posição, tempo aguardado e estimativa podem mudar dinamicamente sem modificar o registro do atendimento

#### Scenario: Resultado não lista outros pacientes
- **WHEN** o resultado é montado para o atendimento consultado
- **THEN** o objeto devolvido não contém nomes, CPFs ou códigos de pacientes diferentes do atendimento informado

### Requirement: Consulta orienta status fora da fila
O sistema SHALL retornar uma orientação específica e privada para atendimento `EM_ATENDIMENTO`, `CONCLUIDO` ou `CANCELADO`.

#### Scenario: Atendimento em andamento
- **WHEN** o atendimento correspondente está `EM_ATENDIMENTO`
- **THEN** o portal orienta que o atendimento está em andamento

#### Scenario: Atendimento concluído
- **WHEN** o atendimento correspondente está `CONCLUIDO`
- **THEN** o portal orienta que o atendimento foi concluído

#### Scenario: Atendimento cancelado
- **WHEN** o atendimento correspondente está `CANCELADO`
- **THEN** o portal orienta que o atendimento foi cancelado

### Requirement: Consulta é auditada sem vazar dados identificáveis
Toda consulta válida ou tentada SHALL ser registrada em auditoria com identificador interno permitido, sem CPF integral, código sensível completo desnecessário, credenciais ou tokens.

#### Scenario: Registrar consulta válida
- **WHEN** um atendimento é encontrado pela combinação válida
- **THEN** existe registro de auditoria da consulta ligada ao identificador interno permitido

#### Scenario: Registrar tentativa inválida ou incompatível
- **WHEN** CPF ou código é inválido, vazio ou não corresponde ao titular
- **THEN** o sistema registra categoria segura da tentativa sem repetir os dados fornecidos nem dados de terceiros

### Requirement: Recepção informa o código do atendimento
A recepção SHALL exibir o código identificador do atendimento ao abrir e nos cards da fila de espera.

#### Scenario: Abrir atendimento pela recepção
- **WHEN** recepção conclui uma abertura
- **THEN** o código do atendimento fica visível na confirmação e no card correspondente da fila

#### Scenario: Informar código ao paciente
- **WHEN** recepção consulta um atendimento ou card da fila
- **THEN** o código fica legível para ser repassado ao paciente

### Requirement: Interface pública tem formulário privado e responsivo
A página `/paciente` SHALL apresentar campos CPF e Código do Atendimento, botão Consultar Atendimento, botão Atualizar Situação e card exclusivo do atendimento consultado em alto contraste e layout responsivo.

#### Scenario: Usar portal em celular
- **WHEN** `/paciente` é exibida em viewport aproximado de 360 pixels
- **THEN** campos, botões e resultado permanecem utilizáveis sem sobreposição ou rolagem horizontal involuntária

#### Scenario: Usar portal em notebook
- **WHEN** `/paciente` é exibida em viewport de notebook
- **THEN** o formulário e o card são legíveis e organizados

#### Scenario: Atualizar situação consultada
- **WHEN** o paciente solicita Atualizar Situação após uma consulta válida
- **THEN** o card recalcula posição, tempo e estimativa sem perder o CPF/código já validados

### Requirement: Controles usam contraste explícito
Todos os `rx.input`, `rx.text_area` e `rx.select` do portal SHALL usar fundo branco `#FFFFFF`, texto `#111827`, placeholder `#4B5563` e borda `1px solid #6B7280`.

#### Scenario: Renderizar formulário público
- **WHEN** os campos de CPF, código ou atualizações futuras são apresentados
- **THEN** cada controle aplica explicitamente fundo, texto, placeholder e borda especificados
