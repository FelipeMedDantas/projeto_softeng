"""Serviço de abertura, cancelamento e consulta da fila de atendimentos."""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from app.dados.repositorio import RepositorioMemoria, obter_repositorio, normalizar_codigo_atendimento
from app.dominio.cpf import sanitizar_cpf, validar_cpf
from app.dominio.modelos import (
    Atendimento,
    Paciente,
    PerfilUsuario,
    Sintoma,
    StatusAtendimento,
    Usuario,
)
from app.dominio.parametros import ler_parametros
from app.dominio.priorizacao import ItemFilaPrioridade, ResultadoPontuacao
from app.servicos.autorizacao import exigir_perfil_para_operacao
from app.servicos.priorizacao import (
    calcular_pontuacao_atendimento,
    ordenar_fila_atendimentos_servico,
)


def _obter_repositorio(repositorio: RepositorioMemoria | None) -> RepositorioMemoria:
    return repositorio if repositorio is not None else obter_repositorio()


def _agora_utc(agora: datetime | None) -> datetime:
    instante = agora or datetime.now(timezone.utc)
    return instante.replace(tzinfo=timezone.utc) if instante.tzinfo is None else instante


@dataclass(frozen=True)
class ResultadoFilaAtendimento(Mapping[str, object]):
    """Entrada da fila com dados detalhados e suporte a atributo e chave."""

    posicao: int
    atendimento: Atendimento
    paciente: Paciente
    sintomas: tuple[Sintoma, ...]
    minutos_espera: int
    pontuacao_detalhada: ResultadoPontuacao

    @property
    def pontuacao_total(self) -> int:
        return self.pontuacao_detalhada.pontuacao_total

    @property
    def classificacao_risco(self) -> str:
        return self.pontuacao_detalhada.classificacao_risco.value

    @property
    def criterios_legais(self) -> tuple[str, ...]:
        return self.pontuacao_detalhada.criterios_legais

    @property
    def pontos_sintomas(self) -> int:
        return self.pontuacao_detalhada.pontos_sintomas

    @property
    def pontos_prioridade_legal(self) -> int:
        return self.pontuacao_detalhada.pontos_prioridade_legal

    @property
    def pontos_tempo_espera(self) -> int:
        return self.pontuacao_detalhada.pontos_tempo_espera

    def __getitem__(self, chave: str) -> object:
        if chave in {
            "posicao",
            "atendimento",
            "paciente",
            "sintomas",
            "minutos_espera",
            "pontuacao_detalhada",
            "pontuacao_total",
            "classificacao_risco",
            "criterios_legais",
            "pontos_sintomas",
            "pontos_prioridade_legal",
            "pontos_tempo_espera",
        }:
            return getattr(self, chave)
        raise KeyError(chave)

    def __iter__(self) -> Iterator[str]:
        return iter(
            (
                "posicao",
                "atendimento",
                "paciente",
                "sintomas",
                "minutos_espera",
                "pontuacao_detalhada",
                "pontuacao_total",
                "classificacao_risco",
                "criterios_legais",
                "pontos_sintomas",
                "pontos_prioridade_legal",
                "pontos_tempo_espera",
            )
        )

    def __len__(self) -> int:
        return 12


