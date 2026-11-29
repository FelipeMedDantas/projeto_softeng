# Spec Delta

## Purpose

Define cadastro, consulta e atualização segura de pacientes fictícios, com CPF validado e dados demográficos e legais disponíveis às áreas autorizadas.

## ADDED Requirements

### CPF e dados demográficos

### Requirement: CPF é sanitizado, formatado e validado
O sistema SHALL aceitar CPF com ou sem pontuação, armazenar somente 11 dígitos e validar matematicamente os dois dígitos verificadores.

#### Scenario: Sanitizar e formatar CPF válido
- **WHEN** um usuário informa CPF válido com ou sem pontuação
- **THEN** o sistema armazena somente os 11 dígitos e apresenta a forma `XXX.XXX.XXX-XX`

#### Scenario: Recusar tamanho ou dígito verificador inválido
- **WHEN** o CPF tem menos ou mais de 11 dígitos ou falha na validação matemática
- **THEN** o sistema recusa o cadastro/edição com orientação curta em português e não grava dados

#### Scenario: Recusar sequência repetida
- **WHEN** todos os dígitos do CPF são iguais
- **THEN** o sistema recusa o CPF mesmo que a sequência tenha 11 posições

### Requirement: Identificação pessoal é validada
O sistema SHALL exigir nome não vazio após aparar espaços, data de nascimento não futura e CPF válido para cadastrar ou atualizar um paciente.

#### Scenario: Recusar nome vazio
- **WHEN** nome é vazio ou contém somente espaços
- **THEN** o sistema informa que o nome deve ser preenchido e preserva os dados anteriores

#### Scenario: Recusar nascimento futuro
- **WHEN** a data de nascimento é posterior à data de referência da operação
- **THEN** o sistema informa que a data é inválida e não grava o cadastro

### Requirement: Idade e classificações etárias usam data de referência
O sistema SHALL calcular a idade na data de referência informada e identificar idoso por `idade >= idade_idoso` e criança por `idade <= idade_crianca`.

#### Scenario: Calcular idade antes do aniversário
- **WHEN** a data de referência ocorre antes do aniversário do paciente no ano corrente
- **THEN** a idade calculada não inclui o aniversário ainda não ocorrido

#### Scenario: Classificar idoso e criança pelos parâmetros
- **WHEN** a idade calculada alcança `idade_idoso` ou é menor ou igual a `idade_crianca`
- **THEN** a classificação correspondente é apresentada sem usar limites fixos paralelos

### Requirement: Perfil do paciente conserva condições de prioridade
O cadastro SHALL conservar os estados booleanos `gestante`, `pcd` e `lactante_ou_colo` junto aos dados do paciente.

#### Scenario: Atualizar condições legais
- **WHEN** recepção ou administração cadastra/edita um paciente e altera condições legais
- **THEN** os três valores booleanos são persistidos e apresentados no registro consultado

### Cadastro, consulta e autorização

### Requirement: CPF é único no cadastro de pacientes
O sistema SHALL impedir CPF duplicado após sanitização, tanto no cadastro quanto na edição, sem alterar parcialmente o paciente existente.

#### Scenario: Recusar cadastro duplicado
- **WHEN** um CPF já pertence a outro paciente, mesmo se a nova entrada usar pontuação diferente
- **THEN** o sistema informa que o paciente já possui cadastro e não cria outro registro

#### Scenario: Preservar CPF original ao editar
- **WHEN** um paciente existente é editado
- **THEN** nome, data de nascimento, telefone e condições legais podem mudar, mas o CPF permanece igual e único

### Requirement: Consultas permitem busca por nome, CPF e identificador
O sistema SHALL permitir localizar pacientes por trecho do nome sem distinguir maiúsculas/minúsculas, por CPF com ou sem pontuação e por identificador do paciente.

#### Scenario: Buscar nome parcial
- **WHEN** uma consulta contém parte do nome em caixa diferente
- **THEN** são retornados os pacientes cujos nomes contêm o trecho sem distinção de caixa

#### Scenario: Buscar CPF formatado ou sem pontuação
- **WHEN** uma consulta contém CPF válido com ou sem máscara
- **THEN** a busca compara somente os dígitos e retorna o paciente correspondente

#### Scenario: Buscar identificador
- **WHEN** uma operação solicita paciente por seu identificador
- **THEN** retorna o paciente correspondente ou informa que não existe

