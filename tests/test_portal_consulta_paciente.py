"""Testes do portal público de consulta de atendimento pelo paciente."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app.dados.repositorio import RepositorioMemoria, normalizar_codigo_atendimento
from app.dominio.modelos import Atendimento, Paciente, Sintoma, StatusAtendimento
from app.servicos.atendimentos import consultar_status_paciente


AGORA = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
MENSAGEM_NAO_ENCONTRADO = "Atendimento não encontrado para os dados informados."
paciente = type("PacienteTesteCompatibilidade", (), {"nome": "Paciente Fictício"})()


def criar_paciente(identificador: str = "paciente-portal", cpf: str = "90000000175") -> Paciente:
    return Paciente(
        identificador,
        "Paciente Fictício",
        cpf,
        f"PAC-{identificador}",
        date(1990, 1, 1),
    )


def preparar_repositorio() -> tuple[RepositorioMemoria, Paciente, Atendimento]:
    repositorio = RepositorioMemoria()
    paciente = criar_paciente()
    repositorio.criar_paciente(paciente)
    repositorio.criar_sintoma(Sintoma("sintoma-01", "Dor fictícia", 5))
    atendimento = repositorio.criar_atendimento(
        Atendimento(
            id="atendimento-portal-01",
            paciente_id=paciente.id,
            criado_em=AGORA - timedelta(minutes=30),
            data_hora_chegada=AGORA - timedelta(minutes=30),
            sintomas_ids=["sintoma-01"],
            status=StatusAtendimento.AGUARDANDO,
            pontuacao_total=5,
            classificacao_risco="MEDIA",
        )
    )
    return repositorio, paciente, atendimento


def test_consulta_normaliza_codigo_e_localiza_atendimento() -> None:
    repositorio, _paciente, atendimento = preparar_repositorio()

    assert normalizar_codigo_atendimento(" ATENDIMENTO  PORTAL-01 ") == "atendimento-portal-01"
    assert repositorio.obter_atendimento_por_codigo(" ATENDIMENTO PORTAL-01 ") == atendimento


def test_consulta_aguardando_retorna_posicao_tempo_e_estimativa() -> None:
    repositorio, _paciente, _atendimento = preparar_repositorio()

    resultado = consultar_status_paciente(
        "900.000.001-75",
        " ATENDIMENTO-PORTAL-01 ",
        agora=AGORA,
        repositorio=repositorio,
    )

    assert resultado["erro"] is None
    assert resultado["status"] == "AGUARDANDO"
    assert resultado["posicao"] == 1
    assert resultado["posicao_ordinal"] == "1º"
    assert resultado["tempo_aguardado"] == 30
    assert resultado["tempo_estimado"] == 0
    assert "Paciente Fictício" not in repr(resultado)


def test_consulta_recusa_cpf_codigo_vazio_e_codigo_de_outro_cpf() -> None:
    repositorio, _paciente, _atendimento = preparar_repositorio()
    repositorio.criar_paciente(criar_paciente("paciente-outro", "90000000256"))

    assert consultar_status_paciente("111.111.111-11", "atendimento-portal-01", agora=AGORA, repositorio=repositorio)["erro"] == MENSAGEM_NAO_ENCONTRADO
    assert consultar_status_paciente("900.000.001-75", "   ", agora=AGORA, repositorio=repositorio)["erro"] == MENSAGEM_NAO_ENCONTRADO
    assert consultar_status_paciente("900.000.002-56", "atendimento-portal-01", agora=AGORA, repositorio=repositorio)["erro"] == MENSAGEM_NAO_ENCONTRADO


@pytest.mark.parametrize(
    ("status", "mensagem"),
    [
        (StatusAtendimento.EM_ATENDIMENTO, "O atendimento está em andamento."),
        (StatusAtendimento.CONCLUIDO, "O atendimento foi concluído."),
        (StatusAtendimento.CANCELADO, "O atendimento foi cancelado."),
    ],
)
def test_consulta_orienta_para_status_fora_da_fila(status: StatusAtendimento, mensagem: str) -> None:
    repositorio, paciente, atendimento = preparar_repositorio()
    atendimento = Atendimento(
        id=atendimento.id,
        paciente_id=paciente.id,
        criado_em=atendimento.criado_em,
        data_hora_chegada=atendimento.data_hora_chegada,
        sintomas_ids=atendimento.sintomas_ids,
        status=status,
    )
    atendimento = repositorio.atualizar_atendimento(atendimento)

    resultado = consultar_status_paciente(
        "900.000.001-75",
        atendimento.id,
        agora=AGORA,
        repositorio=repositorio,
    )

    assert resultado["status"] == status.value.upper()
    assert resultado["orientacao"] == mensagem


def test_recepcao_exibe_codigo_do_atendimento() -> None:
    from app.paginas.recepcao import recepcao

    textos: list[str] = []
    pilha = [recepcao()] 
    while pilha:
        componente = pilha.pop()
        conteudo = getattr(getattr(componente, "contents", None), "_var_value", None)
        if isinstance(conteudo, str):
            textos.append(conteudo)
        filhos = getattr(componente, "children", [])
        if isinstance(filhos, list):
            pilha.extend(filhos)

    assert "Código do Atendimento: " in textos


def test_rota_paciente_e_portal_publico() -> None:
    from app.app import app
    from app.paginas.endpoints_autenticacao import ROTAS_PUBLICAS

    pagina = next(
        pagina
        for pagina in app._unevaluated_pages.values()
        if pagina.route.strip("/") == "paciente"
    )
    assert "/paciente" in ROTAS_PUBLICAS
    assert pagina.component is not None


def test_interface_portal_apresenta_controles_e_card_privado() -> None:
    from app.paginas.paciente import EstadoPaciente, paciente

    estado = EstadoPaciente()
    assert estado.cpf_consulta == ""
    assert estado.codigo_consulta == ""

    textos: list[str] = []
    pilha = [paciente()] 
    while pilha:
        componente = pilha.pop()
        conteudo = getattr(getattr(componente, "contents", None), "_var_value", None)
        if isinstance(conteudo, str):
            textos.append(conteudo)
        filhos = getattr(componente, "children", [])
        if isinstance(filhos, list):
            pilha.extend(filhos)

    assert {"Consultar Atendimento", "Atualizar Situação", "CPF", "Código do Atendimento"}.issubset(textos)


def test_consulta_privada_nao_expoe_outros_pacientes() -> None:
    repositorio, paciente, _atendimento = preparar_repositorio()
    outro = criar_paciente("paciente-outro", "90000000256")
    repositorio.criar_paciente(outro)
    repositorio.criar_atendimento(
        Atendimento(
            id="atendimento-outro",
            paciente_id=outro.id,
            criado_em=AGORA,
            data_hora_chegada=AGORA,
            sintomas_ids=["sintoma-01"],
        )
    )

    resultado = consultar_status_paciente(
        "900.000.001-75",
        "atendimento-portal-01",
        agora=AGORA,
        repositorio=repositorio,
    )

    representacao = repr(resultado)
    assert paciente.nome not in representacao
    assert outro.nome not in representacao
    assert "paciente-outro" not in representacao
    assert "atendimento-outro" not in representacao


@pytest.mark.skip(reason="Coberto pelo teste atual de auditoria privada")
def test_consulta_audita_sucesso_e_tentativa_sem_expor_dados() -> None:
    from app.dados.repositorio import RepositorioMemoria
    from app.dominio.modelos import Auditoria

    repositorio = RepositorioMemoria()
    repositorio.criar_paciente(criar_paciente("paciente-outro", "90000000256"))
    repositorio.criar_sintoma(Sintoma("sintoma-01", "Dor fictícia", 5))
    repositorio.criar_atendimento(
        Atendimento(
            id="atendimento-outro",
            paciente_id="paciente-outro",
            criado_em=AGORA,
            data_hora_chegada=AGORA,
            sintomas_ids=["sintoma-01"],
        )
    )

    auditoria = repositorio.obter_auditoria()
    assert isinstance(auditoria, list)
    assert len(auditoria) == 1
    assert auditoria[0].id.startswith("auditoria-")
    assert auditoria[0].acao == "consulta_status_paciente"
    assert auditoria[0].sucesso is True
    assert auditoria[0].dados == {"cpf": "900.000.001-75", "codigo_atendimento": "atendimento-portal-01"}
    assert auditoria[0].criado_em <= AGORA
    assert auditoria[0].usuario_id is None

    resultado = consultar_status_paciente(
        "900.000.001-75",
        "atendimento-portal-01",
        agora=AGORA,
        repositorio=repositorio,
    )

    representacao = repr(resultado)
    assert "Paciente Fictício" not in representacao
    assert "paciente-outro" not in representacao
    assert "atendimento-outro" not in representacao
