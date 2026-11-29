"""Área administrativa de sintomas e parâmetros do sistema."""

from typing import Any

import reflex as rx

from app.componentes.layout import layout_base
from app.componentes.mensagens import mensagem
from app.dominio.modelos import PerfilUsuario, Sintoma, Usuario
from app.dominio.parametros import ParametrosPrioridade
from app.paginas.recepcao import EstadoPacientes, gestao_pacientes
from app.servicos.autenticacao import ResultadoAutenticacao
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


_CAMPOS_NUMERICOS = (
    "idade_idoso",
    "idade_crianca",
    "prioridade_legal_pontos",
    "intervalo_bonus_min",
    "teto_bonus",
    "limite_alta",
    "limite_media",
    "capacidade_fila",
    "tempo_sessao_min",
    "max_tentativas_login",
    "tempo_bloqueio_min",
    "iteracoes_hash_senha",
)

_ROTULOS_PARAMETROS = {
    "idade_idoso": "Idade para prioridade de idoso",
    "idade_crianca": "Idade para prioridade de criança",
    "prioridade_legal_pontos": "Pontos de prioridade legal",
    "intervalo_bonus_min": "Intervalo do bônus (minutos)",
    "teto_bonus": "Teto do bônus de espera",
    "limite_alta": "Limite de gravidade alta",
    "limite_media": "Limite de gravidade média",
    "capacidade_fila": "Capacidade da fila",
    "tempo_sessao_min": "Duração de sessão (minutos)",
    "max_tentativas_login": "Máximo de tentativas de login",
    "tempo_bloqueio_min": "Duração do bloqueio (minutos)",
    "iteracoes_hash_senha": "Custo do hash de senha",
}