def abrir_atendimento(
    paciente_id: str,
    sintomas_ids: Iterable[str],
    usuario_atual: Usuario | None,
    observacoes: str = "",
    agora: datetime | None = None,
    repositorio: RepositorioMemoria | None = None,
) -> Atendimento:
    """Abre atendimento autorizado, válido e calculado para a fila."""

    repositorio = _obter_repositorio(repositorio)
    instante = _agora_utc(agora)
    exigir_perfil_para_operacao(
        usuario_atual,
        {PerfilUsuario.RECEPCAO, PerfilUsuario.ADMIN},
        "abrir_atendimento",
        agora=instante,
        repositorio=repositorio,
    )

    if not isinstance(paciente_id, str) or not paciente_id:
        raise ValueError("Informe o paciente do atendimento.")
    paciente = repositorio.obter_paciente(paciente_id)
    if paciente is None:
        raise ValueError("O paciente informado não existe.")

    ids = tuple(sintomas_ids or ())
    if not ids:
        raise ValueError("Selecione pelo menos um sintoma ativo.")
    sintomas: list[Sintoma] = []
    for sintoma_id in ids:
        sintoma = repositorio.obter_sintoma(sintoma_id)
        if sintoma is None or not sintoma.ativo:
            raise ValueError("Selecione somente sintomas ativos válidos.")
        sintomas.append(sintoma)

    if repositorio.listar_atendimentos_ativos_do_paciente(paciente_id):
        raise ValueError("O paciente já possui um atendimento ativo.")

    parametros = ler_parametros(repositorio)
    ativos = [
        atendimento
        for atendimento in repositorio.listar_atendimentos()
        if atendimento.status in {
            StatusAtendimento.AGUARDANDO,
            StatusAtendimento.EM_ATENDIMENTO,
        }
    ]
    if len(ativos) >= parametros.capacidade_fila:
        raise ValueError("A capacidade da fila foi atingida.")

    resultado = calcular_pontuacao_atendimento(
        paciente,
        sintomas,
        instante,
        agora=instante,
        parametros=parametros,
        repositorio=repositorio,
    )
    atendimento = Atendimento(
        id=f"atendimento-{uuid4().hex}",
        paciente_id=paciente.id,
        criado_em=instante,
        data_hora_chegada=instante,
        sintomas_ids=[sintoma.id for sintoma in sintomas],
        observacoes=observacoes,
        status=StatusAtendimento.AGUARDANDO,
        usuario_abertura_id=usuario_atual.id,
        pontuacao_total=resultado.pontuacao_total,
        classificacao_risco=resultado.classificacao_risco.value,
    )
    return repositorio.criar_atendimento_auditado(
        atendimento,
        usuario_id=usuario_atual.id,
        agora=instante,
        capacidade_fila=parametros.capacidade_fila,
    )


