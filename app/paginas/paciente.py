"""Portal público de consulta da situação do atendimento pelo paciente."""

import reflex as rx

from app.componentes.layout import layout_base
from app.servicos.atendimentos import consultar_status_paciente


class EstadoPaciente(rx.State):
    """Mantém apenas os dados inseridos e o resultado privado da consulta."""

    cpf_consulta: str = ""
    codigo_consulta: str = ""
    resultado_status: str = ""
    resultado_orientacao: str = ""
    resultado_posicao: str = ""
    resultado_risco: str = ""
    resultado_criterios: str = ""
    resultado_tempo_aguardado: str = ""
    resultado_tempo_estimado: str = ""
    resultado_erro: str = ""

    @rx.var
    def resultado_encontrado(self) -> bool:
        return self.resultado_status != "" and self.resultado_erro == ""

    @rx.event
    def definir_cpf(self, valor: str) -> None:
        self.cpf_consulta = valor

    @rx.event
    def definir_codigo(self, valor: str) -> None:
        self.codigo_consulta = valor

    def _consultar(self) -> None:
        resultado = consultar_status_paciente(
            self.cpf_consulta,
            self.codigo_consulta,
        )
        if resultado.get("erro"):
            self.resultado_status = ""
            self.resultado_orientacao = ""
            self.resultado_posicao = ""
            self.resultado_risco = ""
            self.resultado_criterios = ""
            self.resultado_tempo_aguardado = ""
            self.resultado_tempo_estimado = ""
            self.resultado_erro = str(resultado["erro"])
            return

        self.resultado_erro = ""
        self.resultado_status = str(resultado.get("status", ""))
        self.resultado_orientacao = str(resultado.get("orientacao", ""))
        self.resultado_posicao = str(resultado.get("posicao_ordinal", ""))
        self.resultado_risco = str(resultado.get("classificacao_risco", ""))
        criterios = resultado.get("criterios_legais", ())
        self.resultado_criterios = (
            ", ".join(criterios) if isinstance(criterios, (list, tuple)) and criterios else "Sem prioridade legal"
        )
        self.resultado_tempo_aguardado = str(resultado.get("tempo_aguardado", ""))
        self.resultado_tempo_estimado = str(resultado.get("tempo_estimado", ""))

    @rx.event
    def consultar_atendimento(self) -> None:
        self._consultar()

    @rx.event
    def atualizar_situacao(self) -> None:
        if not self.cpf_consulta or not self.codigo_consulta:
            self.resultado_erro = "Informe CPF e Código do Atendimento."
            return
        self._consultar()


def paciente() -> rx.Component:
    """Apresenta o portal público de consulta do atendimento."""

    formulario = rx.vstack(
        rx.heading("Consulta do Atendimento", color="#183B32", size="6"),
        rx.text(
            "Informe os dados entregues pela recepção.",
            color="#4B5563",
        ),
        rx.box(
            rx.text("CPF", color="#111827", font_weight="500", margin_bottom="6px"),
            rx.input(
                id="cpf-consulta-paciente",
                name="cpf",
                placeholder="000.000.000-00",
                value=EstadoPaciente.cpf_consulta,
                on_change=EstadoPaciente.definir_cpf,
                background_color="#FFFFFF",
                color="#111827",
                border="1px solid #6B7280",
                _placeholder={"color": "#4B5563", "opacity": 1},
                width="100%",
            ),
            width="100%",
        ),
        rx.box(
            rx.text("Código do Atendimento", color="#111827", font_weight="500", margin_bottom="6px"),
            rx.input(
                id="codigo-consulta-paciente",
                name="codigo_atendimento",
                placeholder="Código informado pela recepção",
                value=EstadoPaciente.codigo_consulta,
                on_change=EstadoPaciente.definir_codigo,
                background_color="#FFFFFF",
                color="#111827",
                border="1px solid #6B7280",
                _placeholder={"color": "#4B5563", "opacity": 1},
                width="100%",
            ),
            width="100%",
        ),
        rx.flex(
            rx.button(
                "Consultar Atendimento",
                type="button",
                on_click=EstadoPaciente.consultar_atendimento,
            ),
            rx.button(
                "Atualizar Situação",
                type="button",
                variant="outline",
                color="#111827",
                border="1px solid #6B7280",
                background_color="#FFFFFF",
                on_click=EstadoPaciente.atualizar_situacao,
            ),
            flex_wrap="wrap",
            gap="8px",
            width="100%",
        ),
        rx.cond(
            EstadoPaciente.resultado_erro != "",
            rx.text(EstadoPaciente.resultado_erro, color="#991B1B", role="alert"),
            rx.fragment(),
        ),
        rx.cond(
            EstadoPaciente.resultado_encontrado,
            rx.vstack(
                rx.heading("Situação do atendimento", color="#183B32", size="5"),
                rx.cond(
                    EstadoPaciente.resultado_status == "AGUARDANDO",
                    rx.vstack(
                        rx.text("Posição: ", EstadoPaciente.resultado_posicao, color="#111827", font_weight="600"),
                        rx.text("Risco: ", EstadoPaciente.resultado_risco, color="#111827", font_weight="600"),
                        rx.text("Critérios: ", EstadoPaciente.resultado_criterios, color="#4B5563"),
                        rx.text("Tempo aguardado: ", EstadoPaciente.resultado_tempo_aguardado, " min", color="#4B5563"),
                        rx.text("Estimativa: ", EstadoPaciente.resultado_tempo_estimado, " min", color="#4B5563"),
                        align_items="start",
                        spacing="2",
                        width="100%",
                    ),
                    rx.text(EstadoPaciente.resultado_orientacao, color="#111827", font_weight="600"),
                ),
                rx.text(EstadoPaciente.resultado_orientacao, color="#4B5563"),
                padding="16px",
                border="1px solid #6B7280",
                border_radius="6px",
                background_color="#FFFFFF",
                width="100%",
            ),
            rx.fragment(),
        ),
        align_items="stretch",
        spacing="4",
        width="100%",
        max_width="620px",
        margin="0 auto",
        padding="16px",
    )

    return layout_base(
        formulario,
        mostrar_sair=False,
        mostrar_navegacao=False,
        mostrar_perfil=False,
        protegido=False,
    )
