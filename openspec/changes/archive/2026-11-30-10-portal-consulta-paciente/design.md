# Design

## Context

Ver proposal.md e `specs/portal-consulta-paciente/spec.md` para motivação e contrato. A aplicação já possui validação de CPF, modelos e repositório de atendimentos, motor de priorização e fila dinâmica. A rota `/paciente` existe na matriz, mas a política atual exige perfil `paciente` e sessão de equipe, enquanto esta change exige acesso público ao portal.

## Goals / Non-Goals

**Goals:**
- Permitir consulta pública por CPF e código sem autenticação de funcionário.
- Retornar somente dados do atendimento correspondido e uma mensagem genérica em caso de incompatibilidade.
- Reutilizar repositório RLock, validação de CPF e motor de fila já implementados.
- Exibir o código na recepção e um formulário público responsivo de alto contraste.

**Non-Goals:**
- Não autenticar pacientes nem criar perfil/sessão por CPF.
- Não listar outros atendimentos ou posições de terceiros no resultado público.
- Não implementar consulta por número público isolado, relatórios gerenciais ou consulta pública em CPF sem código.
- Não alterar pontuação ou estados por meio do portal público.

## Decisions

### Consulta como operação de aplicação

Adicionar `consultar_status_paciente` em `app/servicos/atendimentos.py`. A função normaliza CPF sanitizado e código do atendimento sem distinguir caixa ou pontuação no código; busca primeiro pelo código e, em seguida, valida CPF contra `paciente.cpf`. Uma falha segura sempre devolve a mesma mensagem em português.

Alternativa considerada: procurar pelo CPF primeiro e reduzir a superfície de dados. Rejeitada porque o código é a chave primária da consulta e permite evitar retornar pacientes ou atendimentos incompatíveis.

### Sem vazamento por diferenças de erro

CPF inválido, código vazio, código inexistente e incompatibilidade serão tratados como resultados seguros equivalentes, com exceção técnica clara apenas para campos vazios? Para respeitar a privacidade, o serviço usará uma única mensagem externa genérica para todos os casos de correspondência inexistente. Entradas vazias também podem informar “informe os dados”, mas não podem revelar que o código existe.

Alternativa considerada: mensagens separadas para “CPF inválido” e “não encontrado”. Rejeitada porque confirma dados sobre terceiros por diferença de resposta.

### Resultado aguardando derivado da fila

Para `AGUARDANDO`, resolver o atendimento e seu paciente/sintomas, calcular todos os itens da fila pelo motor existente e localizar o item consultado. A posição será o índice 1-based na fila. Estimativa será `posicoes_a_frente * 15`, com zero à frente exibindo estimativa imediata ou zero minutos. Tempo aguardado será calculado a partir de `data_hora_chegada` e `agora`, sem persistir a posição.

Alternativa considerada: persistir posição/estimativa no atendimento. Rejeitada por tornar dados derivados obsoletos entre consultas.

### Auditoria privada

Registrar uma ação técnica como consulta pública com identificador interno permitido do atendimento. Os detalhes não conterão CPF integral, código completo desnecessário, nome do paciente, sintomas, credenciais ou tokens. Incompatibilidades podem registrar apenas uma categoria genérica, sem vazar o dado fornecido.

Alternativa considerada: auditar CPF ou código completo. Rejeitada por contrariar privacidade e o padrão já adotado para dados sensíveis.

### Guardas de rota

A política de páginas deverá incluir `/paciente` como rota pública no middleware de acesso, mas a matriz de perfis continuará podendo distinguir seu uso por sessão: o portal público não concede sessão nem perfil. `/paciente` permanecerá registrado na página, enquanto `/login` continua para rotas de equipe.

Alternativa considerada: criar autenticação por CPF. Rejeitada porque a mudança pede acesso direto e não identifica sessão pública como usuário autenticado.

### Interface de alta contraste

O estado Reflex terá somente strings/listas/dicionários primitivos. A página criará campos CPF, código e controles com fundo branco, texto escuro, placeholder escuro e borda definida. O card mostrará posição, risco, espera, estimativa e orientação; não iterará sobre toda a fila.

Alternativa considerada: reutilizar o layout de perfil autenticado. Rejeitada porque o layout padrão pode exigir sessão; a página pública terá navegação mínima ou neutra.

## Risks / Trade-offs

- [Código previsível ou compartilhado] → Código normalizado deve ser tratado como credencial temporária mínima e combinar com CPF; não aceitar CPF apenas para consulta.
- [Erro de privacidade por conteúdo detalhado] → Resposta externa limitada ao próprio atendimento e mensagem genérica em incompatibilidade.
- [Estimativa não protocolar] → Exibir como estimativa aproximada baseada em 15 minutos por posição, não como tempo clínico garantido.
- [Fila dinâmica muda entre consultas] → Recalcular no mesmo instante da consulta e documentar o caráter aproximado.

## Migration Plan

Não há migração de dados ou banco externo. Códigos já existentes serão normalizados; se não houver campo específico, o identificador interno do atendimento será usado como código até a implementação definir explicitamente um alias. Rollback remove a rota pública e o serviço, mantendo atendimentos e cadastro existentes intactos.

## Open Questions

Nenhuma questão material precisa bloquear o planejamento; o formato do código será definido pela implementação como uma representação normalizada do identificador interno, sem algoritmo clínico externo.
