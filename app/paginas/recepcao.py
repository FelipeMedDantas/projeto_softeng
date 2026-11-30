"""Gestão de pacientes compartilhada pela recepção e administração."""

from datetime import date
from typing import Any

import reflex as rx

from app.componentes.layout import EstadoLayout, layout_base
from app.dominio.cpf import formatar_cpf
from app.dominio.modelos import Paciente, PerfilUsuario, Usuario
from app.dominio.pacientes import calcular_idade, classificar_prioridades_etarias
from app.servicos.atendimentos import (
    abrir_atendimento,
    cancelar_atendimento,
    listar_fila_ordenada,
)
from app.servicos.pacientes import (
    atualizar_paciente,
    buscar_pacientes,
    cadastrar_paciente,
    consultar_paciente_por_id,
)
from app.servicos.parametros_servico import ler_parametros_servico
from app.servicos.sintomas import listar_sintomas


def _representar_paciente(paciente: Paciente) -> dict[str, str]:
    classificacao = classificar_prioridades_etarias(
        paciente,
        ler_parametros_servico(),
    )
    return {
        "id": paciente.id,
        "nome": paciente.nome,
        "cpf": formatar_cpf(paciente.cpf),
        "idade": str(calcular_idade(paciente.data_nascimento)),
        "telefone": paciente.telefone,
        "idoso": str(classificacao["idoso"]).lower(),
        "crianca": str(classificacao["crianca"]).lower(),
        "gestante": str(paciente.gestante).lower(),
        "pcd": str(paciente.pcd).lower(),
        "lactante_ou_colo": str(paciente.lactante_ou_colo).lower(),
    }


