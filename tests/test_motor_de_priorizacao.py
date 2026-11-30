"""Testes do cálculo puro e da ordenação dinâmica da fila."""

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

import pytest

from app.dominio.modelos import Atendimento, Paciente, Sintoma
from app.dados.repositorio import RepositorioMemoria
from app.dominio.parametros import (
    ModoGravidade,
    PARAMETROS_PADRAO,
    ParametrosPriorizacao,
    alterar_parametros,
)
from app.dominio.priorizacao import (
    ClassificacaoRisco,
    ItemFilaPrioridade,
    calcular_pontuacao,
    classificar_risco,
    ordenar_fila_atendimentos,
)
from app.servicos.priorizacao import (
    calcular_pontuacao_atendimento,
    ordenar_fila_atendimentos_servico,
)


AGORA = datetime(2026, 1, 15, 12, 0)
CPF_FICTICIO = "90000000175"


def criar_paciente(
    identificador: str = "paciente-ficticio",
    *,
    nascimento: date = date(1990, 1, 1),
    gestante: bool = False,
    pcd: bool = False,
    lactante_ou_colo: bool = False,
) -> Paciente:
    return Paciente(
        identificador,
        "Paciente Fictício",
        CPF_FICTICIO,
        f"PAC-{identificador}",
        nascimento,
        gestante=gestante,
        pcd=pcd,
        lactante_ou_colo=lactante_ou_colo,
    )


def criar_sintomas(*gravidades: int, prefixo: str = "sintoma") -> list[Sintoma]:
    return [
        Sintoma(f"{prefixo}-{indice}", f"Sintoma fictício {indice}", gravidade)
        for indice, gravidade in enumerate(gravidades, start=1)
    ]


def criar_item_fila(
    identificador: str,
    *,
    nascimento: date = date(1990, 1, 1),
    gravidades: tuple[int, ...] = (1,),
    chegada: datetime = AGORA,
    gestante: bool = False,
    pcd: bool = False,
    lactante_ou_colo: bool = False,
) -> ItemFilaPrioridade:
    paciente = criar_paciente(
        f"paciente-{identificador}",
        nascimento=nascimento,
        gestante=gestante,
        pcd=pcd,
        lactante_ou_colo=lactante_ou_colo,
    )
    sintomas = tuple(criar_sintomas(*gravidades, prefixo=identificador))
    atendimento = Atendimento(
        identificador,
        paciente.id,
        chegada,
        sintomas_ids=[sintoma.id for sintoma in sintomas],
    )
    return ItemFilaPrioridade(atendimento, paciente, sintomas)


@pytest.mark.parametrize(
    ("modo", "gravidades", "pontos_esperados"),
    [
        (ModoGravidade.MAIOR, (3, 8), 8),
        (ModoGravidade.SOMA, (3, 8), 11),
        (ModoGravidade.MEDIA, (2, 3), 3),
    ],
)
def test_pontuacao_por_modo_de_gravidade(
    modo: ModoGravidade,
    gravidades: tuple[int, ...],
    pontos_esperados: int,
) -> None:
    parametros = replace(PARAMETROS_PADRAO, modo_gravidade=modo)

    resultado = calcular_pontuacao(
        criar_paciente(),
        criar_sintomas(*gravidades),
        AGORA,
        parametros,
        agora=AGORA,
    )

    assert resultado.pontos_sintomas == pontos_esperados


def test_pontuacao_vazia_tem_zero_sintomas_e_total_minimo_um() -> None:
    resultado = calcular_pontuacao(
        criar_paciente(),
        [],
        AGORA,
        PARAMETROS_PADRAO,
        agora=AGORA,
    )

    assert resultado.pontos_sintomas == 0
    assert resultado.pontuacao_total == 1
    assert resultado.classificacao_risco is ClassificacaoRisco.BAIXA
    assert resultado.criterios_legais == ()


