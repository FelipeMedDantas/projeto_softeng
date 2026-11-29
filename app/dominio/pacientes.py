"""Validações demográficas e classificações etárias de pacientes."""

from datetime import date

from app.dominio.modelos import Paciente
from app.dominio.parametros import ParametrosPrioridade


def validar_dados_demograficos(
    nome: str,
    data_nascimento: date,
    *,
    data_referencia: date | None = None,
) -> str:
    """Valida nome e nascimento, devolvendo o nome com espaços normalizados."""

    if not isinstance(nome, str):
        raise ValueError("O nome do paciente deve ser preenchido.")
    nome_normalizado = " ".join(nome.split())
    if not nome_normalizado:
        raise ValueError("O nome do paciente deve ser preenchido.")
    if not isinstance(data_nascimento, date):
        raise ValueError("Informe uma data de nascimento válida.")

    referencia = data_referencia or date.today()
    if data_nascimento > referencia:
        raise ValueError("A data de nascimento não pode estar no futuro.")
    return nome_normalizado


def calcular_idade(
    data_nascimento: date,
    data_referencia: date | None = None,
) -> int:
    """Calcula a idade completa em uma data explícita ou na data local atual."""

    referencia = data_referencia or date.today()
    if data_nascimento > referencia:
        raise ValueError("A data de nascimento não pode estar no futuro.")

    idade = referencia.year - data_nascimento.year
    aniversario_ainda_nao_ocorreu = (referencia.month, referencia.day) < (
        data_nascimento.month,
        data_nascimento.day,
    )
    return idade - aniversario_ainda_nao_ocorreu


def classificar_prioridades_etarias(
    paciente: Paciente,
    parametros: ParametrosPrioridade,
    *,
    data_referencia: date | None = None,
) -> dict[str, bool]:
    """Classifica idoso e criança usando os limites configurados."""

    idade = calcular_idade(paciente.data_nascimento, data_referencia)
    return {
        "idoso": idade >= parametros.idade_idoso,
        "crianca": idade <= parametros.idade_crianca,
    }