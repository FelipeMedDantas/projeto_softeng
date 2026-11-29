# Proposal

## Why

O catálogo de sintomas existe apenas como seed e os parâmetros não têm uma área administrativa para consulta e alteração controlada. Esta change estabelece uma gestão segura e auditável para esses dados, preparando o sistema para as próximas áreas operacionais sem implementar triagem nem fila.

## What Changes

- Disponibilizar gestão do catálogo de sintomas com consulta por perfil, criação, edição e ativação/desativação, preservando registros usados por atendimentos anteriores.
- Validar nome e gravidade, impedir nomes duplicados após normalização e exigir `admin` para alterações; auditar cada mutação.
- Disponibilizar consulta, atualização validada e restauração dos parâmetros de priorização, incluindo os limites atuais de sessão e login; exigir `admin` para alterar ou restaurar e auditar os valores afetados.
- Estruturar `/admin` com áreas para catálogo e parâmetros, formulários, listas, estados de sucesso/erro e layout de alto contraste responsivo.
- Manter os modos existentes `maior`, `soma` e `media`, preservando a regra já definida por `base-projeto`, embora o pedido liste apenas os dois primeiros.
- Adotar provisoriamente `exigir_motivo_rebaixamento=True` como padrão, para exigir justificativa por padrão; essa decisão fica sujeita à revisão dos artefatos.
- Não implementar cadastro de pacientes, cálculo de pontuação ou abertura e fila de atendimentos.

## Capabilities

### New Capabilities
- `sintomas-e-parametros`: gestão autorizada e auditável do catálogo de sintomas e dos parâmetros configuráveis do sistema.

### Modified Capabilities
- Nenhuma. As regras gerais existentes de domínio e autenticação permanecem; esta capability introduz os fluxos administrativos de gestão.

## Impact

- Código previsto: `app/dominio/modelos.py`, `app/dominio/parametros.py`, `app/dados/repositorio.py`, novos serviços `app/servicos/sintomas.py` e `app/servicos/parametros_servico.py`, e a página `/admin` em `app/paginas/admin.py`.
- Interface prevista: formulários e listas integrados ao layout protegido, com mensagens em português, `html_lang="pt-BR"`, contraste alto e suporte a celular/notebook.
- Testes previstos: validação e normalização, autorização por perfil, auditoria, atualização/reset de parâmetros e responsividade.
- Sem novos serviços externos ou persistência fora do repositório em memória.