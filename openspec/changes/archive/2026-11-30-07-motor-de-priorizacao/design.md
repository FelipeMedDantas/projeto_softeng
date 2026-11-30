# Design

## Context

Ver proposal.md e `specs/motor-de-priorizacao/spec.md` para motivação e contrato. `Atendimento` guarda `paciente_id`, `sintomas_ids`, `criado_em` e uma pontuação opcional; `Paciente` e `Sintoma` são modelos de domínio puros. Os parâmetros vigentes já existem como `ParametrosPrioridade`, incluindo os modos `maior`, `soma` e `media`, os limites etários, o bônus e os limites de risco.

## Goals / Non-Goals

**Goals:**
- Implementar cálculo e ordenação determinísticos no domínio, com relógio e parâmetros injetáveis para testes.
- Oferecer serviço fino que leia parâmetros atuais sem deslocar regras de negócio para a camada de aplicação.
- Manter os modelos existentes e não gravar pontuações recalculadas de volta nos atendimentos.

**Non-Goals:**
- Filtrar status da fila, consultar entidades no repositório ou decidir quais atendimentos entram na fila.
- Persistir resultados, alterar interface, autorizar perfis ou produzir recomendação clínica.

## Decisions

### Entrada e saída tipadas da fila

Usar um valor de entrada imutável que reúna um `Atendimento`, seu `Paciente` e seus sintomas já resolvidos. A saída da ordenação contém essa entrada e seu resultado detalhado. A separação evita consultas ou dependências do repositório no domínio, mantém a função não mutável e torna o paciente/sintomas necessários ao cálculo explícitos.

Alternativa considerada: alterar `Atendimento` para carregar objetos relacionados ou recalcular sua propriedade `pontuacao`. Rejeitada para preservar o modelo e evitar estado derivado obsoleto.

### Pontuação e arredondamento

Somar gravidades em `soma`, selecionar o máximo em `maior` e usar média aritmética em `media`, arredondando valores positivos para o inteiro mais próximo com empate para cima. Manter cada componente detalhado sem truncamento e limitar somente o total agregado a `[1, 10]`, conforme `base-projeto`. Usar os limites configurados para classificar o total já limitado.

Alternativa considerada: `round()` padrão do Python, que usa empate para o inteiro par. Rejeitada por tornar a regra de média menos intuitiva e criar alternância em médias terminadas em 0,5.

### Prioridade legal e precedência de desempate

Produzir critérios em ordem estável: idoso, gestante, PcD, criança e lactante/colo. Somar pontos legais uma única vez. Para desempate, tratar idoso e gestante como o mesmo nível de precedência superior, seguidos de PcD, criança, lactante/colo e ausência de critério. Quando vários critérios coexistirem, considerar o de maior precedência.

Alternativa considerada: somar pontos legais por critério ou desempatar pelo número de critérios. Rejeitada porque contradiz a regra de prioridade legal não acumulável e o contrato define precedência por categoria.

### Relógio, espera e idade

Se `agora` não for informado, capturar o horário local uma vez por operação, mantendo a mesma consciência de fuso de `data_hora_chegada`. Aceitar duas datas/horas ambas naïve ou ambas timezone-aware; recusar a mistura com `ValueError` claro. Usar a data local de `agora` para calcular idade. Espera negativa e intervalo de bônus menor ou igual a zero produzem zero pontos de espera; intervalos são inteiros completos.

Alternativa considerada: consultar o relógio separadamente para cada item da fila. Rejeitada porque poderia produzir resultados diferentes em uma mesma ordenação e tornar testes de fronteira instáveis.

### Serviço e parâmetros

O domínio recebe parâmetros explicitamente e não importa o repositório. O serviço delega o cálculo e, quando parâmetros não são injetados, lê a configuração atual pelo serviço de parâmetros existente. O tipo `ParametrosPriorizacao` será um alias compatível para o atual `ParametrosPrioridade`, evitando uma segunda configuração ou alteração de dados.

Alternativa considerada: duplicar defaults ou validar novamente todos os parâmetros dentro do cálculo. Rejeitada porque os parâmetros já são validados ao serem atualizados e o domínio precisa aplicar o comportamento especificado para intervalo inválido sem mutação.

## Risks / Trade-offs

- [Relógios com fusos incompatíveis] → Recusar combinação naïve/aware antes do cálculo, em vez de ordenar silenciosamente por valores ambíguos.
- [Pontuação limitada pode ocultar componentes brutos acima de 10] → Retornar cada componente separadamente e documentar que só o total é limitado.
- [A fila pode conter estados que não devem ser ordenados operacionalmente] → Não filtrar status; o chamador seleciona os itens elegíveis antes de invocar o motor.
- [A precedência de empate não representa protocolo clínico] → Tratar a ordem como regra configurável pelo contrato atual, sem apresentá-la como decisão clínica automatizada.

## Migration Plan

Não há migração de dados nem dependências externas. As APIs novas recebem valores de domínio já resolvidos. Rollback consiste em remover os módulos novos e o alias de compatibilidade; nenhum registro existente é alterado.