class EstadoPacientes(EstadoLayout):
    """Coordena consultas e formulários mantendo somente valores serializáveis."""

    pacientes: list[dict[str, str]] = []
    busca_pacientes: str = ""
    paciente_id_edicao: str = ""
    paciente_nome: str = ""
    paciente_cpf: str = ""
    paciente_data_nascimento: str = ""
    paciente_telefone: str = ""
    paciente_gestante: bool = False
    paciente_pcd: bool = False
    paciente_lactante_ou_colo: bool = False
    mensagem_paciente_sucesso: str = ""
    mensagem_paciente_erro: str = ""

    atendimento_paciente_id: str = ""
    atendimento_sintomas_ids: list[str] = []
    atendimento_observacoes: str = ""
    atendimento_motivo_cancelamento: str = ""
    atendimento_cancelamento_id: str = ""
    sintomas_ativos: list[dict[str, str]] = []
    fila_atendimentos: list[dict[str, str]] = []
    mensagem_atendimento_sucesso: str = ""
    mensagem_atendimento_erro: str = ""

    @rx.var
    def pacientes_vazios(self) -> bool:
        return not self.pacientes

    @rx.var
    def fila_vazia(self) -> bool:
        return not self.fila_atendimentos

    @rx.var
    def paciente_selecionado_nome(self) -> str:
        if not self.atendimento_paciente_id:
            return ""
        for paciente in self.pacientes:
            if paciente["id"] == self.atendimento_paciente_id:
                return paciente["nome"]
        return ""

    def _usuario_da_rota(
        self,
    ) -> tuple[Usuario | None, rx.event.EventSpec | None]:
        resultado, redirecionamento = self._validar_sessao_da_rota()
        if redirecionamento is not None:
            return None, redirecionamento
        if resultado is None or resultado.usuario_id is None or resultado.perfil is None:
            return None, rx.redirect("/403")
        return (
            Usuario(
                id=resultado.usuario_id,
                nome="",
                perfil=resultado.perfil,
            ),
            None,
        )

    def _carregar_pacientes(self, usuario: Usuario) -> None:
        encontrados = buscar_pacientes(
            usuario,
            self.busca_pacientes,
        )
        self.pacientes = [_representar_paciente(paciente) for paciente in encontrados]
        self._carregar_atendimentos(usuario)

    def _carregar_atendimentos(self, usuario: Usuario) -> None:
        """Atualiza sintomas ativos e fila sem armazenar dados fora do repositório."""

        self.sintomas_ativos = [
            {"id": sintoma.id, "nome": sintoma.nome, "gravidade": str(sintoma.gravidade)}
            for sintoma in listar_sintomas(usuario)
        ]
        self.fila_atendimentos = []
        for item in listar_fila_ordenada():
            self.fila_atendimentos.append(
                {
                    "posicao": str(item.posicao),
                    "id": item.atendimento.id,
                    "nome": item.paciente.nome,
                    "risco": item.classificacao_risco,
                    "pontuacao": str(item.pontuacao_total),
                    "criterios": ", ".join(item.criterios_legais) or "Sem prioridade legal",
                    "minutos": str(item.minutos_espera),
                    "sintomas": ", ".join(sintoma.nome for sintoma in item.sintomas),
                }
            )

    def _limpar_formulario_paciente(self) -> None:
        self.paciente_id_edicao = ""
        self.paciente_nome = ""
        self.paciente_cpf = ""
        self.paciente_data_nascimento = ""
        self.paciente_telefone = ""
        self.paciente_gestante = False
        self.paciente_pcd = False
        self.paciente_lactante_ou_colo = False

    def _limpar_formulario_atendimento(self) -> None:
        self.atendimento_paciente_id = ""
        self.atendimento_sintomas_ids = []
        self.atendimento_observacoes = ""

    @rx.event
    def definir_busca_pacientes(self, valor: str) -> None:
        self.busca_pacientes = valor

    @rx.event
    def definir_paciente_nome(self, valor: str) -> None:
        self.paciente_nome = valor

    @rx.event
    def definir_paciente_cpf(self, valor: str) -> None:
        self.paciente_cpf = valor

    @rx.event
    def definir_paciente_data_nascimento(self, valor: str) -> None:
        self.paciente_data_nascimento = valor

    @rx.event
    def definir_paciente_telefone(self, valor: str) -> None:
        self.paciente_telefone = valor

    @rx.event
    def definir_paciente_gestante(self, valor: bool) -> None:
        self.paciente_gestante = valor

    @rx.event
    def definir_paciente_pcd(self, valor: bool) -> None:
        self.paciente_pcd = valor

    @rx.event
    def definir_paciente_lactante_ou_colo(self, valor: bool) -> None:
        self.paciente_lactante_ou_colo = valor

    @rx.event
    def definir_atendimento_paciente_id(self, identificador: str) -> None:
        self.atendimento_paciente_id = identificador

    @rx.event
    def alternar_sintoma_atendimento(self, sintoma_id: str, marcado: bool) -> None:
        selecionados = set(self.atendimento_sintomas_ids)
        if marcado:
            selecionados.add(sintoma_id)
        else:
            selecionados.discard(sintoma_id)
        self.atendimento_sintomas_ids = list(selecionados)

    @rx.event
    def definir_atendimento_observacoes(self, valor: str) -> None:
        self.atendimento_observacoes = valor

    @rx.event
    def definir_motivo_cancelamento(self, valor: str) -> None:
        self.atendimento_motivo_cancelamento = valor

    @rx.event
    def verificar_sessao_recepcao(self) -> rx.event.EventSpec | None:
        usuario, redirecionamento = self._usuario_da_rota()
        if redirecionamento is not None:
            return redirecionamento
        if usuario is None or usuario.perfil is not PerfilUsuario.RECEPCAO:
            return rx.redirect("/403")
        self._carregar_pacientes(usuario)
        self._carregar_atendimentos(usuario)
        return None

    @rx.event
    def buscar_registros_pacientes(self) -> rx.event.EventSpec | None:
        usuario, redirecionamento = self._usuario_da_rota()
        if redirecionamento is not None:
            return redirecionamento
        if usuario is None:
            return rx.redirect("/403")
        try:
            self._carregar_pacientes(usuario)
        except (ValueError, PermissionError) as erro:
            self.mensagem_paciente_erro = str(erro)
            self.mensagem_paciente_sucesso = ""
            return None
        self.mensagem_paciente_erro = ""
        if not self.pacientes:
            self.mensagem_paciente_sucesso = "Nenhum paciente encontrado."
        else:
            self.mensagem_paciente_sucesso = ""
        return None

    @rx.event
    def selecionar_paciente(
        self,
        identificador: str,
    ) -> rx.event.EventSpec | None:
        usuario, redirecionamento = self._usuario_da_rota()
        if redirecionamento is not None:
            return redirecionamento
        if usuario is None:
            return rx.redirect("/403")
        try:
            paciente = consultar_paciente_por_id(
                usuario,
                identificador,
            )
        except (ValueError, PermissionError) as erro:
            self.mensagem_paciente_erro = str(erro)
            return None
        self.paciente_id_edicao = paciente.id
        self.paciente_nome = paciente.nome
        self.paciente_cpf = formatar_cpf(paciente.cpf)
        self.paciente_data_nascimento = paciente.data_nascimento.isoformat()
        self.paciente_telefone = paciente.telefone
        self.paciente_gestante = paciente.gestante
        self.paciente_pcd = paciente.pcd
        self.paciente_lactante_ou_colo = paciente.lactante_ou_colo
        self.mensagem_paciente_erro = ""
        self.mensagem_paciente_sucesso = ""
        return None

    @rx.event
    def cancelar_edicao_paciente(self) -> None:
        self._limpar_formulario_paciente()
        self.mensagem_paciente_erro = ""
        self.mensagem_paciente_sucesso = ""

    @rx.event
    def salvar_paciente(
        self,
        form_data: dict[str, Any],
    ) -> rx.event.EventSpec | None:
        usuario, redirecionamento = self._usuario_da_rota()
        if redirecionamento is not None:
            return redirecionamento
        if usuario is None:
            return rx.redirect("/403")
        try:
            nome = form_data.get("nome", "")
            nascimento = date.fromisoformat(str(form_data.get("data_nascimento", "")))
            telefone = form_data.get("telefone", "")
            if self.paciente_id_edicao:
                paciente = atualizar_paciente(
                    usuario,
                    self.paciente_id_edicao,
                    nome,
                    nascimento,
                    telefone=telefone,
                    gestante=self.paciente_gestante,
                    pcd=self.paciente_pcd,
                    lactante_ou_colo=self.paciente_lactante_ou_colo,
                )
                sucesso = "Paciente atualizado."
            else:
                paciente = cadastrar_paciente(
                    usuario,
                    nome,
                    form_data.get("cpf", ""),
                    nascimento,
                    telefone=telefone,
                    gestante=self.paciente_gestante,
                    pcd=self.paciente_pcd,
                    lactante_ou_colo=self.paciente_lactante_ou_colo,
                )
                sucesso = "Paciente cadastrado."
        except (ValueError, PermissionError) as erro:
            self.mensagem_paciente_erro = str(erro)
            self.mensagem_paciente_sucesso = ""
            return None

        self.busca_pacientes = ""
        self._limpar_formulario_paciente()
        self._carregar_pacientes(usuario)
        self.mensagem_paciente_sucesso = sucesso
        self.mensagem_paciente_erro = ""
        return None

    @rx.event
    def solicitar_cancelamento_atendimento(self, atendimento_id: str) -> None:
        self.atendimento_cancelamento_id = atendimento_id
        self.atendimento_motivo_cancelamento = ""
        self.mensagem_atendimento_erro = ""
        self.mensagem_atendimento_sucesso = ""

    @rx.event
    def abrir_atendimento_fila(self) -> rx.event.EventSpec | None:
        usuario, redirecionamento = self._usuario_da_rota()
        if redirecionamento is not None:
            return redirecionamento
        if usuario is None:
            return rx.redirect("/403")
        try:
            atendimento_aberto = abrir_atendimento(
                self.atendimento_paciente_id,
                self.atendimento_sintomas_ids,
                usuario,
                observacoes=self.atendimento_observacoes,
            )
        except (ValueError, PermissionError) as erro:
            self.mensagem_atendimento_erro = str(erro)
            self.mensagem_atendimento_sucesso = ""
            return None
        self._limpar_formulario_atendimento()
        self._carregar_atendimentos(usuario)
        self.mensagem_atendimento_sucesso = f"Atendimento aberto. Código: {atendimento_aberto.id}"
        self.mensagem_atendimento_erro = ""
        return None

    @rx.event
    def confirmar_cancelamento_atendimento(self) -> rx.event.EventSpec | None:
        usuario, redirecionamento = self._usuario_da_rota()
        if redirecionamento is not None:
            return redirecionamento
        if usuario is None:
            return rx.redirect("/403")
        if not self.atendimento_cancelamento_id:
            self.mensagem_atendimento_erro = "Selecione um atendimento para cancelar."
            return None
        try:
            cancelar_atendimento(
                self.atendimento_cancelamento_id,
                self.atendimento_motivo_cancelamento,
                usuario,
            )
        except (ValueError, PermissionError) as erro:
            self.mensagem_atendimento_erro = str(erro)
            self.mensagem_atendimento_sucesso = ""
            return None
        self.atendimento_cancelamento_id = ""
        self.atendimento_motivo_cancelamento = ""
        self._carregar_atendimentos(usuario)
        self.mensagem_atendimento_sucesso = "Atendimento cancelado."
        self.mensagem_atendimento_erro = ""
        return None


