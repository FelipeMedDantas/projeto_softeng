"""Serviço de aplicação para os cálculos de prioridade dos atendimentos."""

from datetime import datetime
from typing import Iterable

from app.dados.repositorio import RepositorioMemoria
from app.dominio.modelos import Paciente, Sintoma
from app.dominio.parametros import ParametrosPriorizacao
from app.dominio.priorizacao import (
    ItemFilaPrioridade,
    ResultadoFilaPrioridade,
    ResultadoPontuacao,
    calcular_pontuacao,
    ordenar_fila_atendimentos,
)
from app.servicos.parametros_servico import ler_parametros_servico


def calcular_pontuacao_atendimento(
    paciente: Paciente,
    sintomas: Iterable[Sintoma],
    data_hora_chegada: datetime,
    *,
    agora: datetime | None = None,
    parametros: ParametrosPriorizacao | None = None,
    repositorio: RepositorioMemoria | None = None,
) -> ResultadoPontuacao:
    """Lê a configuração atual quando necessário e delega ao domínio puro."""

    parametros_ativos = (
        parametros
        if parametros is not None
        else ler_parametros_servico(repositorio=repositorio)
    )
    return calcular_pontuacao(
        paciente,
        sintomas,
        data_hora_chegada,
        parametros_ativos,
        agora=agora,
    )


def ordenar_fila_atendimentos_servico(
    itens: Iterable[ItemFilaPrioridade],
    *,
    agora: datetime | None = None,
    parametros: ParametrosPriorizacao | None = None,
    repositorio: RepositorioMemoria | None = None,
) -> list[ResultadoFilaPrioridade]:
    """Ordena itens com parâmetros atuais ou uma configuração injetada."""

    parametros_ativos = (
        parametros
        if parametros is not None
        else ler_parametros_servico(repositorio=repositorio)
    )
    return ordenar_fila_atendimentos(
        itens,
        parametros_ativos,
        agora=agora,
    )