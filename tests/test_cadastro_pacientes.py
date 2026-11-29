"""Testes de cadastro, CPF e consulta de pacientes."""

from datetime import date, datetime
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier

import pytest

from app.dados.repositorio import RepositorioMemoria
import app.dados.seed as seed
from app.dominio.cpf import formatar_cpf, sanitizar_cpf, validar_cpf
from app.dominio.modelos import Paciente, PerfilUsuario, Usuario
from app.dominio.parametros import PARAMETROS_PADRAO, ParametrosPrioridade
from app.dominio.pacientes import (
    calcular_idade,
    classificar_prioridades_etarias,
    validar_dados_demograficos,
)
from app.servicos.pacientes import (
    atualizar_paciente,
    buscar_pacientes,
    cadastrar_paciente,
    consultar_paciente_por_cpf,
    consultar_paciente_por_id,
)


CPF_VALIDO_FICTICIO = "90000000175"


def test_cpf_valido_sanitiza_e_formata_com_ou_sem_mascara() -> None:
    assert validar_cpf(CPF_VALIDO_FICTICIO)
    assert sanitizar_cpf("900.000.001-75") == CPF_VALIDO_FICTICIO
    assert sanitizar_cpf(CPF_VALIDO_FICTICIO) == CPF_VALIDO_FICTICIO
    assert formatar_cpf(CPF_VALIDO_FICTICIO) == "900.000.001-75"
    assert formatar_cpf("900.000.001-75") == "900.000.001-75"


@pytest.mark.parametrize(
    "cpf",
    [
        "9000000017",
        "900000001750",
        "90000000174",
        "111.111.111-11",
        "900.000.001-7x",
        "９０００００００１７５",
    ],
)
def test_cpf_invalido_e_rejeitado(cpf: str) -> None:
    assert not validar_cpf(cpf)


@pytest.mark.parametrize(
    "cpf",
    ["123", "90000000174", "11111111111", "９０００００００１７５"],
)
def test_formatacao_cpf_invalido_e_recusada(cpf: str) -> None:
    with pytest.raises(ValueError):
        formatar_cpf(cpf)


def test_paciente_preserva_construtor_posicional_e_novas_condicoes() -> None:
    paciente = Paciente(
        "paciente-teste",
        "Pessoa Fictícia",
        CPF_VALIDO_FICTICIO,
        "PAC-9999",
        date(1980, 1, 1),
        True,
    )

    assert paciente.gestante is True
    assert paciente.telefone == ""
    assert paciente.pcd is False
    assert paciente.lactante_ou_colo is False


def test_validar_dados_demograficos_normaliza_nome_e_recusa_nascimento_futuro() -> None:
    referencia = date(2026, 11, 29)

    assert validar_dados_demograficos(
        "  Pessoa   Fictícia ",
        date(1990, 3, 10),
        data_referencia=referencia,
    ) == "Pessoa Fictícia"
    with pytest.raises(ValueError, match="data de nascimento"):
        validar_dados_demograficos(
            "Pessoa Fictícia",
            date(2026, 11, 30),
            data_referencia=referencia,
        )
    with pytest.raises(ValueError, match="nome"):
        validar_dados_demograficos("   ", date(1990, 1, 1), data_referencia=referencia)


def test_calcular_idade_considera_aniversario_na_data_de_referencia() -> None:
    nascimento = date(1980, 11, 30)

    assert calcular_idade(nascimento, data_referencia=date(2026, 11, 29)) == 45
    assert calcular_idade(nascimento, data_referencia=date(2026, 11, 30)) == 46


@pytest.mark.parametrize(
    ("nascimento", "esperado_idoso", "esperado_crianca"),
    [
        (date(1966, 11, 29), True, False),
        (date(2014, 11, 29), False, True),
        (date(1990, 11, 29), False, False),
    ],
)
def test_classificar_idoso_e_crianca_usa_parametros(
    nascimento: date,
    esperado_idoso: bool,
    esperado_crianca: bool,
) -> None:
    paciente = Paciente(
        "paciente-classificacao",
        "Pessoa Fictícia",
        CPF_VALIDO_FICTICIO,
        "PAC-9998",
        nascimento,
    )
    classificacao = classificar_prioridades_etarias(
        paciente,
        PARAMETROS_PADRAO,
        data_referencia=date(2026, 11, 29),
    )

    assert classificacao["idoso"] is esperado_idoso
    assert classificacao["crianca"] is esperado_crianca