class EstadoAdmin(EstadoPacientes):
    """Coordena a tela admin guardando no estado apenas dados serializáveis."""

    sintomas: list[dict[str, str]] = []
    sintoma_id_edicao: str = ""
    sintoma_nome: str = ""
    sintoma_gravidade: str = "1"
    sintoma_descricao: str = ""
    modo_gravidade: str = "maior"
    idade_idoso: str = "60"
    idade_crianca: str = "12"
    prioridade_legal_pontos: str = "1"
    intervalo_bonus_min: str = "30"
    teto_bonus: str = "7"
    limite_alta: str = "8"
    limite_media: str = "5"
    capacidade_fila: str = "30"
    exigir_motivo_rebaixamento: bool = True
    tempo_sessao_min: str = "30"
    max_tentativas_login: str = "5"
    tempo_bloqueio_min: str = "5"
    iteracoes_hash_senha: str = "600000"
    mensagem_sucesso: str = ""
    mensagem_erro: str = ""

    @rx.var
    def catalogo_vazio(self) -> bool:
        return not self.sintomas

    def _obter_usuario_admin(
        self,
    ) -> tuple[Usuario | None, rx.event.EventSpec | None]:
        resultado, redirecionamento = self._validar_sessao_da_rota()
        if redirecionamento is not None:
            return None, redirecionamento
        if (
            resultado is None
            or resultado.usuario_id is None
            or resultado.perfil is not PerfilUsuario.ADMIN
        ):
            return None, rx.redirect("/403")
        return (
            Usuario(
                id=resultado.usuario_id,
                nome="",
                perfil=resultado.perfil,
            ),
            None,
        )

    def _preencher_parametros(self, parametros: ParametrosPrioridade) -> None:
        self.modo_gravidade = parametros.modo_gravidade.value
        for campo in _CAMPOS_NUMERICOS:
            setattr(self, campo, str(getattr(parametros, campo)))
        self.exigir_motivo_rebaixamento = parametros.exigir_motivo_rebaixamento

    @rx.event
    def definir_sintoma_nome(self, valor: str) -> None:
        self.sintoma_nome = valor

    @rx.event
    def definir_sintoma_gravidade(self, valor: str) -> None:
        self.sintoma_gravidade = valor

    @rx.event
    def definir_sintoma_descricao(self, valor: str) -> None:
        self.sintoma_descricao = valor

    @rx.event
    def definir_parametro(self, campo: str, valor: str) -> None:
        if campo in _CAMPOS_NUMERICOS or campo == "modo_gravidade":
            setattr(self, campo, valor)

    @rx.event
    def definir_exigir_motivo_rebaixamento(self, valor: bool) -> None:
        self.exigir_motivo_rebaixamento = valor

    def _carregar_dados(self, usuario: Usuario) -> None:
        self.sintomas = [
            {
                "id": sintoma.id,
                "nome": sintoma.nome,
                "gravidade": str(sintoma.gravidade),
                "descricao": sintoma.descricao or "",
                "ativo": "true" if sintoma.ativo else "false",
            }
            for sintoma in listar_sintomas(usuario)
        ]
        self._preencher_parametros(ler_parametros_servico())
        self._carregar_pacientes(usuario)

    @rx.event
    def verificar_sessao_admin(self) -> rx.event.EventSpec | None:
        self.mensagem_sucesso = ""
        self.mensagem_erro = ""
        usuario, redirecionamento = self._obter_usuario_admin()
        if redirecionamento is not None:
            return redirecionamento
        if usuario is None:
            return rx.redirect("/403")
        self._carregar_dados(usuario)
        return None

    @rx.event
    def selecionar_sintoma(self, identificador: str) -> rx.event.EventSpec | None:
        usuario, redirecionamento = self._obter_usuario_admin()
        if redirecionamento is not None:
            return redirecionamento
        if usuario is None:
            return rx.redirect("/403")
        sintoma = next(
            (
                item
                for item in listar_sintomas(usuario)
                if item.id == identificador
            ),
            None,
        )
        if sintoma is None:
            self.mensagem_erro = "O sintoma informado não existe."
            return None
        self.sintoma_id_edicao = sintoma.id
        self.sintoma_nome = sintoma.nome
        self.sintoma_gravidade = str(sintoma.gravidade)
        self.sintoma_descricao = sintoma.descricao or ""
        self.mensagem_erro = ""
        self.mensagem_sucesso = ""
        return None

    @rx.event
    def cancelar_edicao_sintoma(self) -> None:
        self.sintoma_id_edicao = ""
        self.sintoma_nome = ""
        self.sintoma_gravidade = "1"
        self.sintoma_descricao = ""
        self.mensagem_erro = ""
        self.mensagem_sucesso = ""

    @rx.event
    def salvar_sintoma(self, form_data: dict[str, Any]) -> rx.event.EventSpec | None:
        usuario, redirecionamento = self._obter_usuario_admin()
        if redirecionamento is not None:
            return redirecionamento
        if usuario is None:
            return rx.redirect("/403")
        try:
            gravidade = int(form_data.get("gravidade", ""))
            nome = form_data.get("nome", "")
            descricao = form_data.get("descricao", "").strip() or None
            if self.sintoma_id_edicao:
                editar_sintoma(
                    usuario,
                    self.sintoma_id_edicao,
                    nome,
                    gravidade,
                    descricao,
                )
                mensagem_sucesso = "Sintoma atualizado."
            else:
                cadastrar_sintoma(usuario, nome, gravidade, descricao)
                mensagem_sucesso = "Sintoma cadastrado."
        except (ValueError, PermissionError) as erro:
            self.mensagem_erro = str(erro)
            self.mensagem_sucesso = ""
            return None

        self.cancelar_edicao_sintoma()
        self._carregar_dados(usuario)
        self.mensagem_sucesso = mensagem_sucesso
        self.mensagem_erro = ""
        return None

    @rx.event
    def alternar_status_sintoma(
        self,
        identificador: str,
    ) -> rx.event.EventSpec | None:
        usuario, redirecionamento = self._obter_usuario_admin()
        if redirecionamento is not None:
            return redirecionamento
        if usuario is None:
            return rx.redirect("/403")
        sintoma = next(
            (
                item
                for item in listar_sintomas(usuario)
                if item.id == identificador
            ),
            None,
        )
        if sintoma is None:
            self.mensagem_erro = "O sintoma informado não existe."
            return None
        try:
            alterar_status_sintoma(usuario, identificador, not sintoma.ativo)
        except (ValueError, PermissionError) as erro:
            self.mensagem_erro = str(erro)
            self.mensagem_sucesso = ""
            return None
        self._carregar_dados(usuario)
        self.mensagem_sucesso = (
            "Sintoma ativado." if not sintoma.ativo else "Sintoma desativado."
        )
        self.mensagem_erro = ""
        return None

    @rx.event
    def salvar_parametros(
        self,
        form_data: dict[str, Any],
    ) -> rx.event.EventSpec | None:
        usuario, redirecionamento = self._obter_usuario_admin()
        if redirecionamento is not None:
            return redirecionamento
        if usuario is None:
            return rx.redirect("/403")
        try:
            alteracoes: dict[str, object] = {
                "modo_gravidade": form_data.get("modo_gravidade", ""),
                "exigir_motivo_rebaixamento": self.exigir_motivo_rebaixamento,
            }
            for campo in _CAMPOS_NUMERICOS:
                try:
                    alteracoes[campo] = int(form_data.get(campo, ""))
                except (TypeError, ValueError):
                    raise ValueError(
                        f"Informe um número inteiro válido para {_ROTULOS_PARAMETROS[campo].lower()}."
                    ) from None
            atualizar_parametros_servico(usuario, **alteracoes)
        except (ValueError, PermissionError) as erro:
            self.mensagem_erro = str(erro)
            self.mensagem_sucesso = ""
            return None
        self._preencher_parametros(ler_parametros_servico())
        self.mensagem_sucesso = "Parâmetros salvos."
        self.mensagem_erro = ""
        return None

    @rx.event
    def restaurar_parametros(self) -> rx.event.EventSpec | None:
        usuario, redirecionamento = self._obter_usuario_admin()
        if redirecionamento is not None:
            return redirecionamento
        if usuario is None:
            return rx.redirect("/403")
        try:
            parametros = restaurar_parametros_servico(usuario)
        except PermissionError as erro:
            self.mensagem_erro = str(erro)
            self.mensagem_sucesso = ""
            return None
        self._preencher_parametros(parametros)
        self.mensagem_sucesso = "Padrões restaurados."
        self.mensagem_erro = ""
        return None


