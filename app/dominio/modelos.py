"""Modelos tipados do domínio do atendimento."""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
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
    CONCLUIDO = "concluido"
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
    criado_em: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    sintomas_ids: list[str] = field(default_factory=list)
    status: StatusAtendimento = StatusAtendimento.AGUARDANDO
    pontuacao: int | None = None
    observacoes: str = ""
    data_hora_chegada: datetime | None = None
    data_hora_inicio: datetime | None = None
    data_hora_fim: datetime | None = None
    usuario_abertura_id: str = ""
    pontuacao_total: int | None = None
    classificacao_risco: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id:
            raise ValueError("O atendimento precisa de um identificador válido.")
        if not isinstance(self.paciente_id, str) or not self.paciente_id:
            raise ValueError("O atendimento precisa informar o paciente.")

        if isinstance(self.status, str):
            try:
                self.status = StatusAtendimento(self.status)
            except ValueError:
                raise ValueError("O status do atendimento não é válido.") from None
        elif not isinstance(self.status, StatusAtendimento):
            raise ValueError("O status do atendimento não é válido.")

        if not isinstance(self.sintomas_ids, list):
            raise ValueError("Os sintomas do atendimento devem ser uma lista.")
        if not all(isinstance(sintoma_id, str) and sintoma_id for sintoma_id in self.sintomas_ids):
            raise ValueError("Cada sintoma do atendimento precisa de um identificador válido.")
        if not isinstance(self.observacoes, str):
            raise ValueError("As observações devem ser textuais.")
        self.observacoes = self.observacoes.strip()

        if self.data_hora_chegada is None:
            self.data_hora_chegada = self.criado_em
        elif not isinstance(self.data_hora_chegada, datetime):
            raise ValueError("O horário de chegada não é válido.")
        else:
            self.criado_em = self.data_hora_chegada

        if not isinstance(self.criado_em, datetime):
            raise ValueError("O horário de chegada não é válido.")

        if self.data_hora_inicio is not None and not isinstance(self.data_hora_inicio, datetime):
            raise ValueError("O horário de início não é válido.")
        if self.data_hora_fim is not None and not isinstance(self.data_hora_fim, datetime):
            raise ValueError("O horário de fim não é válido.")

        if not isinstance(self.usuario_abertura_id, str):
            raise ValueError("O usuário de abertura não é válido.")

        if self.pontuacao is not None:
            if (
                not isinstance(self.pontuacao, int)
                or isinstance(self.pontuacao, bool)
                or not 1 <= self.pontuacao <= 10
            ):
                raise ValueError("A pontuação do atendimento deve estar entre 1 e 10.")
        if self.pontuacao_total is not None:
            if (
                not isinstance(self.pontuacao_total, int)
                or isinstance(self.pontuacao_total, bool)
                or not 1 <= self.pontuacao_total <= 10
            ):
                raise ValueError("A pontuação total deve estar entre 1 e 10.")
            if self.pontuacao is None:
                self.pontuacao = self.pontuacao_total
        elif self.pontuacao is not None:
            pass

        if self.classificacao_risco:
            classificacao = str(self.classificacao_risco).upper()
            if classificacao not in {"ALTA", "MEDIA", "BAIXA"}:
                raise ValueError("A classificação de risco não é válida.")
            self.classificacao_risco = classificacao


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

Auditoria = RegistroAuditoria