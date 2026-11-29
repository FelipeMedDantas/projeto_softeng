# Spec Delta

## Purpose

Define a gestão administrativa, autorizada e auditável do catálogo de sintomas e dos parâmetros que orientam a priorização do sistema.

## ADDED Requirements

### Catálogo de sintomas

### Requirement: Consultas do catálogo respeitam o perfil
O sistema SHALL permitir que `admin` consulte sintomas ativos e inativos, enquanto `recepcao` e `medico` consultam somente sintomas ativos.

#### Scenario: Administração consulta catálogo completo
- **WHEN** `admin` solicita a lista de sintomas
- **THEN** a resposta inclui sintomas ativos e inativos

#### Scenario: Recepção consulta sintomas para uso operacional
- **WHEN** `recepcao` solicita sintomas
- **THEN** a resposta inclui somente sintomas ativos

#### Scenario: Médico consulta sintomas para uso operacional
- **WHEN** `medico` solicita sintomas
- **THEN** a resposta inclui somente sintomas ativos

### Requirement: Sintoma exige nome único e gravidade válida
O sistema SHALL exigir nome não vazio e gravidade inteira de 1 a 10, e SHALL rejeitar nomes duplicados após remover espaços extras e ignorar maiúsculas e minúsculas.

#### Scenario: Normalizar nome para comparar duplicidade
- **WHEN** um cadastro ou edição usa um nome equivalente a outro após normalização de espaços e caixa
- **THEN** a alteração é recusada com mensagem clara em português e o catálogo não muda

#### Scenario: Recusar nome vazio
- **WHEN** um cadastro ou edição envia nome vazio ou composto apenas por espaços
- **THEN** a alteração é recusada com orientação para informar o nome

#### Scenario: Recusar gravidade fora do intervalo
- **WHEN** a gravidade não é inteira ou está abaixo de 1 ou acima de 10
- **THEN** a alteração é recusada e o catálogo permanece inalterado

### Requirement: Administração pode cadastrar e editar sintomas
O sistema SHALL permitir que somente uma identidade ativa com perfil `admin` cadastre ou edite `nome`, `gravidade` e `descricao` opcional de um sintoma.

#### Scenario: Cadastrar sintoma válido
- **WHEN** `admin` envia um nome único, uma gravidade válida e uma descrição opcional
- **THEN** o sintoma é criado ativo e fica disponível no catálogo

#### Scenario: Editar sintoma existente
- **WHEN** `admin` altera os campos de um sintoma existente com valores válidos
- **THEN** o mesmo registro é atualizado sem mudar seu identificador

#### Scenario: Perfil sem permissão tenta alterar sintoma
- **WHEN** `recepcao` ou `medico` tenta cadastrar ou editar um sintoma
- **THEN** o sistema lança `PermissionError` antes de alterar o catálogo

### Requirement: Sintomas podem ser desativados sem apagar histórico
O sistema SHALL permitir que somente `admin` altere o estado `ativo` de um sintoma, sem remover o registro nem referências históricas a ele.

#### Scenario: Desativar sintoma
- **WHEN** `admin` desativa um sintoma existente
- **THEN** o registro permanece armazenado, deixa de aparecer nas consultas de `recepcao` e `medico` e continua disponível na consulta administrativa

#### Scenario: Reativar sintoma
- **WHEN** `admin` reativa um sintoma existente
- **THEN** o registro volta a aparecer nas consultas de sintomas ativos

### Requirement: Alterações de sintomas são auditadas
O sistema SHALL registrar cada criação, edição ou mudança de estado de sintoma com ator, ação e identificador do registro, sem incluir credenciais ou tokens.

#### Scenario: Auditar alteração concluída
- **WHEN** uma mutação autorizada do catálogo é concluída
- **THEN** existe um registro de auditoria correspondente com os campos alterados e a operação realizada

#### Scenario: Não auditar mutação recusada como sucesso
- **WHEN** uma alteração é recusada por validação ou falta de permissão
- **THEN** nenhum registro de auditoria de alteração bem-sucedida é criado e os dados permanecem inalterados

### Parâmetros de priorização

### Requirement: Parâmetros configuráveis incluem regras de prioridade e autenticação
O sistema SHALL disponibilizar consulta e atualização dos parâmetros de priorização, da exigência de motivo de rebaixamento e dos limites existentes de sessão e login.

#### Scenario: Consultar parâmetros atuais
- **WHEN** a área administrativa solicita a configuração atual
- **THEN** recebe `modo_gravidade`, `idade_idoso`, `idade_crianca`, `prioridade_legal_pontos`, `intervalo_bonus_min`, `teto_bonus`, `limite_alta`, `limite_media`, `capacidade_fila`, `exigir_motivo_rebaixamento`, `tempo_sessao_min`, `max_tentativas_login`, `tempo_bloqueio_min` e `iteracoes_hash_senha`