class EstadoRecepcao(EstadoPacientes):
    """Estado exclusivo da página de recepção."""


def _campo_paciente(
    estado: type[EstadoPacientes],
    rotulo: str,
    campo: str,
    *,
    tipo: str = "text",
    somente_leitura: bool = False,
) -> rx.Component:
    valor = getattr(estado, f"paciente_{campo}")
    definir_valor = getattr(estado, f"definir_paciente_{campo}")
    return rx.box(
        rx.text(rotulo, color="#111827", font_weight="500", margin_bottom="6px"),
        rx.input(
            id=f"paciente-{campo}",
            name=campo,
            type=tipo,
            value=valor,
            on_change=definir_valor,
            required=campo in {"nome", "cpf", "data_nascimento"},
            read_only=rx.cond(
                estado.paciente_id_edicao != "",
                somente_leitura,
                False,
            ),
            background_color="#FFFFFF",
            color="#111827",
            border="1px solid #6B7280",
            border_radius="4px",
            _placeholder={"color": "#4B5563", "opacity": 1},
            _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
            width="100%",
            min_width="0",
        ),
        flex="1 1 220px",
        min_width="0",
    )


def _linha_paciente(
    paciente: rx.Var[dict[str, str]],
    estado: type[EstadoPacientes],
) -> rx.Component:
    return rx.flex(
        rx.vstack(
            rx.text(paciente["nome"], color="#111827", font_weight="600"),
            rx.text(
                "CPF ",
                paciente["cpf"],
                "  |  Idade ",
                paciente["idade"],
                color="#374151",
            ),
            rx.text(
                rx.cond(paciente["telefone"] != "", paciente["telefone"], "Sem telefone"),
                color="#4B5563",
            ),
            rx.flex(
                rx.cond(paciente["idoso"] == "true", _selo_prioridade("Idoso"), rx.fragment()),
                rx.cond(paciente["gestante"] == "true", _selo_prioridade("Gestante"), rx.fragment()),
                rx.cond(paciente["pcd"] == "true", _selo_prioridade("PcD"), rx.fragment()),
                rx.cond(paciente["lactante_ou_colo"] == "true", _selo_prioridade("Lactante ou com criança de colo"), rx.fragment()),
                rx.cond(paciente["crianca"] == "true", _selo_prioridade("Criança"), rx.fragment()),
                flex_wrap="wrap",
                gap="6px",
            ),
            align_items="start",
            spacing="2",
            min_width="0",
            flex="1",
        ),
        rx.button(
            "Editar",
            type="button",
            variant="outline",
            color="#111827",
            border="1px solid #111827",
            background_color="#FFFFFF",
            _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
            on_click=estado.selecionar_paciente(paciente["id"]),
        ),
        align="center",
        justify="between",
        flex_wrap="wrap",
        gap="12px",
        border_bottom="1px solid #D1D5DB",
        padding_y="12px",
        width="100%",
    )