def test_classificar_idade_respeita_limites_configuraveis() -> None:
    paciente = Paciente(
        "paciente-limites",
        "Pessoa Fictícia",
        CPF_VALIDO_FICTICIO,
        "PAC-9997",
        date(2008, 11, 29),
    )
    parametros = ParametrosPrioridade(idade_idoso=50, idade_crianca=5)
    classificacao = classificar_prioridades_etarias(
        paciente,
        parametros,
        data_referencia=date(2026, 11, 29),
    )

    assert classificacao == {"idoso": False, "crianca": False}


def test_repositorio_cria_busca_e_edita_paciente_preservando_identificadores() -> None:
    repositorio = RepositorioMemoria()
    paciente = Paciente(
        "paciente-repositorio",
        "Pessoa Fictícia",
        CPF_VALIDO_FICTICIO,
        "PAC-1001",
        date(1990, 3, 10),
    )
    repositorio.criar_paciente(paciente)

    assert repositorio.obter_paciente(paciente.id) == paciente
    assert repositorio.obter_paciente_por_cpf("900.000.001-75") == paciente
    assert repositorio.buscar_pacientes_por_nome("PESSOA FICT") == [paciente]

    editado = replace(
        paciente,
        nome="Nome Atualizado",
        cpf="90000000256",
        numero_paciente="PAC-9999",
        telefone="11999990000",
    )
    salvo = repositorio.atualizar_paciente(editado)

    assert salvo.nome == "Nome Atualizado"
    assert salvo.telefone == "11999990000"
    assert salvo.cpf == CPF_VALIDO_FICTICIO
    assert salvo.numero_paciente == "PAC-1001"


def test_repositorio_recusa_cpf_duplicado_apos_sanitizacao() -> None:
    repositorio = RepositorioMemoria()
    original = Paciente(
        "paciente-original",
        "Pessoa Original",
        CPF_VALIDO_FICTICIO,
        "PAC-1001",
        date(1990, 3, 10),
    )
    repositorio.criar_paciente(original)
    duplicado = Paciente(
        "paciente-duplicado",
        "Pessoa Duplicada",
        "900.000.001-75",
        "PAC-1002",
        date(1992, 4, 12),
    )

    with pytest.raises(ValueError, match="CPF"):
        repositorio.criar_paciente(duplicado)

    assert repositorio.listar_pacientes() == [original]


def test_repositorio_serializa_cadastros_concorrentes_de_mesmo_cpf() -> None:
    repositorio = RepositorioMemoria()
    barreira = Barrier(8)

    def cadastrar(indice: int) -> bool:
        paciente = Paciente(
            f"paciente-concorrente-{indice}",
            f"Pessoa {indice}",
            CPF_VALIDO_FICTICIO,
            f"PAC-{indice}",
            date(1990, 1, 1),
        )
        barreira.wait()
        try:
            repositorio.criar_paciente(paciente)
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=8) as executor:
        resultados = list(executor.map(cadastrar, range(8)))

    assert sum(resultados) == 1
    assert len(repositorio.listar_pacientes()) == 1


def test_repositorio_serializa_atualizacoes_sem_alterar_cpf_ou_numero() -> None:
    repositorio = RepositorioMemoria()
    original = Paciente(
        "paciente-edicao-concorrente",
        "Pessoa Original",
        CPF_VALIDO_FICTICIO,
        "PAC-1001",
        date(1990, 3, 10),
    )
    repositorio.criar_paciente(original)
    barreira = Barrier(8)

    def atualizar(indice: int) -> Paciente:
        paciente = replace(
            original,
            nome=f"Pessoa Atualizada {indice}",
            cpf="90000000256",
            numero_paciente=f"PAC-{indice}",
        )
        barreira.wait()
        return repositorio.atualizar_paciente(paciente)

    with ThreadPoolExecutor(max_workers=8) as executor:
        atualizados = list(executor.map(atualizar, range(8)))

    final = repositorio.obter_paciente(original.id)
    assert final is not None
    assert final.nome in {paciente.nome for paciente in atualizados}
    assert final.cpf == CPF_VALIDO_FICTICIO
    assert final.numero_paciente == "PAC-1001"


