# Tasks

## 1. Domínio e validação de CPF

- [x] 1.1 Implementar sanitização/formatação e validação matemática dos dígitos do CPF, rejeitando caracteres, tamanho inválido e sequências repetidas; testar formato com/sem máscara e casos inválidos em `tests/test_cadastro_pacientes.py -k cpf`.
- [x] 1.2 Atualizar `Paciente` com telefone e flags `pcd`/`lactante_ou_colo` defaulted, validando nome, nascimento e idade por data de referência; cobrir aniversário, futuro, idoso/criança e compatibilidade posicional com `pytest tests/test_cadastro_pacientes.py -k idade`.

## 2. Repositório e persistência em memória

- [x] 2.1 Adicionar operações atômicas sob `RLock` para criar/editar/buscar paciente por id, CPF e nome, garantindo unicidade do CPF sanitizado e preservando CPF/número em edição; testar duplicidade e atualizações concorrentes em `tests/test_cadastro_pacientes.py -k repositorio`.
- [x] 2.2 Adicionar gravação de auditoria de cadastro/edição no mesmo lock, com ator, ação e campos permitidos sem CPF integral/credenciais/tokens; testar auditoria e ausência de mutação quando falha.

## 3. Serviço de pacientes

- [x] 3.1 Implementar `cadastrar_paciente` e `atualizar_paciente` com validação, identidade obtida no servidor, permissão para `recepcao`/`admin`, CPF imutável na edição e erros claros; testar duplicidade, perfil e auditoria com `pytest tests/test_cadastro_pacientes.py -k servico`.
- [x] 3.2 Implementar busca parcial por nome sem distinção de caixa, busca por CPF com/sem pontuação e consultas por id/CPF; validar permissões de consulta e testar todos os caminhos com `pytest tests/test_cadastro_pacientes.py -k busca`.

## 4. Seed de demonstração

- [x] 4.1 Manter seis pacientes no total e ajustar quatro fixtures para idoso, gestante, criança e adulto sem prioridade, todos fictícios e com CPF validado; testar perfis, CPFs e idempotência com `pytest tests/test_cadastro_pacientes.py -k seed`.

## 5. Interfaces de recepção e administração

- [x] 5.1 Criar componente reutilizável de gestão e página `app/paginas/recepcao.py`; incorporar a mesma área em `/admin`, mantendo `/recepcao` exclusiva da recepção e as guardas existentes; testar registro de rotas e handlers de `on_load`.
- [x] 5.2 Implementar busca, formulário de cadastro/edição e lista com CPF formatado, idade, selos de prioridade, estado vazio e mensagens; manter estado Reflex em tipos primitivos e testar componentes/eventos em `pytest tests/test_cadastro_pacientes.py -k interface`.
- [x] 5.3 Aplicar contraste `#FFFFFF`/`#111827`, bordas e foco visíveis, `html_lang="pt-BR"` e documentar os fluxos/defaults no README; validar compilação com `reflex compile --dry` e uso em viewport de 360 px e notebook.

## 6. Integração

- [x] 6.1 Executar `python -m pytest` completo e corrigir regressões relacionadas à Change 06; confirmar CPF, seed, busca, permissões e auditoria junto às suítes existentes.
- [x] 6.2 Iniciar Reflex, validar cadastro/edição/busca e acesso por recepção/admin/médico no navegador; encerrar o servidor de teste e confirmar que as portas foram liberadas.