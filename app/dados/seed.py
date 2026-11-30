"""Carga idempotente de exemplos fictícios para desenvolvimento."""

from datetime import date, datetime, timedelta, timezone
from typing import TYPE_CHECKING

from app.dominio.modelos import Atendimento, Paciente, PerfilUsuario, Sintoma, StatusAtendimento, Usuario
from app.servicos.autenticacao import criar_hash_senha

if TYPE_CHECKING:
    from app.dados.repositorio import RepositorioMemoria


def _calcular_digito_cpf(base: str) -> str:
    soma = sum(int(digito) * peso for digito, peso in zip(base, range(len(base) + 1, 1, -1)))
    resto = (soma * 10) % 11
    return "0" if resto == 10 else str(resto)


def _gerar_cpf_ficticio(base: str) -> str:
    primeiro_digito = _calcular_digito_cpf(base)
    segundo_digito = _calcular_digito_cpf(base + primeiro_digito)
    return base + primeiro_digito + segundo_digito


def carregar_seed(repositorio: "RepositorioMemoria | None" = None) -> None:
    """Insere o conjunto inicial sem duplicar registros existentes."""

    if repositorio is None:
        from app.dados.repositorio import obter_repositorio

        repositorio = obter_repositorio()

    usuarios = (
        (
            "usuario-admin",
            "Administração Fictícia",
            PerfilUsuario.ADMIN,
            "admin@example.test",
            "DemoAdmin-02!",
        ),
        (
            "usuario-recepcao",
            "Recepção Fictícia",
            PerfilUsuario.RECEPCAO,
            "recepcao@example.test",
            "DemoRecepcao-02!",
        ),
        (
            "usuario-medico",
            "Médico Fictício",
            PerfilUsuario.MEDICO,
            "medico@example.test",
            "DemoMedico-02!",
        ),
    )
    for identificador, nome, perfil, email, senha in usuarios:
        if repositorio.obter("usuarios", identificador) is None:
            usuario = Usuario(
                identificador,
                nome,
                perfil,
                email=email,
                senha_hash=criar_hash_senha(senha),
            )
            repositorio.criar("usuarios", usuario)

    for indice in range(10):
        gravidade = indice % 8 + 1
        sintoma = Sintoma(
            f"sintoma-{indice + 1:02d}",
            f"Sintoma fictício {indice + 1}",
            gravidade,
        )
        if repositorio.obter("sintomas", sintoma.id) is None:
            repositorio.criar("sintomas", sintoma)

    dados_pacientes = (
        (date(1960, 1, 1), False),
        (date(1990, 3, 10), True),
        (date(2018, 4, 12), False),
        (date(1992, 6, 15), False),
        (date(1984, 8, 20), False),
        (date(1978, 10, 25), False),
    )
    for indice, (data_nascimento, gestante) in enumerate(dados_pacientes):
        base_cpf = f"90000000{indice + 1}"
        paciente = Paciente(
            id=f"paciente-{indice + 1:02d}",
            nome=f"Paciente Fictício {indice + 1}",
            cpf=_gerar_cpf_ficticio(base_cpf),
            numero_paciente=f"PAC-{indice + 1:04d}",
            data_nascimento=data_nascimento,
            gestante=gestante,
        )
        if repositorio.obter("pacientes", paciente.id) is None:
            repositorio.criar_paciente(paciente)

    agora_seed = datetime.now(timezone.utc)
    dados_atendimentos = (
        ("atendimento-01", "paciente-01", ["sintoma-01", "sintoma-08"], 8, "ALTA", timedelta(minutes=75)),
        ("atendimento-02", "paciente-02", ["sintoma-02", "sintoma-05"], 6, "MEDIA", timedelta(minutes=45)),
        ("atendimento-03", "paciente-03", ["sintoma-03"], 3, "BAIXA", timedelta(minutes=15)),
    )
    for identificador, paciente_id, sintomas_ids, pontuacao, classificacao, espera in dados_atendimentos:
        if repositorio.obter("atendimentos", identificador) is None:
            chegada = agora_seed - espera
            repositorio.criar_atendimento(
                Atendimento(
                    id=identificador,
                    paciente_id=paciente_id,
                    criado_em=chegada,
                    data_hora_chegada=chegada,
                    sintomas_ids=sintomas_ids,
                    observacoes="Atendimento fictício de demonstração.",
                    status=StatusAtendimento.AGUARDANDO,
                    usuario_abertura_id="usuario-recepcao",
                    pontuacao_total=pontuacao,
                    classificacao_risco=classificacao,
                )
            )