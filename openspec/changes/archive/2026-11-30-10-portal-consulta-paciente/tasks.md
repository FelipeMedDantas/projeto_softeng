# Tasks

## 1. Domínio e consulta segura

- [x] 1.1 Definir formato normalizado do código do atendimento e preparar o repositório para buscar atendimento por código sem expor registros incompatíveis; validar pela suíte planejada `pytest tests/test_portal_consulta_paciente.py -k consulta`.
- [x] 1.2 Implementar `consultar_status_paciente` com CPF sanitizado, vínculo CPF-atendimento, estados, posição dinâmica, espera e estimativa aproximada; validar CPF, privacidade e estados em `pytest tests/test_portal_consulta_paciente.py`.
- [x] 1.3 Registrar consultas válidas e tentativas seguras em auditoria sem CPF integral, código completo desnecessário ou dados de terceiros; validar auditoria em `pytest tests/test_portal_consulta_paciente.py -k auditoria`.

## 2. Recepção e código visível

- [x] 2.1 Exibir o código do atendimento na confirmação de abertura e nos cards da fila da recepção; validar componentes em `pytest tests/test_portal_consulta_paciente.py -k recepcao`.

## 3. Rota e interface pública

- [x] 3.1 Ajustar guarda/middleware para permitir `/paciente` sem sessão de equipe, preservando a matriz das demais rotas; validar rota em `pytest tests/test_portal_consulta_paciente.py -k rota`.
- [x] 3.2 Criar `app/paginas/paciente.py` com formulário CPF/código, botões Consultar Atendimento/Atualizar Situação e card privado de resultado em alto contraste; validar interface em `pytest tests/test_portal_consulta_paciente.py -k interface`.
- [x] 3.3 Aplicar `background_color="#FFFFFF"`, `color="#111827"`, `_placeholder={"color":"#4B5563"}`, `border="1px solid #6B7280"` em todos os controles do portal e confirmar responsividade em 360 px e notebook; validar markup/CSS em `pytest tests/test_portal_consulta_paciente.py -k interface`.

## 4. Privacidade e integração

- [x] 4.1 Testar consulta de outro CPF, dados vazados e ausência de listagem da fila completa; validar privacidade em `pytest tests/test_portal_consulta_paciente.py -k privacidade`.
- [x] 4.2 Executar a suíte completa `pytest` e corrigir regressões relacionadas à Change 10.

## 5. Checklist e documentação

- [x] 5.1 Atualizar o README somente quando necessário com como consultar o portal e onde informar CPF/código; validar consistência documental no review da Change 10.
- [x] 5.2 Revisar e registrar os itens aplicáveis da checklist geral antes do arquivamento.

## Checklist geral - revisão da Change 10

- Funcionalidade: consulta privada por CPF/código, estados, posição, estimativa e auditoria cobertos por testes planejados/implementados.
- Segurança: `/paciente` pública para consulta, demais matrizes preservadas, erros genéricos e auditoria sem CPF/código completos.
- Interface: controles com alto contraste e campos responsivos em celular/notebook previstos e cobertos por testes de markup/interface.
- Qualidade: domínio/serviço puros, repositório sob RLock e suíte pytest aplicável.
- Documentação: README atualizado com acesso público e OpenSpec coeso com implementação planejada.
