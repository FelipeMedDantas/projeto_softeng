"""Gestão de pacientes compartilhada pela recepção e administração."""

from datetime import date
from typing import Any

import reflex as rx

from app.componentes.layout import EstadoLayout, layout_base
from app.dominio.cpf import formatar_cpf
from app.dominio.modelos import Paciente, PerfilUsuario, Usuario
from app.dominio.pacientes import calcular_idade, classificar_prioridades_etarias
from app.servicos.pacientes import (
    atualizar_paciente,
    buscar_pacientes,
    cadastrar_paciente,
    consultar_paciente_por_id,
)
from app.servicos.parametros_servico import ler_parametros_servico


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

    @rx.var
    def pacientes_vazios(self) -> bool:
        return not self.pacientes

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

    def _limpar_formulario_paciente(self) -> None:
        self.paciente_id_edicao = ""
        self.paciente_nome = ""
        self.paciente_cpf = ""
        self.paciente_data_nascimento = ""
        self.paciente_telefone = ""
        self.paciente_gestante = False
        self.paciente_pcd = False
        self.paciente_lactante_ou_colo = False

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
    def verificar_sessao_recepcao(self) -> rx.event.EventSpec | None:
        usuario, redirecionamento = self._usuario_da_rota()
        if redirecionamento is not None:
            return redirecionamento
        if usuario is None or usuario.perfil is not PerfilUsuario.RECEPCAO:
            return rx.redirect("/403")
        self._carregar_pacientes(usuario)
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
                _placeholder={"color": "#6B7280", "opacity": 1},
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
        align_items="stretch",
        spacing="4",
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