#### Scenario: Manter modos de gravidade existentes
- **WHEN** `modo_gravidade` é configurado
- **THEN** são aceitos `maior`, `soma` e `media`, mantendo compatibilidade com a configuração especificada por `base-projeto`

### Requirement: Atualização de parâmetros valida limites e consistência
O sistema SHALL rejeitar atualizações não inteiras, fora dos limites ou inconsistentes sem aplicar parcialmente qualquer campo.

#### Scenario: Validar limites de prioridade
- **WHEN** `limite_media` é menor que 1, `limite_alta` é menor ou igual a `limite_media`, `idade_crianca` é negativa ou `idade_idoso` não é maior que `idade_crianca`
- **THEN** a atualização é recusada com mensagem clara em português e os valores anteriores permanecem

#### Scenario: Validar intervalo, teto e capacidade
- **WHEN** `intervalo_bonus_min` é menor ou igual a zero, `teto_bonus` é negativo ou `capacidade_fila` é menor que 1
- **THEN** a atualização é recusada com mensagem clara em português e os valores anteriores permanecem

#### Scenario: Validar parâmetros de sessão e login
- **WHEN** qualquer limite de sessão, tentativas, bloqueio ou custo de hash é menor ou igual a zero
- **THEN** a atualização é recusada e os valores anteriores permanecem

#### Scenario: Recusar modo de gravidade desconhecido
- **WHEN** `modo_gravidade` não corresponde a `maior`, `soma` ou `media`
- **THEN** a atualização é recusada com mensagem clara em português

### Requirement: Alterar ou restaurar parâmetros exige administração
O sistema SHALL permitir que somente uma identidade ativa com perfil `admin` altere ou restaure os parâmetros, registrando os valores efetivamente alterados em auditoria.

#### Scenario: Administração atualiza parâmetros
- **WHEN** `admin` salva uma atualização válida
- **THEN** os parâmetros são atualizados integralmente e a auditoria identifica ator, campos e valores alterados

#### Scenario: Perfil sem permissão tenta alterar parâmetros
- **WHEN** `recepcao` ou `medico` tenta alterar ou restaurar os parâmetros
- **THEN** o sistema lança `PermissionError`, não altera valores e não registra a tentativa como alteração bem-sucedida

### Requirement: Restaurar parâmetros aplica os padrões documentados
O sistema SHALL permitir que `admin` restaure todos os parâmetros de priorização, sessão e login a um conjunto único de valores padrão.

#### Scenario: Restaurar configuração administrativa
- **WHEN** `admin` solicita restauração dos padrões
- **THEN** todos os campos retornam aos padrões documentados, incluindo `exigir_motivo_rebaixamento=true`, e a operação é auditada

### Interface administrativa

### Requirement: Administração apresenta gestão do catálogo de sintomas
A página `/admin` SHALL oferecer formulário para criar e editar sintomas e uma lista com nome, gravidade, descrição, estado e ações administrativas.

#### Scenario: Apresentar catálogo para administração
- **WHEN** `admin` abre a área do catálogo em `/admin`
- **THEN** pode informar nome, gravidade de 1 a 10 e descrição opcional, e vê todos os sintomas com estado `Ativo` ou `Inativo` e controles de edição e ativação/desativação

#### Scenario: Informar resultado da mutação do catálogo
- **WHEN** um cadastro, edição ou mudança de estado termina ou falha por validação
- **THEN** a interface apresenta mensagem curta em português indicando sucesso ou o ajuste necessário

### Requirement: Administração apresenta gestão de parâmetros
A página `/admin` SHALL exibir os valores atuais dos parâmetros e oferecer as ações `Salvar parâmetros` e `Restaurar padrões`.

#### Scenario: Carregar valores atuais
- **WHEN** `admin` abre a área de parâmetros
- **THEN** cada campo é preenchido com o valor persistido atual

#### Scenario: Salvar parâmetros
- **WHEN** `admin` salva parâmetros válidos ou inválidos
- **THEN** a interface apresenta alerta curto em português de sucesso ou de validação, sem ocultar os valores anteriores em caso de falha

#### Scenario: Restaurar padrões
- **WHEN** `admin` aciona `Restaurar padrões`
- **THEN** a configuração padrão é aplicada e a interface atualiza os campos e apresenta confirmação

### Requirement: Formulários administrativos mantêm contraste e responsividade
A interface administrativa SHALL usar inputs brancos `#FFFFFF`, texto `#111827`, bordas visíveis, mensagens em português e `html_lang="pt-BR"`, permanecendo operável em viewport de aproximadamente 360 pixels e notebook.

#### Scenario: Usar formulários em celular
- **WHEN** `/admin` é exibida em viewport de aproximadamente 360 pixels
- **THEN** formulários, listas, estados e ações permanecem visíveis e operáveis sem sobreposição ou rolagem horizontal involuntária

#### Scenario: Usar formulários em notebook
- **WHEN** `/admin` é exibida em viewport de notebook
- **THEN** as duas áreas administrativas permanecem legíveis, organizadas e com foco visível nos controles