@pytest.mark.parametrize(
    ("paciente", "criterio_esperado"),
    [
        (criar_paciente(nascimento=date(1966, 1, 15)), "idoso"),
        (criar_paciente(gestante=True), "gestante"),
        (criar_paciente(pcd=True), "pcd"),
        (criar_paciente(nascimento=date(2014, 1, 15)), "crianca"),
        (criar_paciente(lactante_ou_colo=True), "lactante_ou_colo"),
        (criar_paciente(), ""),
    ],
)
def test_pontuacao_registra_criterio_legal_e_soma_uma_vez(
    paciente: Paciente,
    criterio_esperado: str,
) -> None:
    parametros = replace(PARAMETROS_PADRAO, prioridade_legal_pontos=3)

    resultado = calcular_pontuacao(
        paciente,
        criar_sintomas(2),
        AGORA,
        parametros,
        agora=AGORA,
    )

    if criterio_esperado:
        assert criterio_esperado in resultado.criterios_legais
        assert resultado.pontos_prioridade_legal == 3
    else:
        assert resultado.criterios_legais == ()
        assert resultado.pontos_prioridade_legal == 0


def test_pontuacao_registra_todos_os_criterios_sem_acumular_pontos() -> None:
    paciente = criar_paciente(
        nascimento=date(1950, 1, 1),
        gestante=True,
        pcd=True,
        lactante_ou_colo=True,
    )

    resultado = calcular_pontuacao(
        paciente,
        criar_sintomas(2),
        AGORA,
        PARAMETROS_PADRAO,
        agora=AGORA,
    )

    assert resultado.criterios_legais == (
        "idoso",
        "gestante",
        "pcd",
        "lactante_ou_colo",
    )
    assert resultado.pontos_prioridade_legal == PARAMETROS_PADRAO.prioridade_legal_pontos


def test_pontuacao_idade_usa_data_de_referencia() -> None:
    paciente = criar_paciente(nascimento=date(1966, 1, 16))

    antes = calcular_pontuacao(
        paciente,
        criar_sintomas(2),
        AGORA,
        PARAMETROS_PADRAO,
        agora=AGORA,
    )
    depois = calcular_pontuacao(
        paciente,
        criar_sintomas(2),
        AGORA,
        PARAMETROS_PADRAO,
        agora=AGORA + timedelta(days=1),
    )

    assert "idoso" not in antes.criterios_legais
    assert "idoso" in depois.criterios_legais


@pytest.mark.parametrize(
    ("pontuacao", "esperado"),
    [
        (4, ClassificacaoRisco.BAIXA),
        (5, ClassificacaoRisco.MEDIA),
        (7, ClassificacaoRisco.MEDIA),
        (8, ClassificacaoRisco.ALTA),
        (10, ClassificacaoRisco.ALTA),
    ],
)
def test_classificar_risco_usa_limites_configurados(
    pontuacao: int,
    esperado: ClassificacaoRisco,
) -> None:
    assert classificar_risco(pontuacao, PARAMETROS_PADRAO) is esperado


@pytest.mark.parametrize(
    ("minutos", "esperado"),
    [(0, 0), (29, 0), (30, 1), (60, 2)],
)
def test_espera_concede_bonus_por_intervalos_completos(
    minutos: int,
    esperado: int,
) -> None:
    chegada = AGORA
    parametros = replace(PARAMETROS_PADRAO, teto_bonus=7)
    resultado = calcular_pontuacao(
        criar_paciente(),
        criar_sintomas(1),
        chegada,
        parametros,
        agora=chegada + timedelta(minutes=minutos),
    )

    assert resultado.pontos_tempo_espera == esperado


def test_espera_respeita_teto() -> None:
    chegada = AGORA - timedelta(hours=5)
    parametros = replace(PARAMETROS_PADRAO, teto_bonus=2)

    resultado = calcular_pontuacao(
        criar_paciente(),
        criar_sintomas(1),
        chegada,
        parametros,
        agora=AGORA,
    )

    assert resultado.pontos_tempo_espera == 2


