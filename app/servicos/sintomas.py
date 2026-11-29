"""Serviço de aplicação para consulta e gestão do catálogo de sintomas."""

from datetime import datetime, timezone
from uuid import uuid4

from app.dados.repositorio import RepositorioMemoria, obter_repositorio
from app.dominio.modelos import PerfilUsuario, Sintoma, Usuario
from app.servicos.autorizacao import exigir_perfil_para_operacao


def _agora_utc(agora: datetime | None) -> datetime:
    instante = agora or datetime.now(timezone.utc)
    return instante.replace(tzinfo=timezone.utc) if instante.tzinfo is None else instante


def listar_sintomas(
    usuario: Usuario | None,
    *,
    repositorio: RepositorioMemoria | None = None,
) -> list[Sintoma]:
    """Admin lista todos; recepção e médico consultam somente ativos."""

    repositorio = repositorio or obter_repositorio()
    exigir_perfil_para_operacao(
        usuario,
        {
            PerfilUsuario.ADMIN,
            PerfilUsuario.RECEPCAO,
            PerfilUsuario.MEDICO,
        },
        "listar_sintomas",
        repositorio=repositorio,
    )
    return repositorio.listar_sintomas(
        apenas_ativos=usuario.perfil is not PerfilUsuario.ADMIN,
    )


def cadastrar_sintoma(
    usuario: Usuario | None,
    nome: str,
    gravidade: int,
    descricao: str | None = None,
    *,
    agora: datetime | None = None,
    repositorio: RepositorioMemoria | None = None,
) -> Sintoma:
    """Cadastra um sintoma ativo após autorizar admin e validar o domínio."""

    repositorio = repositorio or obter_repositorio()
    exigir_perfil_para_operacao(
        usuario,
        {PerfilUsuario.ADMIN},
        "criar_sintoma",
        agora=agora,
        repositorio=repositorio,
    )
    sintoma = Sintoma(
        id=f"sintoma-{uuid4().hex}",
        nome=nome,
        gravidade=gravidade,
        descricao=descricao,
    )
    return repositorio.criar_sintoma_auditado(
        sintoma,
        usuario_id=usuario.id,
        agora=_agora_utc(agora),
    )


def editar_sintoma(
    usuario: Usuario | None,
    identificador: str,
    nome: str,
    gravidade: int,
    descricao: str | None = None,
    *,
    agora: datetime | None = None,
    repositorio: RepositorioMemoria | None = None,
) -> Sintoma:
    """Edita campos de um sintoma preservando id e estado ativo/inativo."""

    repositorio = repositorio or obter_repositorio()
    exigir_perfil_para_operacao(
        usuario,
        {PerfilUsuario.ADMIN},
        "editar_sintoma",
        agora=agora,
        repositorio=repositorio,
    )
    atual = repositorio.obter_sintoma(identificador)
    if atual is None:
        raise ValueError("O sintoma informado não existe.")

    atualizado = Sintoma(
        id=atual.id,
        nome=nome,
        gravidade=gravidade,
        descricao=descricao,
        ativo=atual.ativo,
    )
    return repositorio.atualizar_sintoma_auditado(
        atualizado,
        usuario_id=usuario.id,
        agora=_agora_utc(agora),
    )


def alterar_status_sintoma(
    usuario: Usuario | None,
    identificador: str,
    ativo: bool,
    *,
    agora: datetime | None = None,
    repositorio: RepositorioMemoria | None = None,
) -> Sintoma:
    """Ativa ou desativa um sintoma sem remover seu histórico."""

    repositorio = repositorio or obter_repositorio()
    exigir_perfil_para_operacao(
        usuario,
        {PerfilUsuario.ADMIN},
        "alterar_status_sintoma",
        agora=agora,
        repositorio=repositorio,
    )
    return repositorio.alterar_status_sintoma_auditado(
        identificador,
        ativo,
        usuario_id=usuario.id,
        agora=_agora_utc(agora),
    )