### Requirement: Permissões de pacientes são verificadas no serviço
O sistema SHALL permitir que `recepcao` e `admin` cadastrem/editem pacientes, e que `medico` consulte; toda mutação recusada é impedida antes de alterar o repositório.

#### Scenario: Recepção e administração alteram pacientes
- **WHEN** uma identidade ativa de `recepcao` ou `admin` envia cadastro/edição válido
- **THEN** a mutação é aplicada pelo serviço autorizado

#### Scenario: Médico consulta sem alterar
- **WHEN** uma identidade ativa de `medico` consulta pacientes
- **THEN** a consulta é permitida, mas cadastro ou edição é recusado com `PermissionError`

### Requirement: Mutação de paciente é auditada sem expor CPF
O sistema SHALL registrar criação e edição de paciente com ator, ação e identificador interno, sem incluir CPF integral, credenciais ou tokens nos detalhes de auditoria.

#### Scenario: Auditar cadastro e edição
- **WHEN** uma mutação autorizada de paciente é concluída
- **THEN** a auditoria identifica a operação e o paciente, registra somente campos necessários e não contém CPF integral, senha ou token

#### Scenario: Não registrar mutação recusada como sucesso
- **WHEN** validação ou autorização recusa uma mutação
- **THEN** os dados permanecem inalterados e não há evento de sucesso para essa mutação

### Dados fictícios de demonstração

### Requirement: Seed conserva seis pacientes fictícios com casos de prioridade
O seed SHALL manter seis pacientes fictícios no total e incluir, entre eles, exemplos de idoso, gestante, criança e adulto sem prioridade legal, com CPFs matematicamente válidos e uso restrito a desenvolvimento local.

#### Scenario: Carregar pacientes de demonstração
- **WHEN** o repositório inicializa o seed
- **THEN** os seis pacientes fictícios ficam disponíveis com CPFs sanitizados e válidos e incluem os quatro casos de demonstração definidos

#### Scenario: Recarregar seed sem duplicar paciente
- **WHEN** o seed é carregado novamente
- **THEN** os pacientes existentes não são duplicados nem têm seus dados de demonstração substituídos indevidamente

### Interface de pacientes

### Requirement: Áreas autorizadas oferecem cadastro e consulta de pacientes
O sistema SHALL oferecer busca, formulário de cadastro/edição e lista de pacientes em `/recepcao` e uma área equivalente para administração em `/admin`, respeitando a matriz atual de rotas.

#### Scenario: Recepção abre gestão de pacientes
- **WHEN** uma sessão de `recepcao` acessa `/recepcao`
- **THEN** vê busca por nome/CPF, formulário de paciente e lista dos pacientes cadastrados

#### Scenario: Administração abre gestão de pacientes
- **WHEN** uma sessão de `admin` acessa `/admin`
- **THEN** encontra a área de pacientes sem receber permissão adicional para `/recepcao`

### Requirement: Lista apresenta dados e prioridades legíveis
A lista SHALL exibir nome, CPF formatado, idade calculada e selos de prioridade para idoso, gestante, PcD e criança quando aplicável.

#### Scenario: Exibir paciente com prioridades
- **WHEN** um paciente tem uma ou mais condições etárias/legais
- **THEN** cada condição correspondente é indicada sem alterar os valores armazenados

#### Scenario: Busca sem resultados
- **WHEN** nenhum paciente corresponde à busca
- **THEN** a interface informa claramente que nenhum paciente foi encontrado

### Requirement: Formulários de paciente usam alto contraste e layout responsivo
A interface SHALL usar inputs brancos `#FFFFFF`, texto `#111827`, bordas e foco visíveis, mensagens em português e `html_lang="pt-BR"`, permanecendo operável em viewport de aproximadamente 360 pixels e notebook.

#### Scenario: Usar cadastro em celular
- **WHEN** a área de pacientes é exibida em viewport de aproximadamente 360 pixels
- **THEN** busca, formulário, lista, ações e mensagens permanecem utilizáveis sem sobreposição ou rolagem horizontal involuntária

#### Scenario: Usar cadastro em notebook
- **WHEN** a área de pacientes é exibida em viewport de notebook
- **THEN** os campos, lista e selos permanecem legíveis e as ações ficam visíveis