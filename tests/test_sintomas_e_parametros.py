"""Testes do catálogo de sintomas e dos parâmetros administrativos."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timezone
import subprocess
import sys
from threading import Barrier

import pytest

from app.dados.repositorio import RepositorioMemoria
import app.dados.seed as seed
from app.dominio.modelos import (
    Atendimento,
    PerfilUsuario,
    Sintoma,
    Usuario,
    normalizar_nome_sintoma,
)
from app.dominio.parametros import (
    ModoGravidade,
    PARAMETROS_PADRAO,
    ParametrosPrioridade,
    alterar_parametros,
    ler_parametros,
)
from app.servicos.parametros_servico import (
    atualizar_parametros_servico,
    ler_parametros_servico,
    restaurar_parametros_servico,
)
from app.servicos.sintomas import (
    alterar_status_sintoma,
    cadastrar_sintoma,
    editar_sintoma,
    listar_sintomas,
)
from app.dominio.modelos import PerfilUsuario, Usuario


def test_modelos_de_sintoma_preservam_seed_e_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sintoma_posicional = Sintoma("sintoma-teste", "Dor fictícia", 1)

    assert sintoma_posicional.descricao is None
    assert sintoma_posicional.ativo is True

    monkeypatch.setattr(seed, "criar_hash_senha", lambda _senha: "hash-ficticio")
    repositorio = RepositorioMemoria()
    seed.carregar_seed(repositorio)

    sintomas = repositorio.listar("sintomas")
    assert len(sintomas) == 10
    assert all(sintoma.descricao is None for sintoma in sintomas)
    assert all(sintoma.ativo is True for sintoma in sintomas)


def test_modelo_parametros_inclui_exigencia_de_motivo_padrao() -> None:
    assert ParametrosPrioridade().exigir_motivo_rebaixamento is True


def test_validacao_normalizar_nome_sintoma_colapsa_espacos_e_ignora_caixa() -> None:
    assert normalizar_nome_sintoma("  Dor   Abdominal  ") == "dor abdominal"


@pytest.mark.parametrize(
    ("nome", "gravidade"),
    [
        ("", 1),
        ("   ", 1),
        ("Dor fictícia", 0),
        ("Dor fictícia", 11),
        ("Dor fictícia", True),
        ("Dor fictícia", 1.5),
    ],
)
def test_validacao_modelo_sintoma_rejeita_nome_ou_gravidade_invalidos(
    nome: str,
    gravidade: object,
) -> None:
    with pytest.raises(ValueError):
        Sintoma("sintoma-invalido", nome, gravidade)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("alteracoes", "trecho_mensagem"),
    [
        ({"idade_idoso": 12}, "idade do idoso"),
        ({"idade_crianca": 60}, "idade da criança"),
        ({"limite_alta": 5}, "limite alto"),
        ({"exigir_motivo_rebaixamento": 1}, "exigir_motivo_rebaixamento"),
    ],
)
def test_validacao_parametros_rejeita_inconsistencias_sem_alteracao_parcial(
    alteracoes: dict[str, object],
    trecho_mensagem: str,
) -> None:
    repositorio = RepositorioMemoria()
    anteriores = ler_parametros(repositorio)

    with pytest.raises(ValueError, match=trecho_mensagem):
        alterar_parametros(repositorio, **alteracoes)

    assert ler_parametros(repositorio) == anteriores


def test_parametros_preservam_modos_de_gravidade_existentes() -> None:
    repositorio = RepositorioMemoria()

    alterados = alterar_parametros(repositorio, modo_gravidade="media")

    assert alterados.modo_gravidade is ModoGravidade.MEDIA


def test_modelos_de_dominio_importam_sem_reflex() -> None:
    script = """
import importlib
import pkgutil
import sys

