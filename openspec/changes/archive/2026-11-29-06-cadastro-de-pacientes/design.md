# Design

## Context

Ver proposal.md para motivação e `specs/cadastro-de-pacientes/spec.md` para o contrato observável. Hoje `Paciente` possui id, nome, CPF, número, data de nascimento e `gestante`; o repositório armazena seis pacientes seedados com CPFs sintéticos; não há utilitário de CPF ou serviço de pacientes. `/recepcao` é exclusiva da recepção e `/admin` é exclusiva de admin segundo a matriz central. O estado compartilhado é volátil e protegido pelo lock do repositório.

## Goals / Non-Goals

**Goals:**
- Adicionar validação pura para CPF, nome, data de nascimento, idade e condições legais.
- Garantir unicidade concorrente de CPF, operações auditadas e buscas no repositório central.
- Fazer a camada de serviço validar identidade/perfil antes de consultar ou mutar pacientes.
- Disponibilizar a mesma área reutilizável de pacientes na recepção e administração sem mudar a matriz atual de rotas.

**Non-Goals:**
- Alterar as permissões de `/recepcao` ou permitir que admin acesse essa rota.
- Aumentar o total de seis pacientes do seed, integrar consulta externa de CPFs ou persistir dados entre reinícios.
- Implementar identificação/login de paciente, pontuação, triagem ou fila de atendimentos.

## Decisions

### CPF normalizado e validado em domínio

Criar funções puras para aceitar somente dígitos, espaços e pontuação usual de CPF, rejeitar outros caracteres, remover a máscara para armazenamento e validar os dois dígitos verificadores. Rejeitar tamanho diferente de onze, dígitos verificadores incorretos e sequências repetidas. Formatação aplica a máscara apenas na interface/saída; comparação e busca usam os onze dígitos normalizados.

Alternativa considerada: comparar strings de entrada com máscara ou aceitar qualquer caractere e filtrar todos os não dígitos. Foi rejeitada porque gera duplicatas por formatação e pode transformar entrada malformada em CPF aparentemente válido.

### Idade com referência explícita

Disponibilizar cálculo de idade que recebe `data_referencia`; quando omitida, usar a data local atual. A idade é a diferença dos anos menos um quando o aniversário ainda não ocorreu na data de referência. Classificações de idoso/criança recebem os limites configurados, sem copiar 60/12 para o serviço ou componente. Para nascimento em 29 de fevereiro num ano não bissexto, considerar o aniversário em 1.º de março, seguindo a comparação de mês/dia do calendário.

Alternativa considerada: depender de `date.today()` em todos os caminhos. Foi rejeitada por tornar testes de fronteira não determinísticos.

### Modelo compatível com pacientes existentes

Acrescentar telefone e os booleanos `pcd` e `lactante_ou_colo` como campos opcionais/defaulted, preservando a ordem dos campos posicionais atuais (`id`, `nome`, `cpf`, `numero_paciente`, `data_nascimento`, `gestante`). CPF fica sempre sanitizado no modelo/serviço. Para novos cadastros, gerar id e `numero_paciente` internamente, pois o formulário não pede esses campos; edição não altera CPF nem número.

Alternativa considerada: tornar os novos campos obrigatórios e mudar a assinatura posicional existente. Foi rejeitada por quebrar consumidores e o seed da Change 01.

### Repositório como fronteira de unicidade e auditoria

Adicionar consultas por id/CPF/nome e operações específicas de pacientes em `RepositorioMemoria`. A busca por CPF compara números sanitizados; a busca por nome é parcial e sem distinção de caixa. Checagem de unicidade do CPF, criação/edição e registro `RegistroAuditoria` ocorrem sob o mesmo `RLock`. Não remover pacientes fisicamente. Auditoria guarda id interno, ação e campos alterados, mas não CPF completo, credenciais ou tokens.

Alternativa considerada: filtrar `listar("pacientes")` e validar CPF em chamadas separadas no serviço. Foi rejeitada porque deixa o resultado exposto a corrida entre a verificação de duplicidade e a gravação.

### Serviço valida perfil e usa identidade obtida no servidor

O evento Reflex resolve a identidade ativa por meio da sessão validada no backend e passa o `Usuario` ao serviço; não aceita perfil ou id do ator fornecido em campos do formulário. `recepcao` e `admin` podem consultar/cadastrar/editar, `medico` apenas consultar. Toda tentativa não autorizada usa o mecanismo existente de negação auditada antes de qualquer mutação.

Alternativa considerada: confiar no estado visual ou na guarda de rota como autorização suficiente. Foi rejeitada porque serviços podem ser chamados fora da navegação.

### UI reutilizada sem ampliar a matriz de rotas

Implementar um componente de gestão de pacientes compartilhado entre a página de recepção e `/admin`. `/recepcao` continua exclusiva de `recepcao`; admin acessa a mesma área por `/admin`. A página `/recepcao` preserva o handler de sessão existente, `/admin` preserva sua guarda admin. O estado Reflex contém apenas strings, booleanos e listas/dicionários primitivos; serviços fazem persistência e autorização.

Alternativa considerada: acrescentar admin à permissão de `/recepcao`. Foi rejeitada nesta change porque contradiz `rotas-e-acesso-por-perfil` e exigiria uma segunda delta spec, enquanto o pedido limita o change a um único arquivo de especificação.

### Seed compatível com o contrato-base e CPF fictício local

Manter seis pacientes totais do seed para preservar `base-projeto`; ajustar quatro dos seis exemplos para cobrir idoso, gestante, criança e adulto sem prioridade legal, mantendo todos fictícios e com CPF matematicamente válido. O projeto não consulta base oficial para provar que um CPF nunca foi atribuído, portanto esses dados continuam restritos a desenvolvimento local, conforme docs/suposicoes.md.

Alternativa considerada: adicionar quatro pacientes além dos seis existentes. Foi rejeitada porque mudaria o requisito explícito de `base-projeto` e exigiria uma segunda delta spec fora do limite desta change.

## Risks / Trade-offs

- [CPF matematicamente válido pode ter sido atribuído] → Usar somente fixtures sintéticos em desenvolvimento local e não distribuir como dados de demonstração compartilhados sem confirmação.
- [Datas de aniversário em fronteira podem divergir de uma política legal futura] → Receber data de referência explícita e documentar o tratamento de 29 de fevereiro.
- [CPF duplicado em requisições simultâneas] → Fazer normalização, checagem e gravação sob o mesmo `RLock`.
- [Admin espera usar `/recepcao`] → Mostrar a área de pacientes em `/admin`, preservando a matriz de menor privilégio atual.
- [Estado de memória desaparece no restart] → Documentar que o cadastro é volátil; não sugerir que os dados estão persistidos.

## Migration Plan

Não há migração externa. Em reinício do processo, o seed idempotente repovoa seis pacientes com os novos campos defaulted. Para rollback, reiniciar com o modelo/seed anterior restaura o conjunto original; não existe banco externo a converter. Nenhuma dependência nova é prevista.