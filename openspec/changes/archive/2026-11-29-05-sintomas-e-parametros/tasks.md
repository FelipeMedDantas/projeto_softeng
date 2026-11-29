# Tasks

## 1. Domínio e validação de parâmetros

- [x] 1.1 Estender `Sintoma` com descrição opcional e estado ativo padrão, e adicionar `exigir_motivo_rebaixamento=True` aos parâmetros preservando os construtores existentes; cobrir defaults, compatibilidade do seed e imports do domínio em `tests/test_sintomas_e_parametros.py -k modelo`.
- [x] 1.2 Validar gravidade inteira de 1 a 10, nome normalizado, idades consistentes, `limite_alta > limite_media`, modos compatíveis (`maior`, `soma`, `media`) e limites positivos; testar rejeições sem alteração parcial em `tests/test_sintomas_e_parametros.py -k validacao`.

## 2. Repositório e auditoria

- [x] 2.1 Implementar operações sob `RLock` para listar todos/ativos, criar, editar e alterar estado de sintomas; tornar checagem de nome normalizado e gravação atômicas e não oferecer remoção física; testar duplicidade, limites, histórico e gravações concorrentes.
- [x] 2.2 Implementar persistência atômica de mutação mais `RegistroAuditoria` para sintomas e parâmetros, com allowlist de detalhes alterados sem credenciais/tokens; testar auditoria de criação, edição, status, atualização/reset e preservação de dados quando uma operação falha.

## 3. Serviços de aplicação

- [x] 3.1 Implementar o serviço de sintomas para consulta administrativa completa, consulta operacional somente ativa e mutações exclusivas de `admin`; testar perfis `admin`, `recepcao` e `medico`, mensagens, normalização e eventos de auditoria em `tests/test_sintomas_e_parametros.py -k sintomas`.
- [x] 3.2 Implementar leitura, atualização validada e restauração dos parâmetros, exigindo `admin` para mutar e auditando valores efetivamente alterados; testar modos, limites, `exigir_motivo_rebaixamento`, limites de sessão/login, rejeição de não-admin e restauração em `tests/test_sintomas_e_parametros.py -k parametros`.

## 4. Página administrativa

- [x] 4.1 Criar `app/paginas/admin.py` com as áreas Catálogo de Sintomas e Parâmetros de Priorização e substituir a página placeholder registrada em `/admin`, preservando `on_load` e a guarda da rota; testar que só `admin` alcança a página e que as duas áreas são registradas.
- [x] 4.2 Conectar formulários, tabela, ações de editar/ativar/desativar/salvar/restaurar e mensagens a serviços; manter estado Reflex em tipos serializáveis primitivos e validar com `pytest tests/test_sintomas_e_parametros.py -k interface` e `reflex compile --dry`.
- [x] 4.3 Aplicar contraste `#FFFFFF`/`#111827`, bordas e foco visíveis, idioma `pt-BR` e layout responsivo; documentar a gestão e os defaults adotados no README e verificar em viewport de aproximadamente 360 px e notebook.

## 5. Integração

- [x] 5.1 Executar `python -m pytest` e validar todos os fluxos de catálogo, parâmetros, autorização, auditoria, defaults e erros junto das suítes existentes; corrigir somente regressões relacionadas à Change 05.
- [x] 5.2 Iniciar Reflex com o comando documentado e verificar o fluxo admin ponta a ponta, incluindo cadastro/edição/status de sintomas, salvar/restaurar parâmetros e ausência de acesso para outros perfis; encerrar o servidor de teste e confirmar que as portas foram liberadas.