class BloqueiaReflex:
    def find_spec(self, nome_completo, caminho=None, alvo=None):
        if nome_completo == "reflex" or nome_completo.startswith("reflex."):
            raise ModuleNotFoundError("Reflex não deve ser importado pelo domínio")

sys.meta_path.insert(0, BloqueiaReflex())
import app.dominio

for modulo in pkgutil.iter_modules(app.dominio.__path__):
    importlib.import_module(f"app.dominio.{modulo.name}")
"""
    resultado = subprocess.run(
        [sys.executable, "-c", script],
        check=False,
        capture_output=True,
        text=True,
    )

    assert resultado.returncode == 0, resultado.stderr


def test_repositorio_lista_todos_e_filtra_sintomas_ativos() -> None:
    repositorio = RepositorioMemoria()
    ativo = Sintoma("sintoma-ativo", "Dor ativa", 2)
    inativo = Sintoma("sintoma-inativo", "Dor inativa", 3, ativo=False)
    repositorio.criar_sintoma(ativo)
    repositorio.criar_sintoma(inativo)

    assert {item.id for item in repositorio.listar_sintomas()} == {
        ativo.id,
        inativo.id,
    }
    assert [item.id for item in repositorio.listar_sintomas(apenas_ativos=True)] == [
        ativo.id,
    ]


def test_repositorio_impede_nome_duplicado_ao_criar_e_editar() -> None:
    repositorio = RepositorioMemoria()
    original = Sintoma("sintoma-1", "Dor abdominal", 3)
    outro = Sintoma("sintoma-2", "Febre", 2)
    repositorio.criar_sintoma(original)
    repositorio.criar_sintoma(outro)

    with pytest.raises(ValueError, match="Já existe um sintoma"):
        repositorio.criar_sintoma(Sintoma("sintoma-3", "  DOR   ABDOMINAL ", 4))

    outro.nome = " dor abdominal "
    with pytest.raises(ValueError, match="Já existe um sintoma"):
        repositorio.atualizar_sintoma(outro)

    assert repositorio.obter_sintoma(outro.id) == Sintoma("sintoma-2", "Febre", 2)


def test_repositorio_altera_status_sem_remover_referencia_historica() -> None:
    repositorio = RepositorioMemoria()
    sintoma = Sintoma("sintoma-historico", "Dor histórica", 4)
    atendimento = Atendimento(
        "atendimento-historico",
        "paciente-ficticio",
        datetime(2026, 11, 29, 10, 0),
        sintomas_ids=[sintoma.id],
    )
    repositorio.criar_sintoma(sintoma)
    repositorio.criar("atendimentos", atendimento)

    atualizado = repositorio.alterar_status_sintoma(sintoma.id, False)

    assert atualizado.ativo is False
    assert repositorio.obter_sintoma(sintoma.id) == atualizado
    assert repositorio.obter("atendimentos", atendimento.id) == atendimento


def test_repositorio_serializa_cadastros_concorrentes_de_nome_equivalente() -> None:
    repositorio = RepositorioMemoria()
    barreira = Barrier(8)

    def cadastrar(indice: int) -> bool:
        sintoma = Sintoma(
            f"sintoma-concorrente-{indice}",
            "Dor   aguda",
            4,
        )
        barreira.wait()
        try:
            repositorio.criar_sintoma(sintoma)
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=8) as executor:
        resultados = list(executor.map(cadastrar, range(8)))

    assert sum(resultados) == 1
    assert len(repositorio.listar_sintomas()) == 1


def test_repositorio_audita_criacao_edicao_e_status_de_sintoma() -> None:
    repositorio = RepositorioMemoria()
    agora = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
    sintoma = Sintoma("sintoma-auditado", "Dor fictícia", 4)

    criado = repositorio.criar_sintoma_auditado(
        sintoma,
        usuario_id="usuario-admin",
        agora=agora,
    )
    atualizado = repositorio.atualizar_sintoma_auditado(
        replace(criado, nome="Dor atualizada", gravidade=6, descricao="Descrição fictícia"),
        usuario_id="usuario-admin",
        agora=agora,
    )
    repositorio.alterar_status_sintoma_auditado(
        atualizado.id,
        False,
        usuario_id="usuario-admin",
        agora=agora,
    )

    registros = repositorio.listar("auditoria")
    assert [registro.acao for registro in registros] == [
        "sintoma_criado",
        "sintoma_atualizado",
        "sintoma_status_alterado",
    ]
    assert all(registro.usuario_id == "usuario-admin" for registro in registros)
    assert registros[1].detalhes == {
        "nome": "Dor atualizada",
        "gravidade": "6",
        "descricao": "Descrição fictícia",
    }
    assert registros[2].detalhes == {"ativo": "false"}
    assert "token" not in repr(registros).lower()
    assert "senha" not in repr(registros).lower()


def test_repositorio_audita_atualizacao_e_restauracao_de_parametros() -> None:
    repositorio = RepositorioMemoria()
    agora = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
    atualizados = replace(PARAMETROS_PADRAO, capacidade_fila=45)

    repositorio.salvar_parametros_auditados(
        atualizados,
        usuario_id="usuario-admin",
        agora=agora,
    )
    repositorio.salvar_parametros_auditados(
        PARAMETROS_PADRAO,
        usuario_id="usuario-admin",
        agora=agora,
        restaurando=True,
    )

    registros = repositorio.listar("auditoria")
    assert [registro.acao for registro in registros] == [
        "parametros_atualizados",
        "parametros_restaurados",
    ]
    assert registros[0].detalhes == {"capacidade_fila": "45"}
    assert registros[1].detalhes == {"capacidade_fila": "30"}
    assert repositorio.obter_configuracao(
        "parametros_prioridade",
        PARAMETROS_PADRAO,
    ) == PARAMETROS_PADRAO


def test_repositorio_reverte_mutacao_se_auditoria_falhar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repositorio = RepositorioMemoria()

    def falhar_auditoria(**_kwargs: object) -> None:
        raise RuntimeError("falha fictícia de auditoria")

    monkeypatch.setattr(repositorio, "_registrar_evento_operacao", falhar_auditoria)
    with pytest.raises(RuntimeError, match="falha fictícia"):
        repositorio.criar_sintoma_auditado(
            Sintoma("sintoma-sem-auditoria", "Dor fictícia", 3),
            usuario_id="usuario-admin",
            agora=datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc),
        )

    assert repositorio.listar_sintomas() == []
    assert repositorio.listar("auditoria") == []


def test_servico_parametros_le_e_atualiza_configuracao_auditada() -> None:
    repositorio = RepositorioMemoria()
    admin = Usuario("admin", "Admin Fictício", PerfilUsuario.ADMIN)
    agora = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)

    assert ler_parametros_servico(repositorio=repositorio) == PARAMETROS_PADRAO
    atualizados = atualizar_parametros_servico(
        admin,
        agora=agora,
        repositorio=repositorio,
        modo_gravidade="soma",
        capacidade_fila=45,
        exigir_motivo_rebaixamento=False,
    )

    assert atualizados.modo_gravidade is ModoGravidade.SOMA
    assert atualizados.capacidade_fila == 45
    assert atualizados.exigir_motivo_rebaixamento is False
    registro = repositorio.listar("auditoria")[0]
    assert registro.acao == "parametros_atualizados"
    assert registro.usuario_id == admin.id
    assert registro.detalhes == {
        "modo_gravidade": "soma",
        "capacidade_fila": "45",
        "exigir_motivo_rebaixamento": "false",
    }


@pytest.mark.parametrize(
    ("alteracoes", "trecho_mensagem"),
    [
        ({"limite_alta": 5}, "limite alto"),
        ({"intervalo_bonus_min": 0}, "intervalo"),
        ({"idade_idoso": 12}, "idade do idoso"),
        ({"tempo_sessao_min": 0}, "tempo_sessao_min"),
        ({"modo_gravidade": "desconhecido"}, "modo de gravidade"),
    ],
)
def test_servico_parametros_rejeita_invalidos_sem_salvar_parcialmente(
    alteracoes: dict[str, object],
    trecho_mensagem: str,
) -> None:
    repositorio = RepositorioMemoria()
    admin = Usuario("admin", "Admin Fictício", PerfilUsuario.ADMIN)
    parametros_anteriores = ler_parametros_servico(repositorio=repositorio)

    with pytest.raises(ValueError, match=trecho_mensagem):
        atualizar_parametros_servico(
            admin,
            repositorio=repositorio,
            capacidade_fila=40,
            **alteracoes,
        )

    assert ler_parametros_servico(repositorio=repositorio) == parametros_anteriores
    assert repositorio.listar("auditoria") == []


def test_servico_parametros_restringe_mutacao_e_restauracao_a_admin() -> None:
    repositorio = RepositorioMemoria()
    recepcao = Usuario("recepcao", "Recepção Fictícia", PerfilUsuario.RECEPCAO)
    medico = Usuario("medico", "Médico Fictício", PerfilUsuario.MEDICO)

    for usuario in (recepcao, medico):
        with pytest.raises(PermissionError):
            atualizar_parametros_servico(
                usuario,
                repositorio=repositorio,
                capacidade_fila=40,
            )
        with pytest.raises(PermissionError):
            restaurar_parametros_servico(usuario, repositorio=repositorio)

    assert ler_parametros_servico(repositorio=repositorio) == PARAMETROS_PADRAO
    assert [registro.acao for registro in repositorio.listar("auditoria")] == [
        "acesso_negado",
        "acesso_negado",
        "acesso_negado",
        "acesso_negado",
    ]


def test_servico_parametros_restaura_todos_os_defaults_e_audita() -> None:
    repositorio = RepositorioMemoria()
    admin = Usuario("admin", "Admin Fictício", PerfilUsuario.ADMIN)

    atualizar_parametros_servico(
        admin,
        repositorio=repositorio,
        capacidade_fila=45,
        exigir_motivo_rebaixamento=False,
    )
    restaurados = restaurar_parametros_servico(admin, repositorio=repositorio)

    assert restaurados == PARAMETROS_PADRAO
    assert ler_parametros_servico(repositorio=repositorio) == PARAMETROS_PADRAO
    registros = repositorio.listar("auditoria")
    assert [registro.acao for registro in registros] == [
        "parametros_atualizados",
        "parametros_restaurados",
    ]
    assert registros[1].detalhes == {
        "capacidade_fila": "30",
        "exigir_motivo_rebaixamento": "true",
    }


def test_admin_registra_pagina_dedicada_com_guarda_e_duas_areas() -> None:
    from app.app import app
    from app.componentes.layout import EstadoLayout
    from app.dominio.autorizacao import PERFIS_POR_ROTA
    from app.dominio.modelos import PerfilUsuario
    from app.paginas.admin import EstadoAdmin, admin

    pagina = next(
        pagina
        for pagina in app._unevaluated_pages.values()
        if pagina.route.strip("/") == "admin"
    )

    assert pagina.component is admin
    assert pagina.on_load.fn.__name__ == EstadoAdmin.verificar_sessao_admin.fn.__name__
    assert PERFIS_POR_ROTA["/admin"] == frozenset({PerfilUsuario.ADMIN})

    textos: list[str] = []
    pilha = [pagina.component()]
    while pilha:
        componente = pilha.pop()
        conteudo = getattr(getattr(componente, "contents", None), "_var_value", None)
        if isinstance(conteudo, str):
            textos.append(conteudo)
        filhos = getattr(componente, "children", [])
        if isinstance(filhos, list):
            pilha.extend(filhos)

    assert "Catálogo de Sintomas" in textos
    assert "Parâmetros de Priorização" in textos


def test_interface_admin_apresenta_formularios_e_acoes_esperadas() -> None:
    from app.paginas.admin import admin

    textos: list[str] = []
    pilha = [admin()]
    while pilha:
        componente = pilha.pop()
        conteudo = getattr(getattr(componente, "contents", None), "_var_value", None)
        if isinstance(conteudo, str):
            textos.append(conteudo)
        filhos = getattr(componente, "children", [])
        if isinstance(filhos, list):
            pilha.extend(filhos)

    assert {
        "Nome",
        "Gravidade (1–10)",
        "Descrição (opcional)",
        "Salvar sintoma",
        "Editar",
        "Modo de gravidade",
        "Exigir motivo de rebaixamento",
        "Salvar parâmetros",
        "Restaurar padrões",
    }.issubset(textos)


def test_interface_admin_mantem_estado_em_tipos_serializaveis() -> None:
    from typing import get_origin

    from app.paginas.admin import EstadoAdmin

    for tipo in EstadoAdmin.__annotations__.values():
        assert tipo in {str, bool} or get_origin(tipo) is list


def test_servico_sintomas_filtra_consulta_por_perfil() -> None:
    repositorio = RepositorioMemoria()
    repositorio.criar_sintoma(Sintoma("sintoma-ativo", "Ativo", 3))
    repositorio.criar_sintoma(Sintoma("sintoma-inativo", "Inativo", 4, ativo=False))
    admin = Usuario("admin", "Admin Fictício", PerfilUsuario.ADMIN)
    recepcao = Usuario("recepcao", "Recepção Fictícia", PerfilUsuario.RECEPCAO)
    medico = Usuario("medico", "Médico Fictício", PerfilUsuario.MEDICO)

    assert len(listar_sintomas(admin, repositorio=repositorio)) == 2
    assert [item.id for item in listar_sintomas(recepcao, repositorio=repositorio)] == [
        "sintoma-ativo",
    ]
    assert [item.id for item in listar_sintomas(medico, repositorio=repositorio)] == [
        "sintoma-ativo",
    ]


def test_servico_sintomas_admin_cadastra_edita_e_altera_status() -> None:
    repositorio = RepositorioMemoria()
    admin = Usuario("admin", "Admin Fictício", PerfilUsuario.ADMIN)

    criado = cadastrar_sintoma(
        admin,
        "  Dor   fictícia ",
        5,
        "Descrição fictícia",
        repositorio=repositorio,
    )
    assert criado.nome == "Dor fictícia"
    assert criado.ativo is True

    editado = editar_sintoma(
        admin,
        criado.id,
        "Dor atualizada",
        7,
        repositorio=repositorio,
    )
    assert editado.id == criado.id
    assert editado.gravidade == 7
    assert editado.ativo is True

    inativado = alterar_status_sintoma(
        admin,
        criado.id,
        False,
        repositorio=repositorio,
    )
    assert inativado.ativo is False
    assert [registro.acao for registro in repositorio.listar("auditoria")] == [
        "sintoma_criado",
        "sintoma_atualizado",
        "sintoma_status_alterado",
    ]


@pytest.mark.parametrize("perfil", [PerfilUsuario.RECEPCAO, PerfilUsuario.MEDICO])
def test_servico_sintomas_bloqueia_mutacoes_sem_admin(perfil: PerfilUsuario) -> None:
    repositorio = RepositorioMemoria()
    usuario = Usuario(f"usuario-{perfil.value}", "Pessoa Fictícia", perfil)

    with pytest.raises(PermissionError):
        cadastrar_sintoma(
            usuario,
            "Dor fictícia",
            4,
            repositorio=repositorio,
        )

    assert repositorio.listar_sintomas() == []
    assert [registro.acao for registro in repositorio.listar("auditoria")] == [
        "acesso_negado",
    ]