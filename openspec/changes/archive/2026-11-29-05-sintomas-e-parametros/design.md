# Design

## Context

Ver `proposal.md` para motivação e `specs/sintomas-e-parametros/spec.md` para o contrato observável. Hoje `Sintoma` contém somente id, nome e gravidade; o repositório oferece CRUD genérico sob `RLock`; os parâmetros são um dataclass imutável sem `exigir_motivo_rebaixamento`; e `/admin` é uma página inicial simples registrada por `app/app.py` com a guarda da capability `rotas-e-acesso-por-perfil`.

## Goals / Non-Goals

**Goals:**
- Concentrar validação, autorização e orquestração em serviços Python puros.
- Manter mutações, parâmetros e auditoria exclusivamente no repositório compartilhado em memória.
- Impedir condições de corrida na validação de nomes e garantir que uma mutação autorizada e sua auditoria sejam confirmadas juntas.
- Substituir a página administrativa inicial pelo fluxo de catálogo e parâmetros, reutilizando a guarda de `/admin`.

**Non-Goals:**
- Criar persistência externa, cadastro de pacientes, triagem, pontuação ou fila.
- Permitir que a interface seja fonte de identidade, permissão ou armazenamento compartilhado.
- Remover o modo `media`, que permanece parte do contrato de `base-projeto`.

## Decisions

### Modelo de sintoma com compatibilidade de seed

Estender `Sintoma` com `descricao` opcional e `ativo=True` por padrão, preservando a ordem/compatibilidade dos argumentos posicionais existentes. A rotina de seed continuará idempotente; após reiniciar o processo, sintomas já semeados serão criados com os novos defaults. A apresentação usa o nome original aparado, enquanto a chave de comparação remove espaços repetidos e aplica `casefold()`.

Alternativa considerada: apagar e recriar sintomas durante edição ou desativação. Foi rejeitada porque atendimentos futuros podem referenciar o identificador histórico do sintoma.

### Repositório como fronteira de consistência

Serviços chamam somente operações do repositório para listar, consultar e persistir sintomas, parâmetros e auditoria. Para cadastro/edição, o repositório valida a unicidade normalizada e grava o sintoma sob o mesmo `RLock`, evitando duplicatas em chamadas concorrentes. Métodos de mutação auditada guardam alteração e `RegistroAuditoria` na mesma seção crítica; em falha, não deixam metade da operação aplicada. Atualização de parâmetros reutiliza o padrão transacional de leitura-transformação-validação-gravação, estendido para incluir auditoria dos campos alterados.

Alternativa considerada: checar duplicidade e gravar em chamadas separadas dos serviços ou registrar auditoria depois da mutação. Foi rejeitada por permitir corrida entre checagem e escrita e por poder deixar alteração sem auditoria.

### Autorização no serviço

Cada operação de leitura recebe a identidade validada no servidor; a listagem completa exige `admin`, enquanto as consultas de recepção e médico retornam somente ativos. Toda escrita e restauração invoca a verificação de perfil já usada nos serviços, antes de qualquer mutação. A página `/admin` também continua registrada com o `on_load` da guarda existente, mas isso não substitui a checagem no serviço.

Alternativa considerada: confiar no menu ou na rota `/admin` como única proteção. Foi rejeitada porque os serviços podem ser chamados diretamente sem a interface.

### Auditoria explícita e sem segredos

Auditar cada mutação concluída com ator, ação, id do sintoma ou configuração e apenas campos/valores efetivamente alterados. Representar valores como texto nos detalhes de `RegistroAuditoria`; não incluir senha, hash de senha, cookie, token ou hash de sessão. Validação recusada não é registrada como mutação bem-sucedida; negações de perfil seguem o evento de acesso negado existente.

Alternativa considerada: armazenar uma cópia integral de credenciais ou parâmetros antes/depois. Foi rejeitada para limitar dados de auditoria ao necessário.

### Validação do domínio e compatibilidade de gravidade

Validar nome não vazio após aparar espaços; duplicidade ignora caixa e espaços repetidos. Gravidade aceita somente `int` de 1 a 10, rejeitando `bool`. Parâmetros são validados no domínio antes da gravação: idade idoso maior que idade criança não negativa, limite alto estritamente maior que limite médio (mínimo 1), intervalo positivo, teto não negativo, capacidade mínima 1 e limites de sessão/login positivos. Manter `maior`, `soma` e `media`, pois os três modos são contrato explícito de `base-projeto`; a redação da solicitação que mencionou somente `maior` e `soma` fica resolvida em favor da compatibilidade existente.

O novo `exigir_motivo_rebaixamento` terá default provisório `True`, escolha conservadora para que o sistema exija justificativa por padrão. Esse valor foi adotado porque não existe default anterior nem resposta do responsável; deve ser revisado junto com os artifacts antes da implementação.

Alternativa considerada: remover `media` ou usar `limite_alta >= limite_media`. Foi rejeitada para não contradizer `base-projeto` e para respeitar a restrição explícita de manter uma única delta spec nesta change.

### Interface administrativa

Implementar a tela em `app/paginas/admin.py`, substituindo o componente inicial atualmente associado a `/admin` e preservando seu `on_load` e layout protegido. Organizar Catálogo e Parâmetros como abas ou seções claramente nomeadas. `rx.State` conterá somente tipos serializáveis primitivos e valores de formulário; objetos de domínio são convertidos em campos antes de chegar à interface. Usar os componentes comuns de mensagem, contraste solicitado e controles fluidos em 360 px e notebook.

Alternativa considerada: colocar validação, acesso ao repositório e objetos `Sintoma`/`ParametrosPrioridade` diretamente no estado Reflex. Foi rejeitada para manter as camadas puras e evitar estado compartilhado fora do repositório.

## Risks / Trade-offs

- [Seed e snapshots em memória não persistem novos campos entre processos] → Manter defaults compatíveis no modelo/seed e validar reinicialização idempotente.
- [Regra de nome normalizado diverge entre consulta e gravação] → Compartilhar a mesma função canônica e testar nomes com caixa/espaços diferentes, inclusive em criação concorrente.
- [Auditoria pode vazar valor sensível] → Usar uma allowlist de campos auditáveis e testes que rejeitam credenciais/tokens nos registros.
- [Modo `media` e default boolean diferem da interpretação textual inicial] → Explicitar ambas as escolhas na proposta; pedir revisão/aprovação antes de aplicar código.
- [Layout administrativo pode ficar denso em celular] → Separar áreas em abas/seções e validar 360 px, foco, overflow e estados vazios/erro/sucesso.

## Migration Plan

Não há migração externa. Parar e reiniciar a aplicação descarta o estado volátil e carrega o seed com os novos defaults do modelo. Se a implementação precisar rollback, restaurar a página administrativa inicial e os módulos alterados; o repositório não contém dados persistidos a converter. Nenhuma dependência nova é prevista.