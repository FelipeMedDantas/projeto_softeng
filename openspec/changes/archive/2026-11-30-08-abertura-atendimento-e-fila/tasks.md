# Tasks

## 1. Modelo e repositório

- [x] 1.1 Atualizar `Atendimento` com status, horários, observações, usuário de abertura e dados de pontuação preservando compatibilidade posicional; validar modelo em `pytest tests/test_atendimentos_e_fila.py -k dominio`.
- [x] 1.2 Adicionar operações específicas de atendimento sob `RLock`, incluindo criação, consulta, fila, cancelamento e auditoria transacional; validar reposição, duplicidade e rollback em `pytest tests/test_atendimentos_e_fila.py -k repositorio`.

## 2. Serviço de atendimento e fila

- [x] 2.1 Implementar `abrir_atendimento` com autorização, paciente/sintomas ativos, duplicidade, capacidade e pontuação inicial auditada; validar abertura e bloqueios em `pytest tests/test_atendimentos_e_fila.py -k abertura`.
- [x] 2.2 Implementar `listar_fila_ordenada` com status `AGUARDANDO`, recálculo dinâmico, posição, minutos de espera e dados detalhados; validar ordenação temporal em `pytest tests/test_atendimentos_e_fila.py -k fila`.
- [x] 2.3 Implementar `cancelar_atendimento` com motivo obrigatório, status permitido e auditoria; validar motivo, perfil e estados em `pytest tests/test_atendimentos_e_fila.py -k cancelamento`.

## 3. Seed e interface de recepção

- [x] 3.1 Adicionar três atendimentos aguardando ao seed, com pacientes, horários e sintomas variados, sem duplicar em recarga; validar seed em `pytest tests/test_atendimentos_e_fila.py -k seed`.
- [x] 3.2 Integrar formulário de abertura e fila/cancelamento à recepção em alto contraste e layout responsivo; validar estado, componentes e handlers em `pytest tests/test_atendimentos_e_fila.py -k interface`.

## 4. Integração

- [x] 4.1 Executar `pytest` completo e corrigir regressões relacionadas à Change 08.