@pytest.mark.parametrize(
    ("chegada", "intervalo"),
    [(AGORA + timedelta(minutes=1), 30), (AGORA, 0), (AGORA, -10)],
)
def test_espera_negativa_ou_intervalo_invalido_tem_zero_bonus(
    chegada: datetime,
    intervalo: int,
) -> None:
    parametros = replace(PARAMETROS_PADRAO, intervalo_bonus_min=intervalo)

    resultado = calcular_pontuacao(
        criar_paciente(),
        criar_sintomas(1),
        chegada,
        parametros,
        agora=AGORA,
    )

    assert resultado.pontos_tempo_espera == 0


def test_pontuacao_recusa_mistura_de_horarios_com_e_sem_fuso() -> None:
    with pytest.raises(ValueError, match="fuso"):
        calcular_pontuacao(
            criar_paciente(),
            criar_sintomas(1),
            AGORA,
            PARAMETROS_PADRAO,
            agora=AGORA.replace(tzinfo=timezone.utc),
        )


def test_pontuacao_nao_muta_paciente_nem_atendimento() -> None:
    item = criar_item_fila("imutavel", gravidades=(4,))
    nome_original = item.paciente.nome
    chegada_original = item.atendimento.criado_em
    pontuacao_original = item.atendimento.pontuacao

    resultado = calcular_pontuacao(
        item.paciente,
        item.sintomas,
        item.atendimento.criado_em,
        PARAMETROS_PADRAO,
        agora=AGORA,
    )

    assert resultado.pontuacao_total == 4
    assert item.paciente.nome == nome_original
    assert item.atendimento.criado_em == chegada_original
    assert item.atendimento.pontuacao == pontuacao_original


def ids_ordenados(itens: list[object]) -> list[str]:
    return [resultado.item.atendimento.id for resultado in itens]


def test_fila_ordena_por_pontuacao_e_gravidade_individual() -> None:
    parametros = replace(
        PARAMETROS_PADRAO,
        prioridade_legal_pontos=0,
        intervalo_bonus_min=1000,
    )
    itens = [
        criar_item_fila("gravidade-3", gravidades=(3, 2)),
        criar_item_fila("pontuacao-6", gravidades=(6,)),
        criar_item_fila("gravidade-4", gravidades=(4, 3)),
    ]

    resultado = ordenar_fila_atendimentos(itens, parametros, agora=AGORA)

    assert ids_ordenados(resultado) == [
        "pontuacao-6",
        "gravidade-4",
        "gravidade-3",
    ]


def test_fila_desempata_por_precedencia_legal() -> None:
    parametros = replace(
        PARAMETROS_PADRAO,
        prioridade_legal_pontos=0,
        intervalo_bonus_min=1000,
    )
    itens = [
        criar_item_fila("comum", gravidades=(4,)),
        criar_item_fila("lactante", gravidades=(4,), lactante_ou_colo=True),
        criar_item_fila("crianca", gravidades=(4,), nascimento=date(2014, 1, 15)),
        criar_item_fila("pcd", gravidades=(4,), pcd=True),
        criar_item_fila("gestante", gravidades=(4,), gestante=True),
        criar_item_fila("idoso", gravidades=(4,), nascimento=date(1950, 1, 15)),
    ]

    resultado = ordenar_fila_atendimentos(itens, parametros, agora=AGORA)

    assert ids_ordenados(resultado) == [
        "gestante",
        "idoso",
        "pcd",
        "crianca",
        "lactante",
        "comum",
    ]


