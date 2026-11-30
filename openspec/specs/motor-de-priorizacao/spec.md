# Motor de Priorização Specification

## Purpose

Define cálculo determinístico de pontuação, classificação de risco e ordenação da fila a partir de sintomas, dados demográficos e parâmetros configuráveis.

## Requirements

### Requirement: Gravidade dos sintomas segue o modo configurado
O sistema SHALL calcular os pontos de sintomas pela maior gravidade, soma ou média aritmética dos sintomas selecionados, conforme o modo configurado.

#### Scenario: Usar a maior gravidade
- **WHEN** o modo é `maior` e os sintomas têm gravidades 3 e 8
- **THEN** os pontos de sintomas são 8

#### Scenario: Somar gravidades
- **WHEN** o modo é `soma` e os sintomas têm gravidades 3 e 8
- **THEN** os pontos de sintomas são 11

#### Scenario: Calcular média com arredondamento explícito
- **WHEN** o modo é `media` e as gravidades somam uma média de 2,5
- **THEN** os pontos de sintomas são arredondados para o inteiro mais próximo, com empate para cima, resultando em 3

#### Scenario: Lista de sintomas vazia
- **WHEN** nenhum sintoma foi selecionado
- **THEN** os pontos de sintomas são 0

### Requirement: Prioridade legal considera critérios configurados sem acumular pontos
O sistema SHALL identificar os critérios legais aplicáveis por idade configurada, gestação, PcD e condição de lactante ou criança de colo, e somar os pontos legais no máximo uma vez.

#### Scenario: Aplicar prioridade legal única
- **WHEN** um paciente atende a um ou mais critérios legais
- **THEN** o resultado registra cada critério aplicável e soma `prioridade_legal_pontos` somente uma vez

#### Scenario: Idade usa a data de referência
- **WHEN** a idade é calculada para prioridade de idoso ou criança
- **THEN** são usados `idade_idoso`, `idade_crianca` e a data de referência da operação

#### Scenario: Paciente sem prioridade legal
- **WHEN** nenhuma condição legal se aplica
- **THEN** os pontos legais são 0 e a lista de critérios fica vazia

### Requirement: Bônus de espera cresce em intervalos completos e respeita teto
O sistema SHALL calcular um ponto por intervalo completo de espera, limitado por `teto_bonus`.

#### Scenario: Aplicar intervalos completos
- **WHEN** a espera alcança um ou mais intervalos completos configurados
- **THEN** cada intervalo completo acrescenta um ponto de espera

#### Scenario: Limitar bônus ao teto
- **WHEN** o número de intervalos completos excede `teto_bonus`
- **THEN** os pontos de espera não excedem o teto configurado

#### Scenario: Relógio anterior à chegada ou intervalo inválido
- **WHEN** `agora` antecede a chegada ou `intervalo_bonus_min` é menor ou igual a zero
- **THEN** os pontos de espera são 0

### Requirement: Resultado detalha os componentes e limita a pontuação total
O sistema SHALL retornar pontos de sintomas, pontos de prioridade legal, pontos de espera, pontuação total, classificação de risco e critérios legais; a pontuação total SHALL permanecer entre 1 e 10.

#### Scenario: Limitar o total inferior e superior
- **WHEN** a soma dos componentes fica abaixo de 1 ou acima de 10
- **THEN** a pontuação total é limitada respectivamente a 1 ou 10, preservando os componentes calculados no detalhamento

#### Scenario: Classificar risco pelos limites configurados
- **WHEN** a pontuação total é comparada com `limite_alta` e `limite_media`
- **THEN** o risco é `ALTA` a partir do limite alto, `MEDIA` a partir do limite médio e `BAIXA` abaixo do limite médio

#### Scenario: Recalcular com relógio de referência
- **WHEN** a mesma entrada é avaliada com valores diferentes de `agora`
- **THEN** idade e bônus de espera são recalculados para cada referência, sem alterar paciente ou atendimento

### Requirement: Fila é reclassificada dinamicamente e ordenada por prioridade
O sistema SHALL recalcular cada pontuação no instante de referência e ordenar os atendimentos por pontuação total decrescente, maior gravidade individual decrescente, precedência legal e chegada mais antiga.

#### Scenario: Ordenar por pontuação e gravidade individual
- **WHEN** atendimentos têm pontuações diferentes ou pontuação igual com gravidades máximas diferentes
- **THEN** pontuação maior vem primeiro e, no empate, vem primeiro a maior gravidade individual

#### Scenario: Desempatar por precedência legal
- **WHEN** pontuação e maior gravidade individual empatam
- **THEN** a precedência é Idoso ou Gestante, PcD, Criança, Lactante/Colo e, por último, sem critério legal

#### Scenario: Desempatar por chegada
- **WHEN** pontuação, gravidade e precedência legal empatam
- **THEN** o atendimento que chegou primeiro vem antes

#### Scenario: Atualizar ordenação quando o tempo avança
- **WHEN** a fila é calculada novamente com um `agora` posterior
- **THEN** o bônus de espera e a ordem são recalculados sem exigir mutação da entrada