def test_repositorio_audita_criacao_e_edicao_sem_valores_pessoais() -> None:
    repositorio = RepositorioMemoria()
    paciente = Paciente(
        "paciente-auditado",
        "Pessoa Fictícia",
        CPF_VALIDO_FICTICIO,
        "PAC-1001",
        date(1990, 3, 10),
        telefone="11999990000",
    )
    criado = repositorio.criar_paciente_auditado(
        paciente,
        usuario_id="usuario-recepcao",
        agora=datetime(2026, 11, 29, 12, 0),
    )
    repositorio.atualizar_paciente_auditado(
        replace(criado, nome="Nome Alterado", pcd=True),
        usuario_id="usuario-admin",
        agora=datetime(2026, 11, 29, 12, 5),
    )

    registros = repositorio.listar("auditoria")
    assert [registro.acao for registro in registros] == [
        "paciente_criado",
        "paciente_atualizado",
    ]
    assert [registro.usuario_id for registro in registros] == [
        "usuario-recepcao",
        "usuario-admin",
    ]
    assert registros[0].entidade_id == paciente.id
    assert registros[0].detalhes == {
        "nome": "informado",
        "data_nascimento": "informado",
        "telefone": "informado",
        "gestante": "informado",
        "pcd": "informado",
        "lactante_ou_colo": "informado",
    }
    assert registros[1].detalhes == {"nome": "alterado", "pcd": "alterado"}
    assert CPF_VALIDO_FICTICIO not in repr(registros)
    assert "11999990000" not in repr(registros)


def test_repositorio_reverte_cadastro_se_auditoria_falhar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repositorio = RepositorioMemoria()

    def falhar_auditoria(**_kwargs: object) -> None:
        raise RuntimeError("falha fictícia de auditoria")

    monkeypatch.setattr(repositorio, "_registrar_evento_operacao", falhar_auditoria)
    with pytest.raises(RuntimeError, match="falha fictícia"):
        repositorio.criar_paciente_auditado(
            Paciente(
                "paciente-sem-auditoria",
                "Pessoa Fictícia",
                CPF_VALIDO_FICTICIO,
                "PAC-1001",
                date(1990, 3, 10),
            ),
            usuario_id="usuario-admin",
            agora=datetime(2026, 11, 29, 12, 0),
        )

    assert repositorio.listar_pacientes() == []
    assert repositorio.listar("auditoria") == []


def test_repositorio_reverte_edicao_se_auditoria_falhar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repositorio = RepositorioMemoria()
    original = Paciente(
        "paciente-sem-auditoria-edicao",
        "Pessoa Original",
        CPF_VALIDO_FICTICIO,
        "PAC-1001",
        date(1990, 3, 10),
    )
    repositorio.criar_paciente(original)

    def falhar_auditoria(**_kwargs: object) -> None:
        raise RuntimeError("falha fictícia de auditoria")

    monkeypatch.setattr(repositorio, "_registrar_evento_operacao", falhar_auditoria)
    with pytest.raises(RuntimeError, match="falha fictícia"):
        repositorio.atualizar_paciente_auditado(
            replace(original, nome="Nome não salvo"),
            usuario_id="usuario-admin",
            agora=datetime(2026, 11, 29, 12, 0),
        )

    assert repositorio.obter_paciente(original.id) == original
    assert repositorio.listar("auditoria") == []


def test_servico_cadastra_e_edita_paciente_com_auditoria() -> None:
    repositorio = RepositorioMemoria()
    recepcao = Usuario("usuario-recepcao", "Recepção Fictícia", PerfilUsuario.RECEPCAO)
    admin = Usuario("usuario-admin", "Admin Fictício", PerfilUsuario.ADMIN)

    criado = cadastrar_paciente(
        recepcao,
        "Pessoa Fictícia",
        "900.000.001-75",
        date(1990, 3, 10),
        telefone=" 11999990000 ",
        gestante=True,
        repositorio=repositorio,
        agora=datetime(2026, 11, 29, 12, 0),
    )
    editado = atualizar_paciente(
        admin,
        criado.id,
        "Nome Atualizado",
        date(1990, 3, 10),
        telefone="11988880000",
        pcd=True,
        repositorio=repositorio,
        agora=datetime(2026, 11, 29, 12, 5),
    )

    assert criado.cpf == CPF_VALIDO_FICTICIO
    assert criado.numero_paciente.startswith("PAC-")
    assert criado.telefone == "11999990000"
    assert editado.cpf == criado.cpf
    assert editado.numero_paciente == criado.numero_paciente
    assert editado.gestante is True
    assert editado.pcd is True
    assert [evento.usuario_id for evento in repositorio.listar("auditoria")] == [
        recepcao.id,
        admin.id,
    ]