def test_fila_desempata_por_chegada_e_preserva_ordem_em_empate_completo() -> None:
    parametros = replace(
        PARAMETROS_PADRAO,
        prioridade_legal_pontos=0,
        intervalo_bonus_min=1000,
    )
    itens = [
        criar_item_fila("chegada-recente", gravidades=(4,), chegada=AGORA),
        criar_item_fila(
            "chegada-antiga",
            gravidades=(4,),
            chegada=AGORA - timedelta(minutes=1),
        ),
        criar_item_fila("empate-a", gravidades=(4,), chegada=AGORA),
        criar_item_fila("empate-b", gravidades=(4,), chegada=AGORA),
    ]

    resultado = ordenar_fila_atendimentos(itens, parametros, agora=AGORA)

    assert ids_ordenados(resultado) == [
        "chegada-antiga",
        "chegada-recente",
        "empate-a",
        "empate-b",
    ]


def test_fila_recalcula_bonus_dinamico_e_reordena() -> None:
    parametros = replace(PARAMETROS_PADRAO, intervalo_bonus_min=30, teto_bonus=7)
    itens = [
        criar_item_fila(
            "idoso-na-fila",
            nascimento=date(1950, 1, 15),
            gravidades=(4,),
            chegada=AGORA - timedelta(minutes=29),
        ),
        criar_item_fila(
            "comum-mais-grave",
            gravidades=(5,),
            chegada=AGORA - timedelta(minutes=9),
        ),
    ]

    antes = ordenar_fila_atendimentos(itens, parametros, agora=AGORA)
    depois = ordenar_fila_atendimentos(
        itens,
        parametros,
        agora=AGORA + timedelta(minutes=1),
    )

    assert ids_ordenados(antes) == ["comum-mais-grave", "idoso-na-fila"]
    assert ids_ordenados(depois) == ["idoso-na-fila", "comum-mais-grave"]
    assert depois[0].resultado.pontos_tempo_espera > antes[1].resultado.pontos_tempo_espera


def test_servico_usa_parametros_atuais_do_repositorio() -> None:
    repositorio = RepositorioMemoria()
    alterar_parametros(repositorio, modo_gravidade="soma")

    resultado = calcular_pontuacao_atendimento(
        criar_paciente(),
        criar_sintomas(3, 4),
        AGORA,
        agora=AGORA,
        repositorio=repositorio,
    )

    assert ParametrosPriorizacao is type(PARAMETROS_PADRAO)
    assert resultado.pontos_sintomas == 7


def test_servico_aceita_parametros_explicitos_para_testes() -> None:
    parametros = replace(PARAMETROS_PADRAO, modo_gravidade=ModoGravidade.MAIOR)

    resultado = calcular_pontuacao_atendimento(
        criar_paciente(),
        criar_sintomas(3, 8),
        AGORA,
        agora=AGORA,
        parametros=parametros,
        repositorio=RepositorioMemoria(),
    )

    assert resultado.pontos_sintomas == 8


def test_servico_ordena_fila_com_parametros_atuais() -> None:
    repositorio = RepositorioMemoria()
    alterar_parametros(
        repositorio,
        prioridade_legal_pontos=0,
        intervalo_bonus_min=1000,
    )
    itens = [
        criar_item_fila("servico-baixo", gravidades=(2,)),
        criar_item_fila("servico-alto", gravidades=(7,)),
    ]

    resultado = ordenar_fila_atendimentos_servico(
        itens,
        agora=AGORA,
        repositorio=repositorio,
    )

    assert ids_ordenados(resultado) == ["servico-alto", "servico-baixo"]


def test_servicos_de_priorizacao_importam_sem_reflex() -> None:
    import subprocess
    import sys

    script = """
import importlib.abc
import sys

class BloqueiaReflex:
    def find_spec(self, nome_completo, caminho=None, alvo=None):
        if nome_completo == "reflex" or nome_completo.startswith("reflex."):
            raise ModuleNotFoundError("Reflex não deve ser importado pela lógica pura")

sys.meta_path.insert(0, BloqueiaReflex())
import app.dominio.priorizacao
import app.servicos.priorizacao
"""
    processo = subprocess.run(
        [sys.executable, "-c", script],
        check=False,
        capture_output=True,
        text=True,
    )

    assert processo.returncode == 0, processo.stderr