def _campo_parametro(rotulo: str, campo: str) -> rx.Component:
    return rx.box(
        rx.text(rotulo, color="#111827", font_weight="500", margin_bottom="6px"),
        rx.input(
            id=f"parametro-{campo}",
            name=campo,
            type="number",
            min=0,
            value=getattr(EstadoAdmin, campo),
            on_change=EstadoAdmin.definir_parametro(campo),
            background_color="#FFFFFF",
            color="#111827",
            border="1px solid #9CA3AF",
            _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
            width="100%",
        ),
        flex="1 1 220px",
        min_width="220px",
    )


def _linha_sintoma(sintoma: rx.Var[dict[str, str]]) -> rx.Component:
    return rx.flex(
        rx.vstack(
            rx.text(sintoma["nome"], color="#111827", font_weight="600"),
            rx.text(
                rx.cond(
                    sintoma["descricao"] != "",
                    sintoma["descricao"],
                    "Sem descrição",
                ),
                color="#42574f",
            ),
            rx.text("Gravidade ", sintoma["gravidade"], "/10", color="#111827"),
            rx.badge(
                rx.cond(sintoma["ativo"] == "true", "Ativo", "Inativo"),
                color_scheme=rx.cond(sintoma["ativo"] == "true", "green", "gray"),
            ),
            align_items="start",
            spacing="2",
            min_width="0",
            flex="1",
        ),
        rx.flex(
            rx.button(
                "Editar",
                type="button",
                variant="outline",
                color="#111827",
                border="1px solid #111827",
                background_color="#FFFFFF",
                _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
                on_click=EstadoAdmin.selecionar_sintoma(sintoma["id"]),
            ),
            rx.button(
                rx.cond(sintoma["ativo"] == "true", "Desativar", "Ativar"),
                type="button",
                variant="outline",
                color="#111827",
                border="1px solid #111827",
                background_color="#FFFFFF",
                _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
                on_click=EstadoAdmin.alternar_status_sintoma(sintoma["id"]),
            ),
            flex_wrap="wrap",
            gap="8px",
        ),
        align="center",
        justify="between",
        flex_wrap="wrap",
        gap="12px",
        border_bottom="1px solid #d5dfd9",
        padding_y="12px",
        width="100%",
    )