def test_servico_recusa_cpf_duplicado_e_nao_altera_pacientes() -> None:
    repositorio = RepositorioMemoria()
    admin = Usuario("usuario-admin", "Admin Fictício", PerfilUsuario.ADMIN)
    paciente = cadastrar_paciente(
        admin,
        "Pessoa Original",
        CPF_VALIDO_FICTICIO,
        date(1990, 3, 10),
        repositorio=repositorio,
    )

    with pytest.raises(ValueError, match="CPF"):
        cadastrar_paciente(
            admin,
            "Pessoa Duplicada",
            "900.000.001-75",
            date(1992, 4, 12),
            repositorio=repositorio,
        )

    assert repositorio.listar_pacientes() == [paciente]
    assert [evento.acao for evento in repositorio.listar("auditoria")] == [
        "paciente_criado",
    ]


@pytest.mark.parametrize(
    ("nome", "cpf", "nascimento"),
    [
        ("Pessoa Válida", "90000000174", date(1990, 1, 1)),
        ("   ", CPF_VALIDO_FICTICIO, date(1990, 1, 1)),
        ("Pessoa Válida", CPF_VALIDO_FICTICIO, date(2026, 11, 30)),
    ],
)
def test_servico_recusa_dados_invalidos_sem_mutacao(
    nome: str,
    cpf: str,
    nascimento: date,
) -> None:
    repositorio = RepositorioMemoria()
    admin = Usuario("usuario-admin", "Admin Fictício", PerfilUsuario.ADMIN)

    with pytest.raises(ValueError):
        cadastrar_paciente(
            admin,
            nome,
            cpf,
            nascimento,
            repositorio=repositorio,
            agora=datetime(2026, 11, 29, 12, 0),
        )

    assert repositorio.listar_pacientes() == []
    assert repositorio.listar("auditoria") == []


def test_servico_valida_nascimento_contra_data_da_operacao() -> None:
    repositorio = RepositorioMemoria()
    admin = Usuario("usuario-admin", "Admin Fictício", PerfilUsuario.ADMIN)

    with pytest.raises(ValueError, match="futuro"):
        cadastrar_paciente(
            admin,
            "Pessoa Fictícia",
            CPF_VALIDO_FICTICIO,
            date(2021, 1, 1),
            repositorio=repositorio,
            agora=datetime(2020, 12, 31, 23, 59),
        )

    assert repositorio.listar_pacientes() == []
    assert repositorio.listar("auditoria") == []


def test_servico_recusa_perfis_nao_autorizados_antes_de_mutar() -> None:
    repositorio = RepositorioMemoria()
    medico = Usuario("usuario-medico", "Médico Fictício", PerfilUsuario.MEDICO)
    recepcao_inativa = Usuario(
        "usuario-inativo",
        "Recepção Inativa",
        PerfilUsuario.RECEPCAO,
        ativo=False,
    )

    for usuario in (medico, recepcao_inativa):
        with pytest.raises(PermissionError):
            cadastrar_paciente(
                usuario,
                "Pessoa Fictícia",
                CPF_VALIDO_FICTICIO,
                date(1990, 3, 10),
                repositorio=repositorio,
            )

    assert repositorio.listar_pacientes() == []
    assert [evento.acao for evento in repositorio.listar("auditoria")] == [
        "acesso_negado",
        "acesso_negado",
    ]


def test_servico_busca_por_nome_cpf_e_identificador() -> None:
    repositorio = RepositorioMemoria()
    admin = Usuario("usuario-admin", "Admin Fictício", PerfilUsuario.ADMIN)
    medico = Usuario("usuario-medico", "Médico Fictício", PerfilUsuario.MEDICO)
    paciente = cadastrar_paciente(
        admin,
        "Ana Pessoa Fictícia",
        CPF_VALIDO_FICTICIO,
        date(1990, 3, 10),
        repositorio=repositorio,
    )

    assert buscar_pacientes(medico, "PESSOA FICT", repositorio=repositorio) == [paciente]
    assert buscar_pacientes(medico, "90000000175", repositorio=repositorio) == [paciente]
    assert buscar_pacientes(medico, "900.000.001-75", repositorio=repositorio) == [paciente]
    assert buscar_pacientes(medico, paciente.id, repositorio=repositorio) == [paciente]
    assert consultar_paciente_por_id(
        medico,
        paciente.id,
        repositorio=repositorio,
    ) == paciente
    assert consultar_paciente_por_cpf(
        medico,
        "900.000.001-75",
        repositorio=repositorio,
    ) == paciente
    assert buscar_pacientes(medico, "sem resultado", repositorio=repositorio) == []


