# Revisão da Checklist de Arquivamento

Change: `05-sintomas-e-parametros`  
Data: 2026-11-29  
Resultado: revisão concluída para o escopo da change, com a premissa de produto indicada abaixo.

| Área da checklist | Resultado registrado | Evidência ou justificativa |
| --- | --- | --- |
| Funcionalidade e erros | Atendido | `pytest`: 144 testes passaram. Há cobertura de cadastro/edição/status, filtros por perfil, duplicidade, gravidade, parâmetros, restauração, auditoria, permissão e estados de erro/sucesso. O browser confirmou o fluxo admin ponta a ponta. |
| Regras de negócio, limites e reset | Atendido | Gravidade 1–10, nome normalizado, idades consistentes, `limite_alta > limite_media`, modos compatíveis, bônus, capacidade e limites de sessão/login são validados sem gravação parcial; restauração foi testada. |
| Dados fictícios e segredos | Atendido | Os testes usam entidades sintéticas; a validação de browser usou contas `.test` e sintoma fictício em memória. Os detalhes de auditoria excluem credenciais e tokens. |
| Permissão e segurança | Atendido | Serviços validam identidade/perfil no servidor; somente `admin` altera sintomas/parâmetros, recepção e médico consultam apenas sintomas ativos, e o acesso direto a `/admin` por recepção foi verificado como 403. |
| Estado compartilhado e concorrência | Atendido | Sintomas, parâmetros e auditoria usam operações do repositório central sob `RLock`; testes cobrem cadastros concorrentes e rollback quando a gravação de auditoria falha. `rx.State` contém somente valores serializáveis. |
| Interface responsiva e idioma | Atendido | `/admin` verificada em 360 px e 1280 px sem overflow; formulários usam fundo branco, texto escuro, borda/foco visíveis, e as mensagens estão em português sob `html_lang="pt-BR"`. |
| Qualidade | Atendido com aviso não bloqueante | `pytest`: 144 passaram; `reflex compile --dry`: sucesso. Há um aviso de depreciação do `Starlette TestClient`. |
| Premissas de produto | Atendido com ressalva | `exigir_motivo_rebaixamento=True` permanece uma escolha provisória documentada em proposal/design. A opção `media` foi preservada por compatibilidade com `base-projeto`, apesar da redação inicial listar apenas `maior` e `soma`. |
| Documentação e OpenSpec | Atendido | README documenta a gestão e defaults; 11/11 tarefas concluídas. A spec principal `sintomas-e-parametros` foi criada a partir dos 12 requisitos ADDED e passou em validação estrita. |
| Execução local | Atendido | Reflex iniciou com Python 3.11.15; o fluxo admin foi testado e o servidor temporário foi encerrado, deixando as portas 3000/8000 livres. |# Revisão da Checklist de Arquivamento

Change: `05-sintomas-e-parametros`  
Data: 2026-11-29  
Resultado: revisão concluída para o escopo da change, com a premissa indicada abaixo mantida para revisão de produto.

| Área da checklist | Resultado registrado | Evidência ou justificativa |
| --- | --- | --- |
| Funcionalidade e erros | Atendido | `pytest`: 144 testes passaram. Há cobertura de CRUD/status de sintomas, filtros ativos por perfil, duplicidade normalizada, gravidade, parâmetros, restauração, auditoria, permissão e fluxo admin. |
| Regras de negócio, limites e reset | Atendido | Validação de idade, gravidade, limites de faixa, bônus, capacidade e parâmetros de sessão/login; atualizações inválidas não são parcialmente gravadas e a restauração foi testada. `maior`, `soma` e `media` permanecem aceitos por compatibilidade com `base-projeto`. |
| Dados fictícios e segredos | Atendido | A validação visual usou somente contas `.test` e um sintoma fictício em memória; testes verificam auditoria sem senhas ou tokens. |
| Permissão e segurança | Atendido | Serviços exigem `admin` para mutações e para a listagem completa; recepção/médico veem somente ativos. `/admin` mantém guarda de rota e os serviços também validam perfil. Teste manual confirmou recepção redirecionada a `/403`. |
| Estado compartilhado e concorrência | Atendido | Sintomas, parâmetros e auditoria passam pelo repositório central protegido por `RLock`; criação concorrente de nomes equivalentes e rollback de falha de auditoria foram testados. |
| Interface responsiva e idioma | Atendido | Formulários usam branco `#FFFFFF`, texto `#111827`, bordas e foco visíveis. Browser verificado em 360 px e 1280 px sem overflow; idioma do app `pt-BR`, mensagens curtas em português. |
| Qualidade | Atendido com aviso não bloqueante | `pytest`: 144 passaram; `reflex compile --dry`: sucesso. Há um aviso de depreciação do `Starlette TestClient`. |
| Suposição de produto | Atendido com ressalva registrada | `exigir_motivo_rebaixamento=True` foi adotado provisoriamente e marcado na proposal/design para revisão. Não houve confirmação explícita do responsável. |
| Documentação e OpenSpec | Atendido após sync | README inclui acesso administrativo e defaults; artifacts completos, 11/11 tarefas marcadas. A nova spec principal será criada a partir do delta ADDED antes do archive. |
| Execução local | Atendido | Reflex iniciou para teste ponta a ponta; o fluxo admin foi validado e os processos de teste foram encerrados. Portas 3000/8000 livres. |