def _selo_prioridade(rotulo: str) -> rx.Component:
    return rx.badge(
        rotulo,
        color="#111827",
        background_color="#E5E7EB",
        border="1px solid #6B7280",
        border_radius="4px",
    )


def gestao_pacientes(estado: type[EstadoPacientes]) -> rx.Component:
    """Constrói a área reutilizável de busca, cadastro e edição de pacientes."""

    formulario = rx.form(
        rx.flex(
            _campo_paciente(estado, "Nome", "nome"),
            _campo_paciente(estado, "CPF", "cpf", somente_leitura=True),
            _campo_paciente(
                estado,
                "Data de nascimento",
                "data_nascimento",
                tipo="date",
            ),
            _campo_paciente(estado, "Telefone", "telefone"),
            align="end",
            flex_wrap="wrap",
            gap="12px",
            width="100%",
        ),
        rx.flex(
            rx.checkbox(
                "Gestante",
                checked=estado.paciente_gestante,
                on_change=estado.definir_paciente_gestante,
                high_contrast=True,
            ),
            rx.checkbox(
                "Pessoa com deficiência (PcD)",
                checked=estado.paciente_pcd,
                on_change=estado.definir_paciente_pcd,
                high_contrast=True,
            ),
            rx.checkbox(
                "Lactante ou com criança de colo",
                checked=estado.paciente_lactante_ou_colo,
                on_change=estado.definir_paciente_lactante_ou_colo,
                high_contrast=True,
            ),
            flex_wrap="wrap",
            gap="12px 20px",
            width="100%",
        ),
        rx.flex(
            rx.button(
                rx.cond(estado.paciente_id_edicao != "", "Salvar edição", "Cadastrar paciente"),
                type="submit",
            ),
            rx.cond(
                estado.paciente_id_edicao != "",
                rx.button(
                    "Cancelar edição",
                    type="button",
                    variant="outline",
                    color="#111827",
                    border="1px solid #111827",
                    background_color="#FFFFFF",
                    _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
                    on_click=estado.cancelar_edicao_paciente,
                ),
                rx.fragment(),
            ),
            flex_wrap="wrap",
            gap="8px",
        ),
        id="formulario-paciente",
        on_submit=estado.salvar_paciente,
        width="100%",
    )

    return rx.vstack(
        rx.heading("Gestão de Pacientes", color="#183B32", size="4"),
        rx.cond(
            estado.mensagem_paciente_erro != "",
            rx.text(estado.mensagem_paciente_erro, color="#991B1B", role="alert"),
            rx.fragment(),
        ),
        rx.cond(
            estado.mensagem_paciente_sucesso != "",
            rx.text(estado.mensagem_paciente_sucesso, color="#166534", role="status"),
            rx.fragment(),
        ),
        rx.flex(
            rx.input(
                id="busca-pacientes",
                name="consulta",
                placeholder="Nome, CPF ou identificador",
                value=estado.busca_pacientes,
                on_change=estado.definir_busca_pacientes,
                background_color="#FFFFFF",
                color="#111827",
                border="1px solid #6B7280",
                border_radius="4px",
                _placeholder={"color": "#4B5563", "opacity": 1},
                _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
                width="100%",
                min_width="0",
            ),
            rx.button(
                "Buscar",
                type="button",
                variant="outline",
                color="#111827",
                border="1px solid #111827",
                background_color="#FFFFFF",
                _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
                on_click=estado.buscar_registros_pacientes,
            ),
            flex_wrap="wrap",
            gap="8px",
            width="100%",
        ),
        formulario,
        rx.cond(
            estado.pacientes_vazios,
            rx.text("Nenhum paciente encontrado.", color="#4B5563"),
            rx.vstack(
                rx.foreach(estado.pacientes, lambda paciente: _linha_paciente(paciente, estado)),
                align_items="stretch",
                spacing="0",
                width="100%",
            ),
        ),
        rx.box(width="100%", border_bottom="1px solid #D1D5DB", margin_y="8px"),
        rx.heading("Abrir Atendimento", color="#183B32", size="4"),
        rx.text("Selecione o paciente:", color="#111827", font_weight="500"),
        rx.flex(
            rx.foreach(
                estado.pacientes,
                lambda paciente: rx.cond(
                    estado.atendimento_paciente_id == paciente["id"],
                    rx.button(
                        "✓ " + paciente["nome"],
                        type="button",
                        variant="solid",
                        color="#FFFFFF",
                        font_weight="bold",
                        border="2px solid #1E40AF",
                        background_color="#1D4ED8",
                        on_click=estado.definir_atendimento_paciente_id(paciente["id"]),
                    ),
                    rx.button(
                        paciente["nome"],
                        type="button",
                        variant="outline",
                        color="#111827",
                        border="1px solid #6B7280",
                        background_color="#FFFFFF",
                        on_click=estado.definir_atendimento_paciente_id(paciente["id"]),
                    ),
                ),
            ),
            flex_wrap="wrap",
            gap="8px",
            width="100%",
        ),
        rx.cond(
            estado.paciente_selecionado_nome != "",
            rx.text(
                "Paciente selecionado: ",
                estado.paciente_selecionado_nome,
                color="#111827",
                font_weight="500",
            ),
            rx.text("Nenhum paciente selecionado", color="#4B5563"),
        ),
        rx.text("Selecione sintomas ativos:", color="#111827", font_weight="500"),
        rx.flex(
            rx.foreach(
                estado.sintomas_ativos,
                lambda sintoma: rx.checkbox(
                    sintoma["nome"],
                    on_change=estado.alternar_sintoma_atendimento(sintoma["id"]),
                    high_contrast=True,
                ),
            ),
            flex_wrap="wrap",
            gap="12px 20px",
            width="100%",
        ),
        rx.box(
            rx.text("Observações (opcional)", color="#111827", font_weight="500", margin_bottom="6px"),
            rx.text_area(
                id="observacoes-atendimento",
                value=estado.atendimento_observacoes,
                on_change=estado.definir_atendimento_observacoes,
                background_color="#FFFFFF",
                color="#111827",
                border="1px solid #6B7280",
                placeholder="Observações sobre o atendimento",
                _placeholder={"color": "#4B5563", "opacity": 1},
                width="100%",
            ),
            width="100%",
        ),
        rx.cond(
            estado.mensagem_atendimento_erro != "",
            rx.text(estado.mensagem_atendimento_erro, color="#991B1B", role="alert"),
            rx.fragment(),
        ),
        rx.cond(
            estado.mensagem_atendimento_sucesso != "",
            rx.text(estado.mensagem_atendimento_sucesso, color="#166534", role="status"),
            rx.fragment(),
        ),
        rx.button(
            "Abrir Atendimento",
            type="button",
            on_click=estado.abrir_atendimento_fila,
        ),
        rx.box(width="100%", border_bottom="1px solid #D1D5DB", margin_y="8px"),
        rx.heading("Fila de Espera Ordenada", color="#183B32", size="4"),
        rx.cond(
            estado.fila_vazia,
            rx.text("Nenhum atendimento aguardando.", color="#4B5563"),
            rx.vstack(
                rx.foreach(
                    estado.fila_atendimentos,
                    lambda item: _linha_fila_atendimento(item, estado),
                ),
                align_items="stretch",
                spacing="0",
                width="100%",
            ),
        ),
        align_items="stretch",
        spacing="4",
        width="100%",
    )


