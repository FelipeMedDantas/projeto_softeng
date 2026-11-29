"""Serviço de aplicação para ler, atualizar e restaurar parâmetros."""

from datetime import datetime, timezone
from typing import cast

from app.dados.repositorio import RepositorioMemoria, obter_repositorio
from app.dominio.modelos import PerfilUsuario, Usuario
from app.dominio.parametros import (
    PARAMETROS_PADRAO,
    ParametrosPrioridade,
    ler_parametros,
    preparar_atualizacao_parametros,
)
from app.servicos.autorizacao import exigir_perfil_para_operacao


def _agora_utc(agora: datetime | None) -> datetime:
    instante = agora or datetime.now(timezone.utc)
    return instante.replace(tzinfo=timezone.utc) if instante.tzinfo is None else instante


def _obter_repositorio(
    repositorio: RepositorioMemoria | None,
) -> RepositorioMemoria:
    return repositorio if repositorio is not None else obter_repositorio()


def ler_parametros_servico(
    *,
    repositorio: RepositorioMemoria | None = None,
) -> ParametrosPrioridade:
    """Lê a configuração atual exclusivamente do repositório compartilhado."""

    return ler_parametros(_obter_repositorio(repositorio))


def atualizar_parametros_servico(
    usuario: Usuario | None,
    *,
    agora: datetime | None = None,
    repositorio: RepositorioMemoria | None = None,
    **alteracoes: object,
) -> ParametrosPrioridade:
    """Valida, autoriza, persiste e audita uma atualização administrativa."""

    repositorio = _obter_repositorio(repositorio)
    exigir_perfil_para_operacao(
        usuario,
        {PerfilUsuario.ADMIN},
        "alterar_parametros",
        agora=agora,
        repositorio=repositorio,
    )
    anteriores = ler_parametros_servico(repositorio=repositorio)
    atualizados = preparar_atualizacao_parametros(anteriores, **alteracoes)
    persistidos = repositorio.salvar_parametros_auditados(
        atualizados,
        usuario_id=usuario.id,
        agora=_agora_utc(agora),
    )
    return cast(ParametrosPrioridade, persistidos)


def restaurar_parametros_servico(
    usuario: Usuario | None,
    *,
    agora: datetime | None = None,
    repositorio: RepositorioMemoria | None = None,
) -> ParametrosPrioridade:
    """Restaura e audita os padrões somente após autorização administrativa."""

    repositorio = _obter_repositorio(repositorio)
    exigir_perfil_para_operacao(
        usuario,
        {PerfilUsuario.ADMIN},
        "restaurar_parametros",
        agora=agora,
        repositorio=repositorio,
    )
    persistidos = repositorio.salvar_parametros_auditados(
        PARAMETROS_PADRAO,
        usuario_id=usuario.id,
        agora=_agora_utc(agora),
        restaurando=True,
    )
    return cast(ParametrosPrioridade, persistidos)