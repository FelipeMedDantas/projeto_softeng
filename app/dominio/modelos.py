"""Modelos tipados do domínio do atendimento."""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum


def _aparar_nome_sintoma(nome: str) -> str:
    if not isinstance(nome, str):
        raise ValueError("Informe o nome do sintoma.")
    nome_aparado = " ".join(nome.split())
    if not nome_aparado:
        raise ValueError("Informe o nome do sintoma.")
    return nome_aparado


def normalizar_nome_sintoma(nome: str) -> str:
    """Cria uma chave canônica para comparar nomes de sintomas."""

    return _aparar_nome_sintoma(nome).casefold()


class PerfilUsuario(str, Enum):
    """Perfis reconhecidos pelo sistema."""

    RECEPCAO = "recepcao"
    MEDICO = "medico"
    PACIENTE = "paciente"
    ADMIN = "admin"


class StatusAtendimento(str, Enum):
    """Estados possíveis de um atendimento."""

    AGUARDANDO = "aguardando"
    EM_ATENDIMENTO = "em_atendimento"
    FINALIZADO = "finalizado"
    CANCELADO = "cancelado"
    NAO_COMPARECEU = "nao_compareceu"


@dataclass
class Usuario:
    """Representa uma pessoa com acesso a um perfil do sistema."""

    id: str
    nome: str
    perfil: PerfilUsuario
    ativo: bool = True
    email: str = ""
    senha_hash: str = ""

    def __post_init__(self) -> None:
        self.email = self.email.strip().lower()


@dataclass
class TentativaLogin:
    """Estado temporário de falhas para um e-mail normalizado."""

    id: str
    falhas_consecutivas: int = 0
    bloqueado_ate: datetime | None = None


@dataclass
class SessaoAutenticada:
    """Sessão identificada somente pelo digest do token opaco."""

    id: str
    usuario_id: str
    criada_em: datetime
    ultima_atividade: datetime


@dataclass
class Paciente:
    """Representa um paciente com identificadores fictícios do projeto."""

    id: str
    nome: str
    cpf: str
    numero_paciente: str
    data_nascimento: date
    gestante: bool = False
    telefone: str = ""
    pcd: bool = False
    lactante_ou_colo: bool = False


@dataclass
class Sintoma:
    """Representa um sintoma e sua gravidade configurada."""

    id: str
    nome: str
    gravidade: int
    descricao: str | None = None
    ativo: bool = True

    def __post_init__(self) -> None:
        self.nome = _aparar_nome_sintoma(self.nome)
        if (
            not isinstance(self.gravidade, int)
            or isinstance(self.gravidade, bool)
            or not 1 <= self.gravidade <= 10
        ):
            raise ValueError("A gravidade do sintoma deve ser um inteiro entre 1 e 10.")
        if self.descricao is not None and not isinstance(self.descricao, str):
            raise ValueError("A descrição do sintoma deve ser textual.")
        if not isinstance(self.ativo, bool):
            raise ValueError("O estado do sintoma deve ser ativo ou inativo.")


@dataclass
class Atendimento:
    """Representa a entrada de um paciente na fila de atendimento."""

    id: str
    paciente_id: str
    criado_em: datetime
    sintomas_ids: list[str] = field(default_factory=list)
    status: StatusAtendimento = StatusAtendimento.AGUARDANDO
    pontuacao: int | None = None


@dataclass
class RegistroAuditoria:
    """Registra uma ação realizada no sistema."""

    id: str
    usuario_id: str | None
    acao: str
    entidade: str
    entidade_id: str
    criado_em: datetime
    detalhes: dict[str, str] = field(default_factory=dict)