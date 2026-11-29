"""Serviço de aplicação para cadastro e atualização de pacientes."""

from datetime import date, datetime, timezone
from uuid import uuid4

from app.dados.repositorio import RepositorioMemoria, obter_repositorio
from app.dominio.cpf import sanitizar_cpf, validar_cpf
from app.dominio.modelos import Paciente, PerfilUsuario, Usuario
from app.dominio.pacientes import validar_dados_demograficos
from app.servicos.autorizacao import exigir_perfil_para_operacao


def _agora_utc(agora: datetime | None) -> datetime:
    instante = agora or datetime.now(timezone.utc)
    return instante.replace(tzinfo=timezone.utc) if instante.tzinfo is None else instante


def _obter_repositorio(
    repositorio: RepositorioMemoria | None,
) -> RepositorioMemoria:
    return repositorio if repositorio is not None else obter_repositorio()


def _data_referencia(agora: datetime | None) -> date:
    return agora.date() if agora is not None else date.today()


def _validar_telefone_e_condicoes(
    telefone: str,
    gestante: bool,
    pcd: bool,
    lactante_ou_colo: bool,
) -> str:
    if not isinstance(telefone, str):
        raise ValueError("O telefone deve ser textual.")
    for nome, valor in (
        ("gestante", gestante),
        ("pcd", pcd),
        ("lactante_ou_colo", lactante_ou_colo),
    ):
        if not isinstance(valor, bool):
            raise ValueError(f"A condição {nome} deve ser verdadeira ou falsa.")
    return telefone.strip()


def cadastrar_paciente(
    usuario: Usuario | None,
    nome: str,
    cpf: str,
    data_nascimento: date,
    *,
    telefone: str = "",
    gestante: bool = False,
    pcd: bool = False,
    lactante_ou_colo: bool = False,
    agora: datetime | None = None,
    repositorio: RepositorioMemoria | None = None,
) -> Paciente:
    """Valida e cadastra paciente para recepção ou administração."""

    repositorio = _obter_repositorio(repositorio)
    exigir_perfil_para_operacao(
        usuario,
        {PerfilUsuario.RECEPCAO, PerfilUsuario.ADMIN},
        "cadastrar_paciente",
        agora=agora,
        repositorio=repositorio,
    )
    if not validar_cpf(cpf):
        raise ValueError("Informe um CPF válido.")
    cpf_sanitizado = sanitizar_cpf(cpf)
    nome_normalizado = validar_dados_demograficos(
        nome,
        data_nascimento,
        data_referencia=_data_referencia(agora),
    )
    telefone_normalizado = _validar_telefone_e_condicoes(
        telefone,
        gestante,
        pcd,
        lactante_ou_colo,
    )
    identificador = f"paciente-{uuid4().hex}"
    paciente = Paciente(
        id=identificador,
        nome=nome_normalizado,
        cpf=cpf_sanitizado,
        numero_paciente=f"PAC-{uuid4().hex[:8].upper()}",
        data_nascimento=data_nascimento,
        gestante=gestante,
        telefone=telefone_normalizado,
        pcd=pcd,
        lactante_ou_colo=lactante_ou_colo,
    )
    return repositorio.criar_paciente_auditado(
        paciente,
        usuario_id=usuario.id,
        agora=_agora_utc(agora),
    )


def atualizar_paciente(
    usuario: Usuario | None,
    identificador: str,
    nome: str,
    data_nascimento: date,
    *,
    telefone: str | None = None,
    gestante: bool | None = None,
    pcd: bool | None = None,
    lactante_ou_colo: bool | None = None,
    agora: datetime | None = None,
    repositorio: RepositorioMemoria | None = None,
) -> Paciente:
    """Atualiza dados editáveis sem aceitar alteração de CPF ou número."""

    repositorio = _obter_repositorio(repositorio)
    exigir_perfil_para_operacao(
        usuario,
        {PerfilUsuario.RECEPCAO, PerfilUsuario.ADMIN},
        "atualizar_paciente",
        agora=agora,
        repositorio=repositorio,
    )
    atual = repositorio.obter_paciente(identificador)
    if atual is None:
        raise ValueError("O paciente informado não existe.")

    nome_normalizado = validar_dados_demograficos(
        nome,
        data_nascimento,
        data_referencia=_data_referencia(agora),
    )
    telefone_atualizado = atual.telefone if telefone is None else telefone
    gestante_atualizada = atual.gestante if gestante is None else gestante
    pcd_atualizada = atual.pcd if pcd is None else pcd
    lactante_atualizada = (
        atual.lactante_ou_colo if lactante_ou_colo is None else lactante_ou_colo
    )
    telefone_normalizado = _validar_telefone_e_condicoes(
        telefone_atualizado,
        gestante_atualizada,
        pcd_atualizada,
        lactante_atualizada,
    )
    atualizado = Paciente(
        id=atual.id,
        nome=nome_normalizado,
        cpf=atual.cpf,
        numero_paciente=atual.numero_paciente,
        data_nascimento=data_nascimento,
        gestante=gestante_atualizada,
        telefone=telefone_normalizado,
        pcd=pcd_atualizada,
        lactante_ou_colo=lactante_atualizada,
    )
    return repositorio.atualizar_paciente_auditado(
        atualizado,
        usuario_id=usuario.id,
        agora=_agora_utc(agora),
    )


def _exigir_permissao_consulta(
    usuario: Usuario | None,
    operacao: str,
    repositorio: RepositorioMemoria,
) -> None:
    exigir_perfil_para_operacao(
        usuario,
        {PerfilUsuario.RECEPCAO, PerfilUsuario.ADMIN, PerfilUsuario.MEDICO},
        operacao,
        repositorio=repositorio,
    )


def buscar_pacientes(
    usuario: Usuario | None,
    consulta: str,
    *,
    repositorio: RepositorioMemoria | None = None,
) -> list[Paciente]:
    """Busca por identificador, CPF válido ou trecho de nome."""

    repositorio = _obter_repositorio(repositorio)
    _exigir_permissao_consulta(usuario, "buscar_pacientes", repositorio)
    if not isinstance(consulta, str):
        return []

    termo = consulta.strip()
    if not termo:
        return repositorio.listar_pacientes()

    por_id = repositorio.obter_paciente(termo)
    if por_id is not None:
        return [por_id]
    if validar_cpf(termo):
        paciente = repositorio.obter_paciente_por_cpf(termo)
        return [paciente] if paciente is not None else []
    return repositorio.buscar_pacientes_por_nome(termo)


def consultar_paciente_por_id(
    usuario: Usuario | None,
    identificador: str,
    *,
    repositorio: RepositorioMemoria | None = None,
) -> Paciente:
    """Consulta paciente por ID e informa quando não existe."""

    repositorio = _obter_repositorio(repositorio)
    _exigir_permissao_consulta(usuario, "consultar_paciente", repositorio)
    paciente = repositorio.obter_paciente(identificador)
    if paciente is None:
        raise ValueError("O paciente informado não existe.")
    return paciente


def consultar_paciente_por_cpf(
    usuario: Usuario | None,
    cpf: str,
    *,
    repositorio: RepositorioMemoria | None = None,
) -> Paciente:
    """Consulta paciente por CPF válido com ou sem máscara."""

    repositorio = _obter_repositorio(repositorio)
    _exigir_permissao_consulta(usuario, "consultar_paciente_por_cpf", repositorio)
    if not validar_cpf(cpf):
        raise ValueError("Informe um CPF válido.")
    paciente = repositorio.obter_paciente_por_cpf(cpf)
    if paciente is None:
        raise ValueError("O paciente informado não existe.")
    return paciente