def admin() -> rx.Component:
    """Apresenta as áreas administrativas protegidas pelo perfil admin."""

    formulario_sintoma = rx.form(
        rx.flex(
            rx.box(
                rx.text("Nome", color="#111827", font_weight="500", margin_bottom="6px"),
                rx.input(
                    id="nome-sintoma",
                    name="nome",
                    value=EstadoAdmin.sintoma_nome,
                    on_change=EstadoAdmin.definir_sintoma_nome,
                    required=True,
                    background_color="#FFFFFF",
                    color="#111827",
                    border="1px solid #9CA3AF",
                    _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
                    width="100%",
                ),
                flex="2 1 240px",
                min_width="220px",
            ),
            rx.box(
                rx.text("Gravidade (1–10)", color="#111827", font_weight="500", margin_bottom="6px"),
                rx.input(
                    id="gravidade-sintoma",
                    name="gravidade",
                    type="number",
                    min=1,
                    max=10,
                    step=1,
                    value=EstadoAdmin.sintoma_gravidade,
                    on_change=EstadoAdmin.definir_sintoma_gravidade,
                    required=True,
                    background_color="#FFFFFF",
                    color="#111827",
                    border="1px solid #9CA3AF",
                    _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
                    width="100%",
                ),
                flex="1 1 180px",
                min_width="180px",
            ),
            rx.box(
                rx.text("Descrição (opcional)", color="#111827", font_weight="500", margin_bottom="6px"),
                rx.text_area(
                    id="descricao-sintoma",
                    name="descricao",
                    value=EstadoAdmin.sintoma_descricao,
                    on_change=EstadoAdmin.definir_sintoma_descricao,
                    background_color="#FFFFFF",
                    color="#111827",
                    border="1px solid #9CA3AF",
                    _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
                    width="100%",
                ),
                flex="2 1 240px",
                min_width="220px",
            ),
            align="end",
            flex_wrap="wrap",
            gap="12px",
            width="100%",
        ),
        rx.flex(
            rx.button("Salvar sintoma", id="salvar-sintoma", type="submit"),
            rx.cond(
                EstadoAdmin.sintoma_id_edicao != "",
                rx.button(
                    "Cancelar edição",
                    id="cancelar-edicao-sintoma",
                    type="button",
                    variant="outline",
                    color="#111827",
                    border="1px solid #111827",
                    background_color="#FFFFFF",
                    _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
                    on_click=EstadoAdmin.cancelar_edicao_sintoma,
                ),
                rx.fragment(),
            ),
            gap="8px",
            flex_wrap="wrap",
        ),
        id="formulario-sintoma",
        on_submit=EstadoAdmin.salvar_sintoma,
        width="100%",
    )

    formulario_parametros = rx.form(
        rx.flex(
            rx.box(
                rx.text("Modo de gravidade", color="#111827", font_weight="500", margin_bottom="6px"),
                rx.select(
                    ["maior", "soma", "media"],
                    value=EstadoAdmin.modo_gravidade,
                    name="modo_gravidade",
                    on_change=EstadoAdmin.definir_parametro("modo_gravidade"),
                    high_contrast=True,
                    variant="surface",
                    _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
                    width="100%",
                ),
                flex="1 1 220px",
                min_width="220px",
            ),
            *[
                _campo_parametro(_ROTULOS_PARAMETROS[campo], campo)
                for campo in _CAMPOS_NUMERICOS
            ],
            rx.box(
                rx.checkbox(
                    "Exigir motivo de rebaixamento",
                    checked=EstadoAdmin.exigir_motivo_rebaixamento,
                    on_change=EstadoAdmin.definir_exigir_motivo_rebaixamento,
                    high_contrast=True,
                ),
                flex="1 1 220px",
                min_width="220px",
                padding_top="24px",
            ),
            align="end",
            flex_wrap="wrap",
            gap="12px",
            width="100%",
        ),
        rx.flex(
            rx.button("Salvar parâmetros", id="salvar-parametros", type="submit"),
            rx.button(
                "Restaurar padrões",
                id="restaurar-parametros",
                type="button",
                variant="outline",
                color="#111827",
                border="1px solid #111827",
                background_color="#FFFFFF",
                _focus={"outline": "2px solid #166534", "outline_offset": "2px"},
                on_click=EstadoAdmin.restaurar_parametros,
            ),
            gap="8px",
            flex_wrap="wrap",
        ),
        id="formulario-parametros",
        on_submit=EstadoAdmin.salvar_parametros,
        width="100%",
    )

    return layout_base(
        rx.vstack(
            rx.heading("Administração", color="#183b32", size="6"),
            rx.cond(
                EstadoAdmin.mensagem_sucesso != "",
                mensagem(EstadoAdmin.mensagem_sucesso, "sucesso"),
                rx.fragment(),
            ),
            rx.cond(
                EstadoAdmin.mensagem_erro != "",
                mensagem(EstadoAdmin.mensagem_erro, "erro"),
                rx.fragment(),
            ),
            rx.vstack(
                rx.heading("Catálogo de Sintomas", color="#183b32", size="4"),
                rx.text(
                    "Cadastre, edite e controle os sintomas disponíveis.",
                    color="#42574f",
                ),
                formulario_sintoma,
                rx.cond(
                    EstadoAdmin.catalogo_vazio,
                    rx.text("Nenhum sintoma cadastrado.", color="#42574f"),
                    rx.vstack(
                        rx.foreach(EstadoAdmin.sintomas, _linha_sintoma),
                        align_items="stretch",
                        spacing="0",
                        width="100%",
                    ),
                ),
                align_items="start",
                spacing="3",
                width="100%",
            ),
            rx.box(
                width="100%",
                border_bottom="1px solid #9ca3af",
            ),
            rx.vstack(
                rx.heading(
                    "Parâmetros de Priorização",
                    color="#183b32",
                    size="4",
                ),
                rx.text(
                    "Revise os parâmetros ativos de priorização e sessão.",
                    color="#42574f",
                ),
                formulario_parametros,
                align_items="start",
                spacing="3",
                width="100%",
            ),
            rx.box(width="100%", border_bottom="1px solid #9CA3AF"),
            gestao_pacientes(EstadoAdmin),
            align_items="stretch",
            spacing="5",
            width="100%",
        )
    )