def _linha_fila_atendimento(
    item: rx.Var[dict[str, str]],
    estado: type[EstadoPacientes],
) -> rx.Component:
    return rx.flex(
        rx.vstack(
            rx.text(" " + item["posicao"] + "º", color="#111827", font_weight="700"),
            rx.text(item["nome"], color="#111827", font_weight="600"),
            rx.text(
                "Sintomas: ", item["sintomas"],
                color="#4B5563",
            ),
            rx.text(
                "Espera: ", item["minutos"], " min · Pontos: ", item["pontuacao"],
                color="#374151",
            ),
            rx.text("Critérios: ", item["criterios"], color="#4B5563"),
            rx.badge(
                item["risco"],
                color="#111827",
                background_color="#E5E7EB",
                border="1px solid #6B7280",
            ),
            rx.text("Código do Atendimento: ", item["id"], color="#111827", font_weight="500"),
            align_items="start",
            spacing="2",
            min_width="0",
            flex="1",
        ),
        rx.flex(
            rx.input(
                id="motivo-cancelamento",
                placeholder="Motivo do cancelamento",
                _placeholder={"color": "#4B5563", "opacity": 1},
                value=estado.atendimento_motivo_cancelamento,
                on_change=estado.definir_motivo_cancelamento,
                background_color="#FFFFFF",
                color="#111827",
                border="1px solid #6B7280",
                width="220px",
                min_width="0",
            ),
            rx.button(
                "Cancelar",
                type="button",
                variant="outline",
                color="#991B1B",
                border="1px solid #991B1B",
                background_color="#FFFFFF",
                on_click=estado.solicitar_cancelamento_atendimento(item["id"]),
            ),
            rx.button(
                "Confirmar cancelamento",
                type="button",
                variant="outline",
                color="#991B1B",
                border="1px solid #991B1B",
                background_color="#FFFFFF",
                on_click=estado.confirmar_cancelamento_atendimento,
            ),
            flex_wrap="wrap",
            gap="8px",
        ),
        align="center",
        justify="between",
        flex_wrap="wrap",
        gap="12px",
        border_bottom="1px solid #D1D5DB",
        padding_y="12px",
        width="100%",
    )


def recepcao() -> rx.Component:
    """Apresenta a gestão de pacientes exclusiva da equipe de recepção."""

    return layout_base(
        rx.vstack(
            rx.heading("Recepção", color="#183B32", size="6"),
            gestao_pacientes(EstadoRecepcao),
            align_items="stretch",
            spacing="5",
            width="100%",
        )
    )