def test_servico_consulta_informa_paciente_inexistente_e_recusa_perfil() -> None:
    repositorio = RepositorioMemoria()
    medico = Usuario("usuario-medico", "Médico Fictício", PerfilUsuario.MEDICO)
    paciente = Usuario("usuario-paciente", "Paciente Fictício", PerfilUsuario.PACIENTE)

    with pytest.raises(ValueError, match="não existe"):
        consultar_paciente_por_id(medico, "paciente-inexistente", repositorio=repositorio)
    with pytest.raises(ValueError, match="não existe"):
        consultar_paciente_por_cpf(medico, CPF_VALIDO_FICTICIO, repositorio=repositorio)
    with pytest.raises(PermissionError):
        buscar_pacientes(paciente, "Pessoa", repositorio=repositorio)

    assert [evento.acao for evento in repositorio.listar("auditoria")] == [
        "acesso_negado",
    ]


def test_seed_mantem_seis_pacientes_validos_com_casos_de_prioridade(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(seed, "criar_hash_senha", lambda _senha: "hash-ficticio")
    repositorio = RepositorioMemoria()

    seed.carregar_seed(repositorio)
    pacientes = repositorio.listar_pacientes()
    por_id = {paciente.id: paciente for paciente in pacientes}

    assert len(pacientes) == 6
    assert all(validar_cpf(paciente.cpf) for paciente in pacientes)
    assert all(paciente.cpf.isdigit() for paciente in pacientes)
    assert classificar_prioridades_etarias(
        por_id["paciente-01"],
        PARAMETROS_PADRAO,
        data_referencia=date(2026, 11, 29),
    )["idoso"]
    assert por_id["paciente-02"].gestante is True
    assert classificar_prioridades_etarias(
        por_id["paciente-03"],
        PARAMETROS_PADRAO,
        data_referencia=date(2026, 11, 29),
    )["crianca"]
    adulto = por_id["paciente-04"]
    assert classificar_prioridades_etarias(
        adulto,
        PARAMETROS_PADRAO,
        data_referencia=date(2026, 11, 29),
    ) == {"idoso": False, "crianca": False}
    assert not any((adulto.gestante, adulto.pcd, adulto.lactante_ou_colo))


def test_seed_idempotente_nao_duplica_ou_substitui_pacientes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(seed, "criar_hash_senha", lambda _senha: "hash-ficticio")
    repositorio = RepositorioMemoria()
    seed.carregar_seed(repositorio)
    paciente = repositorio.obter_paciente("paciente-04")
    assert paciente is not None
    paciente.nome = "Nome preservado"
    repositorio.atualizar("pacientes", paciente.id, paciente)

    seed.carregar_seed(repositorio)

    assert len(repositorio.listar_pacientes()) == 6
    assert repositorio.obter_paciente("paciente-04").nome == "Nome preservado"


def test_pagina_recepcao_registra_componente_e_guardas_proprias() -> None:
    from app.app import app
    from app.dominio.autorizacao import PERFIS_POR_ROTA
    from app.paginas.recepcao import EstadoRecepcao, recepcao

    pagina = next(
        pagina
        for pagina in app._unevaluated_pages.values()
        if pagina.route.strip("/") == "recepcao"
    )

    assert pagina.component is recepcao
    assert pagina.on_load.fn.__name__ == EstadoRecepcao.verificar_sessao_recepcao.fn.__name__
    assert PERFIS_POR_ROTA["/recepcao"] == frozenset({PerfilUsuario.RECEPCAO})


def test_interface_pacientes_apresenta_formulario_busca_lista_e_condicoes() -> None:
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
        "Gestão de Pacientes",
        "Nome",
        "CPF",
        "Data de nascimento",
        "Telefone",
        "Gestante",
        "Pessoa com deficiência (PcD)",
        "Lactante ou com criança de colo",
        "Buscar",
        "Editar",
        "Nenhum paciente encontrado.",
    }.issubset(textos)


def test_interface_estado_pacientes_mantem_tipos_serializaveis_e_eventos() -> None:
    from typing import get_origin

    from app.paginas.recepcao import EstadoPacientes, EstadoRecepcao

    for tipo in EstadoPacientes.__annotations__.values():
        assert tipo in {str, bool} or get_origin(tipo) is list
    assert callable(EstadoRecepcao.salvar_paciente)
    assert callable(EstadoRecepcao.buscar_registros_pacientes)
    assert callable(EstadoRecepcao.selecionar_paciente)