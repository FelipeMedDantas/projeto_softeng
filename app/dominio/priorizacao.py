"""Cálculo puro de prioridade, risco e ordenação de atendimentos."""

from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum
from typing import Iterable

from app.dominio.modelos import Atendimento, Paciente, Sintoma
from app.dominio.parametros import ModoGravidade, ParametrosPrioridade
from app.dominio.pacientes import calcular_idade


class ClassificacaoRisco(str, Enum):
    """Faixas de risco calculadas a partir da pontuação final."""

    ALTA = "ALTA"
    MEDIA = "MEDIA"
    BAIXA = "BAIXA"


@dataclass(frozen=True)
class ResultadoPontuacao:
    """Componentes e classificação de uma avaliação de prioridade."""

    pontos_sintomas: int
    pontos_prioridade_legal: int
    pontos_tempo_espera: int
    pontuacao_total: int
    classificacao_risco: ClassificacaoRisco
    criterios_legais: tuple[str, ...]


@dataclass(frozen=True)
class ItemFilaPrioridade:
    """Atendimento com paciente e sintomas resolvidos para cálculo puro."""

    atendimento: Atendimento
    paciente: Paciente
    sintomas: tuple[Sintoma, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.atendimento, Atendimento):
            raise ValueError("O item da fila precisa conter um atendimento válido.")
        if not isinstance(self.paciente, Paciente):
            raise ValueError("O item da fila precisa conter um paciente válido.")
        sintomas = tuple(self.sintomas)
        if not all(isinstance(sintoma, Sintoma) for sintoma in sintomas):
            raise ValueError("O item da fila contém um sintoma inválido.")
        object.__setattr__(self, "sintomas", sintomas)

    @property
    def data_hora_chegada(self) -> datetime:
        return self.atendimento.criado_em


@dataclass(frozen=True)
class ResultadoFilaPrioridade:
    """Item ordenado com a pontuação calculada para a referência usada."""

    item: ItemFilaPrioridade
    resultado: ResultadoPontuacao


def _validar_parametros(parametros: ParametrosPrioridade) -> None:
    if not isinstance(parametros, ParametrosPrioridade):
        raise ValueError("Informe parâmetros de priorização válidos.")
    modo = getattr(parametros.modo_gravidade, "value", parametros.modo_gravidade)
    if modo not in {modo_gravidade.value for modo_gravidade in ModoGravidade}:
        raise ValueError("O modo de gravidade deve ser maior, soma ou media.")


def _possui_fuso(instante: datetime) -> bool:
    return instante.utcoffset() is not None


def _validar_referencia_temporal(
    data_hora_chegada: datetime,
    agora: datetime,
) -> None:
    if not isinstance(data_hora_chegada, datetime) or not isinstance(agora, datetime):
        raise ValueError("Informe horários válidos para chegada e referência.")
    if _possui_fuso(data_hora_chegada) != _possui_fuso(agora):
        raise ValueError("Os horários de chegada e referência devem usar o mesmo fuso.")


def _obter_agora(
    data_hora_chegada: datetime,
    agora: datetime | None,
) -> datetime:
    if not isinstance(data_hora_chegada, datetime):
        raise ValueError("Informe um horário de chegada válido.")
    if agora is None:
        return datetime.now(tz=data_hora_chegada.tzinfo)
    _validar_referencia_temporal(data_hora_chegada, agora)
    return agora


def _pontos_por_sintomas(
    sintomas: tuple[Sintoma, ...],
    parametros: ParametrosPrioridade,
) -> int:
    if not sintomas:
        return 0
    gravidades = [sintoma.gravidade for sintoma in sintomas]
    modo = getattr(parametros.modo_gravidade, "value", parametros.modo_gravidade)
    if modo == ModoGravidade.SOMA.value:
        return sum(gravidades)
    if modo == ModoGravidade.MEDIA.value:
        soma = sum(gravidades)
        return (2 * soma + len(gravidades)) // (2 * len(gravidades))
    return max(gravidades)


def _criterios_legais(
    paciente: Paciente,
    data_referencia: date,
    parametros: ParametrosPrioridade,
) -> tuple[str, ...]:
    idade = calcular_idade(paciente.data_nascimento, data_referencia)
    criterios: list[str] = []
    if idade >= parametros.idade_idoso:
        criterios.append("idoso")
    if paciente.gestante:
        criterios.append("gestante")
    if paciente.pcd:
        criterios.append("pcd")
    if idade <= parametros.idade_crianca:
        criterios.append("crianca")
    if paciente.lactante_ou_colo:
        criterios.append("lactante_ou_colo")
    return tuple(criterios)


