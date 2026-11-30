# Tasks

## 1. Cálculo de domínio

- [x] 1.1 Definir resultados tipados e compatibilidade de nome para `ParametrosPrioridade`; implementar cálculo puro de gravidade em `maior`, `soma` e `media`, prioridade legal única, limite total `[1, 10]` e classificação configurada; cobrir modos, limites e critérios em `pytest tests/test_motor_de_priorizacao.py -k pontuacao`.
- [x] 1.2 Implementar cálculo de espera com relógio injetável, intervalos completos, teto, chegada futura e consistência de fuso; cobrir progressão, teto, intervalo inválido e relógio misto em `pytest tests/test_motor_de_priorizacao.py -k espera`.

## 2. Ordenação da fila

- [x] 2.1 Definir entradas/saídas tipadas não mutáveis e implementar recálculo/ordenação por pontuação, gravidade individual, precedência legal e chegada; testar desempates e estabilidade em `pytest tests/test_motor_de_priorizacao.py -k fila`.
- [x] 2.2 Cobrir recálculo dinâmico quando `agora` avança, incluindo mudança de pontuação e ordem, em `pytest tests/test_motor_de_priorizacao.py -k dinamico`.

## 3. Serviço e documentação

- [x] 3.1 Implementar serviço fino que lê parâmetros atuais do repositório, aceita parâmetros/relógio injetáveis e delega ao domínio; validar serviço e domínio sem Reflex em `pytest tests/test_motor_de_priorizacao.py -k servico`.
- [x] 3.2 Delegar a classificação visual existente ao classificador puro e atualizar `docs/suposicoes.md` com arredondamento, limite e precedência decididos; validar classificações existentes com `pytest tests/test_base_projeto.py -k faixa`.

## 4. Integração

- [x] 4.1 Executar a suíte completa com `pytest` e corrigir regressões relacionadas à Change 07.