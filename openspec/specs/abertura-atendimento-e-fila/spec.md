# Abertura de Atendimento e Fila Specification

## Purpose

Define a abertura segura de atendimentos pela recepção, a fila de espera ordenada dinamicamente e o cancelamento auditado com motivo.

## Requirements

### Requirement: Atendimento registra dados operacionais completos
O sistema SHALL representar um atendimento com paciente, sintomas, observações, status, horários de chegada/início/fim, usuário de abertura, pontuação total e classificação de risco.

#### Scenario: Criar atendimento aguardando
- **WHEN** recepção ou administração abre um atendimento válido
- **THEN** o atendimento fica com status `AGUARDANDO`, horário de chegada definido, usuário de abertura registrado e pontuação inicial persistida

#### Scenario: Preservar compatibilidade dos registros existentes
- **WHEN** código legado consulta ou cria um atendimento pelo campo `criado_em` e pelos dados posicionais atuais
- **THEN** o sistema continua reconhecendo a chegada pelo horário compatível sem exigir migração externa

### Requirement: Abertura exige identidade autorizada e dados válidos
O sistema SHALL permitir abertura somente por uma identidade ativa de `recepcao` ou `admin`, exigir paciente existente, pelo menos um sintoma ativo e impedir duplicidade ativa ou capacidade excedida.

#### Scenario: Recepção abre atendimento válido
- **WHEN** uma recepção ativa informa paciente existente e um ou mais sintomas ativos
- **THEN** o atendimento é criado somente se o paciente não tiver atendimento ativo e a fila tiver capacidade

#### Scenario: Administração abre atendimento válido
- **WHEN** uma administração ativa abre um atendimento válido
- **THEN** a abertura é autorizada com os mesmos limites aplicados à recepção

#### Scenario: Perfil sem permissão tenta abrir
- **WHEN** `medico` ou outro perfil tenta abrir atendimento
- **THEN** o sistema registra acesso negado e lança `PermissionError` antes de alterar dados

#### Scenario: Recusar sintoma vazio ou inativo
- **WHEN** a abertura não informa sintomas ou inclui sintoma inexistente ou inativo
- **THEN** o sistema recusa a abertura e não cria atendimento

#### Scenario: Recusar paciente já ativo
- **WHEN** o paciente já possui atendimento `AGUARDANDO` ou `EM_ATENDIMENTO`
- **THEN** o sistema recusa uma segunda abertura e mantém o atendimento anterior

#### Scenario: Recusar fila cheia
- **WHEN** o número de atendimentos ativos alcançou `capacidade_fila`
- **THEN** o sistema recusa a abertura com mensagem clara antes de adicionar registro

### Requirement: Abertura usa o motor de pontuação e é auditada
O sistema SHALL calcular a pontuação inicial e o risco pelo motor vigente no instante da abertura e registrar criação auditada com ator, operação e identificador interno.

#### Scenario: Calcular dados iniciais
- **WHEN** a abertura é concluída
- **THEN** o atendimento persiste a pontuação total e a classificação de risco calculadas para a chegada

#### Scenario: Auditar criação
- **WHEN** um atendimento é criado por identidade autorizada
- **THEN** existe auditoria de abertura sem CPF integral, senha ou token

#### Scenario: Falha não registra sucesso
- **WHEN** validação ou autorização falha
- **THEN** nenhum atendimento é criado e nenhuma auditoria de abertura bem-sucedida é registrada

### Requirement: Fila aguarda somente atendimentos em espera
A fila SHALL listar somente atendimentos `AGUARDANDO`, recalcular pontuação no instante informado e ordenar pelos critérios do motor de priorização.

#### Scenario: Recalcular posição ao avançar o tempo
- **WHEN** o mesmo conjunto aguardando é consultado em relógios posteriores
- **THEN** pontuação de espera e a posição podem mudar sem alterar a chegada persistida

#### Scenario: Exibir dados operacionais da fila
- **WHEN** um atendimento aguarda na fila
- **THEN** a listagem informa posição, paciente, sintomas, minutos de espera, pontuação detalhada e risco

### Requirement: Recepção pode cancelar atendimento em espera
O sistema SHALL permitir cancelamento por `recepcao` ou `admin` somente enquanto o atendimento está `AGUARDANDO`, exigir motivo não vazio e registrar auditoria.

#### Scenario: Cancelar com motivo válido
- **WHEN** recepção ou administração cancela um atendimento aguardando e informa motivo
- **THEN** o status muda para `CANCELADO`, o motivo fica registrado nos detalhes permitidos e a auditoria é criada

#### Scenario: Recusar cancelamento sem motivo
- **WHEN** o motivo está vazio ou contém somente espaços
- **THEN** o atendimento permanece inalterado e nenhuma auditoria de cancelamento bem-sucedido é criada

#### Scenario: Recusar cancelamento fora de espera
- **WHEN** o atendimento não está `AGUARDANDO`
- **THEN** o sistema recusa a mudança e preserva seu status atual

#### Scenario: Perfil sem permissão tenta cancelar
- **WHEN** `medico` ou outro perfil tenta cancelar
- **THEN** o sistema lança `PermissionError` e registra acesso negado

### Requirement: Seed demonstra uma fila inicial
O seed SHALL criar três atendimentos fictícios `AGUARDANDO` para pacientes existentes, com horários distintos e sintomas variados.

#### Scenario: Inicializar fila demonstrativa
- **WHEN** o repositório é inicializado pela primeira vez
- **THEN** três atendimentos aguardando ficam disponíveis sem duplicar pacientes ou sintomas existentes

#### Scenario: Recarregar seed sem duplicar atendimentos
- **WHEN** o seed é carregado novamente
- **THEN** os atendimentos demonstrativos existentes não são duplicados nem substituídos indevidamente

### Requirement: Recepção integra abertura e fila com alto contraste
A página `/recepcao` SHALL incluir seleção de paciente e sintomas ativos, observações opcionais, feedback em português e uma fila ordenada com posição, risco, pontuação, critérios, espera e ação de cancelamento por motivo.

#### Scenario: Abrir atendimento pela recepção
- **WHEN** recepção envia o formulário com dados válidos
- **THEN** a interface confirma a abertura e atualiza a fila exibida

#### Scenario: Informar falha da abertura
- **WHEN** validação, capacidade, duplicidade ou autorização impede a abertura
- **THEN** a interface informa o ajuste necessário sem fechar ou corromper o formulário

#### Scenario: Cancelar pela interface
- **WHEN** recepção informa motivo e confirma o cancelamento
- **THEN** a fila deixa de mostrar o atendimento cancelado e apresenta feedback claro

#### Scenario: Layout de recepção permanece responsivo
- **WHEN** a área é exibida em aproximadamente 360 pixels ou em notebook
- **THEN** controles, texto, selos e mensagens permanecem legíveis sem rolagem horizontal involuntária