def listar_fila_ordenada(
    agora: datetime | None = None,
    repositorio: RepositorioMemoria | None = None,
) -> list[ResultadoFilaAtendimento]:
    """Lista e ordena atendimentos aguardando pelo relógio informado."""

    repositorio = _obter_repositorio(repositorio)
    referencia = _agora_utc(agora)
    aguardando = [
        atendimento
        for atendimento in repositorio.listar_atendimentos()
        if atendimento.status is StatusAtendimento.AGUARDANDO
    ]

    itens: list[ItemFilaPrioridade] = []
    for atendimento in aguardando:
        paciente = repositorio.obter_paciente(atendimento.paciente_id)
        if paciente is None:
            continue
        sintomas = tuple(
            sintoma
            for sintoma_id in atendimento.sintomas_ids
            for sintoma in [repositorio.obter_sintoma(sintoma_id)]
            if isinstance(sintoma, Sintoma)
        )
        if not sintomas:
            continue
        itens.append(ItemFilaPrioridade(atendimento, paciente, sintomas))

    parametros = ler_parametros(repositorio)
    ordenados = ordenar_fila_atendimentos_servico(
        itens,
        agora=referencia,
        parametros=parametros,
        repositorio=repositorio,
    )

    resultado: list[ResultadoFilaAtendimento] = []
    for posicao, ordenado in enumerate(ordenados, start=1):
        chegada = ordenado.item.data_hora_chegada
        if chegada.tzinfo is None:
            referencia_espera = referencia.replace(tzinfo=None)
        else:
            referencia_espera = referencia
        minutos = max(
            0,
            int((referencia_espera - chegada).total_seconds() // 60),
        )
        resultado.append(
            ResultadoFilaAtendimento(
                posicao=posicao,
                atendimento=ordenado.item.atendimento,
                paciente=ordenado.item.paciente,
                sintomas=ordenado.item.sintomas,
                minutos_espera=minutos,
                pontuacao_detalhada=ordenado.resultado,
            )
        )
    return resultado


def cancelar_atendimento(
    atendimento_id: str,
    motivo: str,
    usuario_atual: Usuario | None,
    agora: datetime | None = None,
    repositorio: RepositorioMemoria | None = None,
) -> Atendimento:
    """Cancela atendimento aguardando quando autorizado e com motivo."""

    repositorio = _obter_repositorio(repositorio)
    instante = _agora_utc(agora)
    exigir_perfil_para_operacao(
        usuario_atual,
        {PerfilUsuario.RECEPCAO, PerfilUsuario.ADMIN},
        "cancelar_atendimento",
        agora=instante,
        repositorio=repositorio,
    )

    if not isinstance(motivo, str) or not motivo.strip():
        raise ValueError("Informe o motivo do cancelamento.")
    if not isinstance(atendimento_id, str) or not atendimento_id:
        raise ValueError("Informe o atendimento a cancelar.")
    atual = repositorio.obter_atendimento(atendimento_id)
    if atual is None:
        raise ValueError("O atendimento informado não existe.")
    if atual.status is not StatusAtendimento.AGUARDANDO:
        raise ValueError("Somente atendimentos AGUARDANDO podem ser cancelados.")

    return repositorio.cancelar_atendimento_auditado(
        atendimento_id,
        motivo=motivo,
        usuario_id=usuario_atual.id,
        agora=instante,
    )


MENSAGEM_NAO_ENCONTRADO = "Atendimento não encontrado para os dados informados."


def consultar_status_paciente(
    cpf: str,
    codigo_atendimento: str,
    agora: datetime | None = None,
    repositorio: RepositorioMemoria | None = None,
) -> dict[str, object]:
    """Consulta publicamente somente o atendimento vinculado ao CPF informado."""

    repositorio = _obter_repositorio(repositorio)
    instante = _agora_utc(agora)

    if not isinstance(cpf, str) or not validar_cpf(cpf):
        repositorio.registrar_consulta_paciente(
            atendimento_id=None,
            realizada=False,
            agora=instante,
        )
        return {"erro": MENSAGEM_NAO_ENCONTRADO, "resultado": None}

    codigo = normalizar_codigo_atendimento(codigo_atendimento)
    if not codigo:
        repositorio.registrar_consulta_paciente(
            atendimento_id=None,
            realizada=False,
            agora=instante,
        )
        return {"erro": MENSAGEM_NAO_ENCONTRADO, "resultado": None}

    atendimento = repositorio.obter_atendimento_por_codigo(codigo)
    if atendimento is None:
        repositorio.registrar_consulta_paciente(
            atendimento_id=None,
            realizada=False,
            agora=instante,
        )
        return {"erro": MENSAGEM_NAO_ENCONTRADO, "resultado": None}

    paciente = repositorio.obter_paciente(atendimento.paciente_id)
    if paciente is None or paciente.cpf != sanitizar_cpf(cpf):
        repositorio.registrar_consulta_paciente(
            atendimento_id=None,
            realizada=False,
            agora=instante,
        )
        return {"erro": MENSAGEM_NAO_ENCONTRADO, "resultado": None}

    repositorio.registrar_consulta_paciente(
        atendimento_id=None,
        realizada=True,
        agora=instante,
    )

    status = atendimento.status.value.upper()
    resultado: dict[str, object] = {
        "erro": None,
        "atendimento": atendimento,
        "status": status,
        "orientacao": "",
    }

    if atendimento.status is StatusAtendimento.EM_ATENDIMENTO:
        resultado["orientacao"] = "O atendimento está em andamento."
        return resultado
    if atendimento.status is StatusAtendimento.CONCLUIDO:
        resultado["orientacao"] = "O atendimento foi concluído."
        return resultado
    if atendimento.status is StatusAtendimento.CANCELADO:
        resultado["orientacao"] = "O atendimento foi cancelado."
        return resultado

    fila = listar_fila_ordenada(agora=instante, repositorio=repositorio)
    item_consultado = next(
        (item for item in fila if item.atendimento.id == atendimento.id),
        None,
    )
    if item_consultado is None:
        return {
            "erro": MENSAGEM_NAO_ENCONTRADO,
            "resultado": None,
        }

    posicao = item_consultado.posicao
    posicoes_a_frente = max(0, posicao - 1)
    resultado.update(
        {
            "posicao": posicao,
            "posicao_ordinal": f"{posicao}º",
            "tempo_aguardado": item_consultado.minutos_espera,
            "tempo_estimado": posicoes_a_frente * 15,
            "criterios_legais": item_consultado.criterios_legais,
            "classificacao_risco": item_consultado.classificacao_risco,
            "pontuacao_total": item_consultado.pontuacao_total,
            "orientacao": "Aguarde a chamada do atendimento.",
        }
    )
    return resultado