def calcular_pontos_tempo_espera(
    data_hora_chegada: datetime,
    parametros: ParametrosPrioridade,
    *,
    agora: datetime | None = None,
) -> int:
    """Calcula o bônus por intervalos completos, respeitando o teto."""

    _validar_parametros(parametros)
    referencia = _obter_agora(data_hora_chegada, agora)
    intervalo = parametros.intervalo_bonus_min
    if intervalo <= 0 or parametros.teto_bonus <= 0:
        return 0

    minutos_espera = int((referencia - data_hora_chegada).total_seconds() // 60)
    if minutos_espera < 0:
        return 0
    return min(minutos_espera // intervalo, parametros.teto_bonus)


def classificar_risco(
    pontuacao_total: int,
    parametros: ParametrosPrioridade,
) -> ClassificacaoRisco:
    """Classifica a pontuação final pelos limites configurados."""

    _validar_parametros(parametros)
    if (
        not isinstance(pontuacao_total, int)
        or isinstance(pontuacao_total, bool)
        or not 1 <= pontuacao_total <= 10
    ):
        raise ValueError("A pontuação deve ser um inteiro entre 1 e 10.")
    if pontuacao_total >= parametros.limite_alta:
        return ClassificacaoRisco.ALTA
    if pontuacao_total >= parametros.limite_media:
        return ClassificacaoRisco.MEDIA
    return ClassificacaoRisco.BAIXA


def calcular_pontuacao(
    paciente: Paciente,
    sintomas: Iterable[Sintoma],
    data_hora_chegada: datetime,
    parametros: ParametrosPrioridade,
    *,
    agora: datetime | None = None,
) -> ResultadoPontuacao:
    """Calcula componentes, total limitado e risco sem alterar as entradas."""

    _validar_parametros(parametros)
    if not isinstance(paciente, Paciente):
        raise ValueError("Informe um paciente válido para calcular a pontuação.")
    lista_sintomas = tuple(sintomas)
    if not all(isinstance(sintoma, Sintoma) for sintoma in lista_sintomas):
        raise ValueError("A lista contém um sintoma inválido.")
    referencia = _obter_agora(data_hora_chegada, agora)

    pontos_sintomas = _pontos_por_sintomas(lista_sintomas, parametros)
    criterios = _criterios_legais(paciente, referencia.date(), parametros)
    pontos_legais = parametros.prioridade_legal_pontos if criterios else 0
    pontos_espera = calcular_pontos_tempo_espera(
        data_hora_chegada,
        parametros,
        agora=referencia,
    )
    pontuacao_total = max(
        1,
        min(10, pontos_sintomas + pontos_legais + pontos_espera),
    )
    return ResultadoPontuacao(
        pontos_sintomas=pontos_sintomas,
        pontos_prioridade_legal=pontos_legais,
        pontos_tempo_espera=pontos_espera,
        pontuacao_total=pontuacao_total,
        classificacao_risco=classificar_risco(pontuacao_total, parametros),
        criterios_legais=criterios,
    )


def _precedencia_legal(criterios: tuple[str, ...]) -> int:
    if "idoso" in criterios or "gestante" in criterios:
        return 4
    if "pcd" in criterios:
        return 3
    if "crianca" in criterios:
        return 2
    if "lactante_ou_colo" in criterios:
        return 1
    return 0


def ordenar_fila_atendimentos(
    itens: Iterable[ItemFilaPrioridade],
    parametros: ParametrosPrioridade,
    agora: datetime | None = None,
) -> list[ResultadoFilaPrioridade]:
    """Recalcula pontuações e ordena sem mutar os itens recebidos."""

    _validar_parametros(parametros)
    lista_itens = tuple(itens)
    if not lista_itens:
        return []
    if not all(isinstance(item, ItemFilaPrioridade) for item in lista_itens):
        raise ValueError("A fila contém um item de prioridade inválido.")

    referencia = _obter_agora(lista_itens[0].data_hora_chegada, agora)
    for item in lista_itens[1:]:
        _validar_referencia_temporal(item.data_hora_chegada, referencia)

    avaliados: list[tuple[ItemFilaPrioridade, ResultadoPontuacao, int, int]] = []
    for item in lista_itens:
        resultado = calcular_pontuacao(
            item.paciente,
            item.sintomas,
            item.data_hora_chegada,
            parametros,
            agora=referencia,
        )
        maior_gravidade = max(
            (sintoma.gravidade for sintoma in item.sintomas),
            default=0,
        )
        avaliados.append(
            (
                item,
                resultado,
                maior_gravidade,
                _precedencia_legal(resultado.criterios_legais),
            )
        )

    avaliados.sort(
        key=lambda avaliado: (
            -avaliado[1].pontuacao_total,
            -avaliado[2],
            -avaliado[3],
            avaliado[0].data_hora_chegada,
        )
    )
    return [
        ResultadoFilaPrioridade(item=item, resultado=resultado)
        for item, resultado, _gravidade, _precedencia in avaliados
    ]