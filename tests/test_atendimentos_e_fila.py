"""Testes de abertura, fila e cancelamento de atendimentos."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from dataclasses import replace
from threading import Barrier

import pytest

from app.dados.repositorio import RepositorioMemoria
import app.dados.seed as seed
from app.dominio.modelos import (
    Atendimento,
    Paciente,
    PerfilUsuario,
    Sintoma,
    StatusAtendimento,
    Usuario,
)
from app.dominio.parametros import PARAMETROS_PADRAO, ParametrosPrioridade
from app.servicos.atendimentos import (
    abrir_atendimento,
    cancelar_atendimento,
    listar_fila_ordenada,
)


AGORA = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
CPF_FICTICIO = "90000000175"


def criar_paciente(
    identificador: str = "paciente-teste",
    *,
    nascimento: date = date(1990, 1, 1),
    gestante: bool = False,
    pcd: bool = False,
    lactante_ou_colo: bool = False,
) -> Paciente:
    cpf = "90000000175" if identificador in {"paciente-teste", "paciente-fila-1"} else "90000000256"
    return Paciente(
        identificador,
        "Paciente Fictício",
        cpf,
        f"PAC-{identificador}",
        nascimento,
        gestante=gestante,
        pcd=pcd,
        lactante_ou_colo=lactante_ou_colo,
    )


def criar_sintomas(*gravidades: int) -> list[Sintoma]:
    return [
        Sintoma(f"sintoma-{indice}", f"Sintoma fictício gravidade {gravidade}", gravidade)
        for indice, gravidade in enumerate(gravidades, 1)
    ]


def usuario(perfil: PerfilUsuario, *, ativo: bool = True) -> Usuario:
    return Usuario(
        f"usuario-{perfil.value}",
        f"Equipe {perfil.value}",
        perfil,
        ativo=ativo,
    )


def test_dominio_atendimento_preserva_campos_posicionais_e_novos_campos() -> None:
    chegada = datetime(2026, 11, 30, 11, 0, tzinfo=timezone.utc)
    atendimento = Atendimento(
        "atendimento-teste",
        "paciente-teste",
        chegada,
        ["sintoma-1"],
        StatusAtendimento.AGUARDANDO,
        5,
    )

    assert atendimento.criado_em == chegada
    assert atendimento.data_hora_chegada == chegada
    assert atendimento.status is StatusAtendimento.AGUARDANDO
    assert atendimento.pontuacao == 5
    assert atendimento.observacoes == ""
    assert atendimento.pontuacao_total is None


def test_dominio_atendimento_novos_campos_podem_ser_nomeados() -> None:
    atendimento = Atendimento(
        id="atendimento-nomeado",
        paciente_id="paciente-teste",
        data_hora_chegada=AGORA,
        sintomas_ids=["sintoma-1", "sintoma-2"],
        observacoes="Observação fictícia",
        status=StatusAtendimento.EM_ATENDIMENTO,
        data_hora_inicio=AGORA,
        usuario_abertura_id="usuario-recepcao",
        pontuacao_total=8,
        classificacao_risco="ALTA",
    )

    assert atendimento.criado_em == AGORA
    assert atendimento.data_hora_chegada == AGORA
    assert atendimento.observacoes == "Observação fictícia"
    assert atendimento.pontuacao_total == 8
    assert atendimento.pontuacao == 8
    assert atendimento.classificacao_risco == "ALTA"


def test_dominio_adiciona_status_concluido_sem_remover_legados() -> None:
    assert StatusAtendimento.CONCLUIDO.value == "concluido"
    assert StatusAtendimento.NAO_COMPARECEU.value == "nao_compareceu"


def test_repositorio_cria_obtem_lista_e_cancela_atendimento_auditado() -> None:
    repositorio = RepositorioMemoria()
    atendimento = Atendimento(
        id="atendimento-repositorio",
        paciente_id="paciente-teste",
        data_hora_chegada=AGORA,
        sintomas_ids=["sintoma-1"],
        usuario_abertura_id="usuario-recepcao",
        pontuacao_total=6,
        classificacao_risco="MEDIA",
    )

    criado = repositorio.criar_atendimento_auditado(
        atendimento,
        usuario_id="usuario-recepcao",
        agora=AGORA,
    )
    assert repositorio.obter_atendimento(criado.id) == criado
    assert repositorio.listar_atendimentos() == [criado]

    cancelado = repositorio.cancelar_atendimento_auditado(
        criado.id,
        motivo="Paciente deixou o local",
        usuario_id="usuario-recepcao",
        agora=AGORA + timedelta(minutes=5),
    )
    assert cancelado.status is StatusAtendimento.CANCELADO
    assert repositorio.obter_atendimento(criado.id).status is StatusAtendimento.CANCELADO


def test_repositorio_impede_atendimento_duplicado_e_excede_concorrente() -> None:
    repositorio = RepositorioMemoria()

    original = Atendimento(
        id="atendimento-original",
        paciente_id="paciente-teste",
        data_hora_chegada=AGORA,
        sintomas_ids=["sintoma-1"],
    )
    repositorio.criar_atendimento(original)

    with pytest.raises(ValueError, match="ativo"):
        repositorio.criar_atendimento(
            Atendimento(
                id="atendimento-duplicado",
                paciente_id="paciente-teste",
                data_hora_chegada=AGORA,
                sintomas_ids=["sintoma-2"],
            )
        )


def test_repositorio_serializa_aberturas_concorrentes_do_mesmo_paciente() -> None:
    repositorio = RepositorioMemoria()
    barreira = Barrier(8)

    def abrir(indice: int) -> bool:
        atendimento = Atendimento(
            id=f"atendimento-concorrente-{indice}",
            paciente_id="paciente-teste",
            data_hora_chegada=AGORA,
            sintomas_ids=[f"sintoma-{indice}"],
        )
        barreira.wait()
        try:
            repositorio.criar_atendimento(atendimento)
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=8) as executor:
        resultados = list(executor.map(abrir, range(8)))

    assert sum(resultados) == 1


def test_repositorio_reverte_criacao_se_auditoria_falhar(monkeypatch: pytest.MonkeyPatch) -> None:
    repositorio = RepositorioMemoria()

    def falhar_auditoria(**_kwargs: object) -> None:
        raise RuntimeError("falha fictícia de auditoria")

    monkeypatch.setattr(repositorio, "_registrar_evento_operacao", falhar_auditoria)
    with pytest.raises(RuntimeError, match="falha fictícia"):
        repositorio.criar_atendimento_auditado(
            Atendimento(
                id="atendimento-sem-auditoria",
                paciente_id="paciente-teste",
                data_hora_chegada=AGORA,
                sintomas_ids=["sintoma-1"],
            ),
            usuario_id="usuario-recepcao",
            agora=AGORA,
        )

    assert repositorio.listar_atendimentos() == []


def test_repositorio_reverte_cancelamento_se_auditoria_falhar(monkeypatch: pytest.MonkeyPatch) -> None:
    repositorio = RepositorioMemoria()
    criado = repositorio.criar_atendimento(
        Atendimento(
            id="atendimento-cancelamento-sem-auditoria",
            paciente_id="paciente-teste",
            data_hora_chegada=AGORA,
            sintomas_ids=["sintoma-1"],
        )
    )

    def falhar_auditoria(**_kwargs: object) -> None:
        raise RuntimeError("falha fictícia de auditoria")

    monkeypatch.setattr(repositorio, "_registrar_evento_operacao", falhar_auditoria)
    with pytest.raises(RuntimeError, match="falha fictícia"):
        repositorio.cancelar_atendimento_auditado(
            criado.id,
            motivo="Motivo fictício",
            usuario_id="usuario-recepcao",
            agora=AGORA,
        )

    assert repositorio.obter_atendimento(criado.id).status is StatusAtendimento.AGUARDANDO


def test_servico_abertura_valida_e_audita() -> None:
    repositorio = RepositorioMemoria()
    recepcao = usuario(PerfilUsuario.RECEPCAO)
    paciente = criar_paciente()
    sintomas = criar_sintomas(4, 7)
    repositorio.criar_paciente(paciente)
    for sintoma in sintomas:
        repositorio.criar_sintoma(sintoma)

    atendimento = abrir_atendimento(
        paciente.id,
        [sintoma.id for sintoma in sintomas],
        recepcao,
        observacoes="Observação fictícia",
        agora=AGORA,
        repositorio=repositorio,
    )

    assert atendimento.status is StatusAtendimento.AGUARDANDO
    assert atendimento.paciente_id == paciente.id
    assert atendimento.usuario_abertura_id == recepcao.id
    assert atendimento.observacoes == "Observação fictícia"
    assert atendimento.pontuacao_total is not None
    assert atendimento.classificacao_risco in {"ALTA", "MEDIA", "BAIXA"}
    registros = repositorio.listar("auditoria")
    assert registros[-1].acao == "atendimento_aberto"


def test_servico_abertura_bloqueia_sem_sintomas_sintoma_inativo_e_duplicidade() -> None:
    repositorio = RepositorioMemoria()
    recepcao = usuario(PerfilUsuario.RECEPCAO)
    paciente = criar_paciente()
    repositorio.criar_paciente(paciente)
    ativo = criar_sintomas(5)[0]
    inativo = replace(criar_sintomas(3)[0], id="sintoma-inativo", nome="Sintoma inativo fictício", ativo=False)
    repositorio.criar_sintoma(ativo)
    repositorio.criar_sintoma(inativo)

    with pytest.raises(ValueError, match="sintoma"):
        abrir_atendimento(paciente.id, [], recepcao, agora=AGORA, repositorio=repositorio)
    with pytest.raises(ValueError, match="ativo"):
        abrir_atendimento(paciente.id, [inativo.id], recepcao, agora=AGORA, repositorio=repositorio)

    abrir_atendimento(paciente.id, [ativo.id], recepcao, agora=AGORA, repositorio=repositorio)
    with pytest.raises(ValueError, match="ativo"):
        abrir_atendimento(paciente.id, [ativo.id], recepcao, agora=AGORA, repositorio=repositorio)


def test_servico_abertura_bloqueia_ao_atingir_capacidade() -> None:
    repositorio = RepositorioMemoria()
    recepcao = usuario(PerfilUsuario.RECEPCAO)
    repositorio.salvar_configuracao("parametros_prioridade", replace(PARAMETROS_PADRAO, capacidade_fila=1))
    paciente = criar_paciente()
    outro = replace(criar_paciente("paciente-outro"), cpf="90000000256")
    sintoma = criar_sintomas(5)[0]
    repositorio.criar_paciente(paciente)
    repositorio.criar_paciente(outro)
    repositorio.criar_sintoma(sintoma)

    abrir_atendimento(paciente.id, [sintoma.id], recepcao, agora=AGORA, repositorio=repositorio)
    with pytest.raises(ValueError, match="capacidade"):
        abrir_atendimento(outro.id, [sintoma.id], recepcao, agora=AGORA, repositorio=repositorio)


def test_servico_respeita_perfil_na_abertura_e_cancelamento() -> None:
    repositorio = RepositorioMemoria()
    medico = usuario(PerfilUsuario.MEDICO)
    paciente = criar_paciente()
    sintoma = criar_sintomas(5)[0]
    repositorio.criar_paciente(paciente)
    repositorio.criar_sintoma(sintoma)

    with pytest.raises(PermissionError):
        abrir_atendimento(paciente.id, [sintoma.id], medico, agora=AGORA, repositorio=repositorio)

    recepcao = usuario(PerfilUsuario.RECEPCAO)
    atendimento = abrir_atendimento(paciente.id, [sintoma.id], recepcao, agora=AGORA, repositorio=repositorio)
    with pytest.raises(PermissionError):
        cancelar_atendimento(atendimento.id, "Motivo fictício", medico, agora=AGORA, repositorio=repositorio)


def test_servico_cancelamento_exige_motivo_e_status_aguardando() -> None:
    repositorio = RepositorioMemoria()
    recepcao = usuario(PerfilUsuario.RECEPCAO)
    paciente = criar_paciente()
    sintoma = criar_sintomas(5)[0]
    repositorio.criar_paciente(paciente)
    repositorio.criar_sintoma(sintoma)
    atendimento = abrir_atendimento(paciente.id, [sintoma.id], recepcao, agora=AGORA, repositorio=repositorio)

    with pytest.raises(ValueError, match="motivo"):
        cancelar_atendimento(atendimento.id, "   ", recepcao, agora=AGORA, repositorio=repositorio)

    cancelado = cancelar_atendimento(
        atendimento.id,
        "Paciente deixou o local",
        recepcao,
        agora=AGORA + timedelta(minutes=5),
        repositorio=repositorio,
    )
    assert cancelado.status is StatusAtendimento.CANCELADO
    with pytest.raises(ValueError, match="AGUARDANDO"):
        cancelar_atendimento(atendimento.id, "Segundo cancelamento", recepcao, agora=AGORA, repositorio=repositorio)


def test_fila_ordenada_recalcula_e_retorna_detalhes() -> None:
    repositorio = RepositorioMemoria()
    recepcao = usuario(PerfilUsuario.RECEPCAO)
    paciente1 = criar_paciente("paciente-fila-1", gestante=True)
    paciente2 = criar_paciente("paciente-fila-2")
    sintoma1 = criar_sintomas(8)[0]
    sintoma2 = criar_sintomas(3)[0]
    sintoma1.id = "sintoma-fila-1"
    sintoma2.id = "sintoma-fila-2"
    for paciente in (paciente1, paciente2):
        repositorio.criar_paciente(paciente)
    repositorio.criar_sintoma(sintoma1)
    repositorio.criar_sintoma(sintoma2)

    primeiro = abrir_atendimento(
        paciente1.id,
        [sintoma1.id],
        recepcao,
        agora=AGORA - timedelta(minutes=60),
        repositorio=repositorio,
    )
    segundo = abrir_atendimento(
        paciente2.id,
        [sintoma2.id],
        recepcao,
        agora=AGORA - timedelta(minutes=10),
        repositorio=repositorio,
    )

    fila = listar_fila_ordenada(agora=AGORA, repositorio=repositorio)

    assert [item["posicao"] for item in fila] == [1, 2]
    assert all(item["atendimento"] in (primeiro, segundo) for item in fila)
    assert all(item["minutos_espera"] >= 0 for item in fila)
    assert all("pontuacao_total" in item for item in fila)
    assert all(item["classificacao_risco"] in {"ALTA", "MEDIA", "BAIXA"} for item in fila)


def test_seed_cria_tres_atendimentos_aguardando_e_idempotente(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(seed, "criar_hash_senha", lambda _senha: "hash-ficticio")
    repositorio = RepositorioMemoria()

    seed.carregar_seed(repositorio)
    primeira = repositorio.listar_atendimentos()
    seed.carregar_seed(repositorio)
    segunda = repositorio.listar_atendimentos()

    assert len(primeira) == 3
    assert len(segunda) == 3
    assert all(atendimento.status is StatusAtendimento.AGUARDANDO for atendimento in segunda)


def test_interface_recepcao_apresenta_textos_da_fila_e_abertura() -> None:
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

    assert {
        "Abrir Atendimento",
        "Fila de Espera Ordenada",
        "Observações (opcional)",
        "Cancelar",
        "Nenhum paciente selecionado",
        "Selecione o paciente:",
    }.issubset(textos)


def test_interface_estado_paciente_selecionado_e_tipos_serializaveis() -> None:
    from app.paginas.recepcao import EstadoRecepcao

    estado = EstadoRecepcao()
    assert estado.paciente_selecionado_nome == ""
    assert estado.atendimento_paciente_id == ""
