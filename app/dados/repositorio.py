"""Repositório único em memória para dados compartilhados entre sessões."""

from copy import deepcopy
from dataclasses import fields
from datetime import datetime, timedelta
import re
from threading import RLock
from typing import Callable, TypeVar, cast
from uuid import uuid4

from app.dominio.cpf import sanitizar_cpf, validar_cpf
from app.dominio.modelos import (
    Atendimento,
    Paciente,
    RegistroAuditoria,
    SessaoAutenticada,
    Sintoma,
    StatusAtendimento,
    TentativaLogin,
    normalizar_nome_sintoma,
)


T = TypeVar("T")


def normalizar_codigo_atendimento(codigo: str) -> str:
    """Normaliza código público removendo espaços e caixa."""

    if not isinstance(codigo, str):
        return ""
    return "-".join(codigo.strip().upper().split()).casefold()


class RepositorioMemoria:
    """Coordena CRUD, configuração e reset com proteção contra concorrência."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._colecoes: dict[str, dict[str, object]] = {}
        self._configuracoes: dict[str, object] = {}

    def criar(
        self,
        colecao: str,
        registro: T,
        identificador: str | None = None,
    ) -> T:
        """Insere um registro novo e rejeita identificadores duplicados."""

        chave = identificador or getattr(registro, "id", None)
        if not isinstance(chave, str) or not chave:
            raise ValueError("O registro precisa de um identificador textual.")

        with self._lock:
            registros = self._colecoes.setdefault(colecao, {})
            if chave in registros:
                raise ValueError(f"Já existe um registro com o identificador {chave}.")
            self._validar_email_unico(colecao, registros, registro)
            registros[chave] = deepcopy(registro)
            return cast(T, deepcopy(registros[chave]))

    def obter(self, colecao: str, identificador: str) -> object | None:
        """Devolve uma cópia do registro ou None quando ele não existe."""

        with self._lock:
            registro = self._colecoes.get(colecao, {}).get(identificador)
            return deepcopy(registro) if registro is not None else None

    def listar(self, colecao: str) -> list[object]:
        """Devolve cópias dos registros de uma coleção."""

        with self._lock:
            return deepcopy(list(self._colecoes.get(colecao, {}).values()))

    def atualizar(
        self,
        colecao: str,
        identificador: str,
        registro: T,
    ) -> T:
        """Substitui um registro existente sem expor referências mutáveis."""

        with self._lock:
            registros = self._colecoes.get(colecao, {})
            if identificador not in registros:
                raise ValueError(f"Não existe registro com o identificador {identificador}.")
            chave_registro = getattr(registro, "id", identificador)
            if chave_registro != identificador:
                raise ValueError("O identificador do registro não pode ser alterado.")
            self._validar_email_unico(
                colecao,
                registros,
                registro,
                ignorar_identificador=identificador,
            )
            registros[identificador] = deepcopy(registro)
            return cast(T, deepcopy(registros[identificador]))

    def listar_pacientes(self) -> list[Paciente]:
        """Lista cópias dos pacientes armazenados."""

        with self._lock:
            pacientes = [
                registro
                for registro in self._colecoes.get("pacientes", {}).values()
                if isinstance(registro, Paciente)
            ]
            return cast(list[Paciente], deepcopy(pacientes))

    def obter_paciente(self, identificador: str) -> Paciente | None:
        """Obtém uma cópia do paciente pelo identificador interno."""

        with self._lock:
            paciente = self._colecoes.get("pacientes", {}).get(identificador)
            return deepcopy(paciente) if isinstance(paciente, Paciente) else None

    def obter_paciente_por_cpf(self, cpf: str) -> Paciente | None:
        """Obtém um paciente pelo CPF válido, com ou sem máscara."""

        if not validar_cpf(cpf):
            return None
        cpf_sanitizado = sanitizar_cpf(cpf)
        with self._lock:
            for registro in self._colecoes.get("pacientes", {}).values():
                if isinstance(registro, Paciente) and registro.cpf == cpf_sanitizado:
                    return deepcopy(registro)
        return None

    def buscar_pacientes_por_nome(self, trecho: str) -> list[Paciente]:
        """Busca pacientes por trecho do nome sem distinguir caixa."""

        if not isinstance(trecho, str):
            return []
        consulta = " ".join(trecho.split()).casefold()
        with self._lock:
            pacientes = [
                registro
                for registro in self._colecoes.get("pacientes", {}).values()
                if isinstance(registro, Paciente)
                and consulta in " ".join(registro.nome.split()).casefold()
            ]
            return cast(list[Paciente], deepcopy(pacientes))

    @staticmethod
    def _validar_cpf_paciente_unico(
        registros: dict[str, object],
        paciente: Paciente,
        *,
        ignorar_identificador: str | None = None,
    ) -> None:
        for identificador, registro in registros.items():
            if identificador == ignorar_identificador or not isinstance(registro, Paciente):
                continue
            if registro.cpf == paciente.cpf:
                raise ValueError("Já existe paciente cadastrado com esse CPF.")

    def criar_paciente(self, paciente: Paciente) -> Paciente:
        """Cria paciente com CPF válido e único sob o lock compartilhado."""

        if not isinstance(paciente, Paciente) or not paciente.id:
            raise ValueError("O paciente precisa de um identificador válido.")
        if not validar_cpf(paciente.cpf):
            raise ValueError("Informe um CPF válido para o paciente.")

        novo = deepcopy(paciente)
        novo.cpf = sanitizar_cpf(novo.cpf)
        with self._lock:
            registros = self._colecoes.setdefault("pacientes", {})
            if novo.id in registros:
                raise ValueError(f"Já existe um paciente com o identificador {novo.id}.")
            self._validar_cpf_paciente_unico(registros, novo)
            registros[novo.id] = deepcopy(novo)
            return deepcopy(novo)

    def atualizar_paciente(self, paciente: Paciente) -> Paciente:
        """Atualiza dados preservando CPF e número atribuídos ao paciente."""

        if not isinstance(paciente, Paciente) or not paciente.id:
            raise ValueError("O paciente precisa de um identificador válido.")

        with self._lock:
            registros = self._colecoes.get("pacientes", {})
            anterior = registros.get(paciente.id)
            if not isinstance(anterior, Paciente):
                raise ValueError("O paciente informado não existe.")

            atualizado = deepcopy(paciente)
            atualizado.cpf = anterior.cpf
            atualizado.numero_paciente = anterior.numero_paciente
            self._validar_cpf_paciente_unico(
                registros,
                atualizado,
                ignorar_identificador=paciente.id,
            )
            registros[paciente.id] = deepcopy(atualizado)
            return deepcopy(atualizado)

    def criar_paciente_auditado(
        self,
        paciente: Paciente,
        *,
        usuario_id: str,
        agora: datetime,
    ) -> Paciente:
        """Cria e audita um paciente atomicamente, sem gravar valores pessoais."""

        with self._lock:
            criado = self.criar_paciente(paciente)
            detalhes = {
                campo: "informado"
                for campo in (
                    "nome",
                    "data_nascimento",
                    "telefone",
                    "gestante",
                    "pcd",
                    "lactante_ou_colo",
                )
            }
            try:
                self._registrar_evento_operacao(
                    usuario_id=usuario_id,
                    acao="paciente_criado",
                    entidade="Paciente",
                    entidade_id=criado.id,
                    detalhes=detalhes,
                    agora=agora,
                )
            except Exception:
                self._colecoes["pacientes"].pop(criado.id, None)
                raise
            return criado

    def atualizar_paciente_auditado(
        self,
        paciente: Paciente,
        *,
        usuario_id: str,
        agora: datetime,
    ) -> Paciente:
        """Atualiza e audita somente os nomes dos campos alterados."""

        with self._lock:
            anterior = self._colecoes.get("pacientes", {}).get(paciente.id)
            if not isinstance(anterior, Paciente):
                raise ValueError("O paciente informado não existe.")
            anterior = deepcopy(anterior)
            campos = (
                "nome",
                "data_nascimento",
                "telefone",
                "gestante",
                "pcd",
                "lactante_ou_colo",
            )
            detalhes = {
                campo: "alterado"
                for campo in campos
                if getattr(anterior, campo) != getattr(paciente, campo)
            }
            if not detalhes:
                return anterior

            atualizado = self.atualizar_paciente(paciente)
            try:
                self._registrar_evento_operacao(
                    usuario_id=usuario_id,
                    acao="paciente_atualizado",
                    entidade="Paciente",
                    entidade_id=atualizado.id,
                    detalhes=detalhes,
                    agora=agora,
                )
            except Exception:
                self._colecoes["pacientes"][anterior.id] = deepcopy(anterior)
                raise
            return atualizado

    @staticmethod
    def _validar_email_unico(
        colecao: str,
        registros: dict[str, object],
        registro: object,
        ignorar_identificador: str | None = None,
    ) -> None:
        if colecao != "usuarios":
            return

        email = getattr(registro, "email", "")
        if not isinstance(email, str) or not email:
            return

        email_normalizado = email.strip().lower()
        for identificador, existente in registros.items():
            if identificador == ignorar_identificador:
                continue
            email_existente = getattr(existente, "email", "")
            if isinstance(email_existente, str) and email_existente.strip().lower() == email_normalizado:
                raise ValueError("Já existe um usuário com esse e-mail.")

    def remover(self, colecao: str, identificador: str) -> bool:
        """Remove um registro e informa se ele existia."""

        with self._lock:
            registros = self._colecoes.get(colecao, {})
            return registros.pop(identificador, None) is not None

    def listar_sintomas(self, *, apenas_ativos: bool = False) -> list[Sintoma]:
        """Lista sintomas sem expor referências mutáveis do repositório."""

        with self._lock:
            sintomas = [
                registro
                for registro in self._colecoes.get("sintomas", {}).values()
                if isinstance(registro, Sintoma)
                and (not apenas_ativos or registro.ativo)
            ]
            return cast(list[Sintoma], deepcopy(sintomas))

    def obter_sintoma(self, identificador: str) -> Sintoma | None:
        """Obtém uma cópia do sintoma pelo identificador."""

        with self._lock:
            sintoma = self._colecoes.get("sintomas", {}).get(identificador)
            return deepcopy(sintoma) if isinstance(sintoma, Sintoma) else None

    @staticmethod
    def _validar_nome_sintoma_unico(
        registros: dict[str, object],
        sintoma: Sintoma,
        ignorar_identificador: str | None = None,
    ) -> None:
        nome_normalizado = normalizar_nome_sintoma(sintoma.nome)
        for identificador, registro in registros.items():
            if identificador == ignorar_identificador or not isinstance(registro, Sintoma):
                continue
            if normalizar_nome_sintoma(registro.nome) == nome_normalizado:
                raise ValueError("Já existe um sintoma com esse nome.")

    def criar_sintoma(self, sintoma: Sintoma) -> Sintoma:
        """Cria um sintoma e valida id/nome único sob o mesmo lock."""

        if not isinstance(sintoma, Sintoma) or not sintoma.id:
            raise ValueError("O sintoma precisa de um identificador válido.")

        with self._lock:
            registros = self._colecoes.setdefault("sintomas", {})
            if sintoma.id in registros:
                raise ValueError(f"Já existe um sintoma com o identificador {sintoma.id}.")
            self._validar_nome_sintoma_unico(registros, sintoma)
            registros[sintoma.id] = deepcopy(sintoma)
            return cast(Sintoma, deepcopy(registros[sintoma.id]))

    def atualizar_sintoma(self, sintoma: Sintoma) -> Sintoma:
        """Atualiza um sintoma existente e preserva sua identidade."""

        if not isinstance(sintoma, Sintoma) or not sintoma.id:
            raise ValueError("O sintoma precisa de um identificador válido.")

        with self._lock:
            registros = self._colecoes.get("sintomas", {})
            if not isinstance(registros.get(sintoma.id), Sintoma):
                raise ValueError("O sintoma informado não existe.")
            self._validar_nome_sintoma_unico(
                registros,
                sintoma,
                ignorar_identificador=sintoma.id,
            )
            registros[sintoma.id] = deepcopy(sintoma)
            return cast(Sintoma, deepcopy(registros[sintoma.id]))

    def alterar_status_sintoma(self, identificador: str, ativo: bool) -> Sintoma:
        """Ativa ou desativa um sintoma sem remover referências históricas."""

        if not isinstance(ativo, bool):
            raise ValueError("O estado do sintoma deve ser ativo ou inativo.")

        with self._lock:
            sintoma = self._colecoes.get("sintomas", {}).get(identificador)
            if not isinstance(sintoma, Sintoma):
                raise ValueError("O sintoma informado não existe.")
            atualizado = deepcopy(sintoma)
            atualizado.ativo = ativo
            return self.atualizar_sintoma(atualizado)

    @staticmethod
    def _texto_auditoria(valor: object) -> str:
        if valor is None:
            return ""
        valor_enumerado = getattr(valor, "value", valor)
        if isinstance(valor_enumerado, bool):
            return "true" if valor_enumerado else "false"
        return str(valor_enumerado)

    def _registrar_evento_operacao(
        self,
        *,
        usuario_id: str,
        acao: str,
        entidade: str,
        entidade_id: str,
        detalhes: dict[str, str],
        agora: datetime,
    ) -> RegistroAuditoria:
        """Registra uma mutação permitida usando detalhes previamente filtrados."""

        campos_sintoma = {"nome", "gravidade", "descricao", "ativo"}
        if entidade == "Sintoma":
            campos_permitidos = campos_sintoma
            acoes_permitidas = {
                "sintoma_criado",
                "sintoma_atualizado",
                "sintoma_status_alterado",
            }
        elif entidade == "Parametros":
            from app.dominio.parametros import ParametrosPrioridade

            campos_permitidos = {campo.name for campo in fields(ParametrosPrioridade)}
            acoes_permitidas = {"parametros_atualizados", "parametros_restaurados"}
        elif entidade == "Paciente":
            campos_permitidos = {
                "nome",
                "data_nascimento",
                "telefone",
                "gestante",
                "pcd",
                "lactante_ou_colo",
            }
            acoes_permitidas = {"paciente_criado", "paciente_atualizado"}
        elif entidade == "Atendimento":
            campos_permitidos = {
                "status",
                "pontuacao_total",
                "classificacao_risco",
                "motivo",
            }
            acoes_permitidas = {"atendimento_aberto", "atendimento_cancelado", "atendimento_atualizado"}
        elif entidade == "ConsultaPaciente":
            campos_permitidos = {"resultado", "status_consulta"}
            acoes_permitidas = {"consulta_paciente_realizada", "consulta_paciente_tentada"}
        else:
            raise ValueError("A entidade da auditoria não é permitida.")

        if (
            (
                entidade == "ConsultaPaciente"
                and usuario_id is not None
            )
            or (
                entidade != "ConsultaPaciente"
                and (not isinstance(usuario_id, str) or not usuario_id)
            )
            or acao not in acoes_permitidas
            or not entidade_id
            or not set(detalhes).issubset(campos_permitidos)
            or not all(isinstance(valor, str) for valor in detalhes.values())
        ):
            raise ValueError("Os detalhes da auditoria não são válidos.")

        registro = RegistroAuditoria(
            id=f"auditoria-{uuid4().hex}",
            usuario_id=usuario_id,
            acao=acao,
            entidade=entidade,
            entidade_id=entidade_id,
            criado_em=agora,
            detalhes=deepcopy(detalhes),
        )
        self._colecoes.setdefault("auditoria", {})[registro.id] = deepcopy(registro)
        return deepcopy(registro)

    def criar_sintoma_auditado(
        self,
        sintoma: Sintoma,
        *,
        usuario_id: str,
        agora: datetime,
    ) -> Sintoma:
        """Cria e audita um sintoma atomicamente sob o lock compartilhado."""

        with self._lock:
            criado = self.criar_sintoma(sintoma)
            detalhes = {
                "nome": self._texto_auditoria(criado.nome),
                "gravidade": self._texto_auditoria(criado.gravidade),
                "descricao": self._texto_auditoria(criado.descricao),
                "ativo": self._texto_auditoria(criado.ativo),
            }
            try:
                self._registrar_evento_operacao(
                    usuario_id=usuario_id,
                    acao="sintoma_criado",
                    entidade="Sintoma",
                    entidade_id=criado.id,
                    detalhes=detalhes,
                    agora=agora,
                )
            except Exception:
                self._colecoes["sintomas"].pop(criado.id, None)
                raise
            return criado

    def atualizar_sintoma_auditado(
        self,
        sintoma: Sintoma,
        *,
        usuario_id: str,
        agora: datetime,
    ) -> Sintoma:
        """Atualiza e audita somente os campos alterados de um sintoma."""

        with self._lock:
            anterior = self._colecoes.get("sintomas", {}).get(sintoma.id)
            if not isinstance(anterior, Sintoma):
                raise ValueError("O sintoma informado não existe.")
            anterior = deepcopy(anterior)
            detalhes = {
                campo: self._texto_auditoria(getattr(sintoma, campo))
                for campo in ("nome", "gravidade", "descricao", "ativo")
                if getattr(anterior, campo) != getattr(sintoma, campo)
            }
            if not detalhes:
                return anterior

            atualizado = self.atualizar_sintoma(sintoma)
            try:
                self._registrar_evento_operacao(
                    usuario_id=usuario_id,
                    acao="sintoma_atualizado",
                    entidade="Sintoma",
                    entidade_id=atualizado.id,
                    detalhes=detalhes,
                    agora=agora,
                )
            except Exception:
                self._colecoes["sintomas"][anterior.id] = deepcopy(anterior)
                raise
            return atualizado

    def alterar_status_sintoma_auditado(
        self,
        identificador: str,
        ativo: bool,
        *,
        usuario_id: str,
        agora: datetime,
    ) -> Sintoma:
        """Altera e audita o estado ativo sem remover o sintoma."""

        if not isinstance(ativo, bool):
            raise ValueError("O estado do sintoma deve ser ativo ou inativo.")

        with self._lock:
            anterior = self._colecoes.get("sintomas", {}).get(identificador)
            if not isinstance(anterior, Sintoma):
                raise ValueError("O sintoma informado não existe.")
            anterior = deepcopy(anterior)
            if anterior.ativo is ativo:
                return anterior

            atualizado = self.alterar_status_sintoma(identificador, ativo)
            try:
                self._registrar_evento_operacao(
                    usuario_id=usuario_id,
                    acao="sintoma_status_alterado",
                    entidade="Sintoma",
                    entidade_id=identificador,
                    detalhes={"ativo": self._texto_auditoria(ativo)},
                    agora=agora,
                )
            except Exception:
                self._colecoes["sintomas"][identificador] = deepcopy(anterior)
                raise
            return atualizado

    def salvar_parametros_auditados(
        self,
        parametros: object,
        *,
        usuario_id: str,
        agora: datetime,
        restaurando: bool = False,
    ) -> object:
        """Persiste parâmetros e audita os valores alterados como uma operação."""

        from app.dominio.parametros import (
            CHAVE_PARAMETROS,
            PARAMETROS_PADRAO,
            ParametrosPrioridade,
        )

        if not isinstance(parametros, ParametrosPrioridade):
            raise ValueError("A configuração de parâmetros não é válida.")

        with self._lock:
            havia_valor = CHAVE_PARAMETROS in self._configuracoes
            anterior = deepcopy(self._configuracoes.get(CHAVE_PARAMETROS, PARAMETROS_PADRAO))
            detalhes = {
                campo.name: self._texto_auditoria(getattr(parametros, campo.name))
                for campo in fields(ParametrosPrioridade)
                if getattr(anterior, campo.name) != getattr(parametros, campo.name)
            }
            if not detalhes:
                return deepcopy(anterior)

            self._configuracoes[CHAVE_PARAMETROS] = deepcopy(parametros)
            try:
                self._registrar_evento_operacao(
                    usuario_id=usuario_id,
                    acao="parametros_restaurados" if restaurando else "parametros_atualizados",
                    entidade="Parametros",
                    entidade_id=CHAVE_PARAMETROS,
                    detalhes=detalhes,
                    agora=agora,
                )
            except Exception:
                if havia_valor:
                    self._configuracoes[CHAVE_PARAMETROS] = anterior
                else:
                    self._configuracoes.pop(CHAVE_PARAMETROS, None)
                raise
            return deepcopy(parametros)

    def obter_tentativa_login(
        self,
        email_normalizado: str,
        agora: datetime,
    ) -> TentativaLogin | None:
        """Lê tentativas e limpa bloqueios já encerrados atomicamente."""

        with self._lock:
            tentativas = self._colecoes.get("tentativas_login", {})
            tentativa = cast(TentativaLogin | None, tentativas.get(email_normalizado))
            if tentativa is not None and tentativa.bloqueado_ate is not None:
                if agora >= tentativa.bloqueado_ate:
                    del tentativas[email_normalizado]
                    return None
            return deepcopy(tentativa)

    def registrar_falha_login(
        self,
        email_normalizado: str,
        agora: datetime,
        max_tentativas: int,
        tempo_bloqueio_min: int,
    ) -> TentativaLogin:
        """Incrementa falhas e estabelece bloqueio sob um único lock."""

        if max_tentativas <= 0 or tempo_bloqueio_min <= 0:
            raise ValueError("Os limites de tentativas e bloqueio devem ser maiores que zero.")

        with self._lock:
            tentativas = self._colecoes.setdefault("tentativas_login", {})
            atual = cast(TentativaLogin | None, tentativas.get(email_normalizado))
            if atual is not None and atual.bloqueado_ate is not None:
                if agora < atual.bloqueado_ate:
                    return cast(TentativaLogin, deepcopy(atual))
                atual = None

            falhas = (atual.falhas_consecutivas if atual is not None else 0) + 1
            bloqueado_ate = (
                agora + timedelta(minutes=tempo_bloqueio_min)
                if falhas >= max_tentativas
                else None
            )
            resultado = TentativaLogin(
                id=email_normalizado,
                falhas_consecutivas=falhas,
                bloqueado_ate=bloqueado_ate,
            )
            tentativas[email_normalizado] = deepcopy(resultado)
            return deepcopy(resultado)

    def limpar_tentativas_login(self, email_normalizado: str) -> bool:
        """Zera o estado de falhas após autenticação válida."""

        with self._lock:
            tentativas = self._colecoes.get("tentativas_login", {})
            return tentativas.pop(email_normalizado, None) is not None

    def criar_sessao(self, sessao: SessaoAutenticada) -> SessaoAutenticada:
        """Armazena uma sessão indexada pelo digest opaco do token."""

        with self._lock:
            sessoes = self._colecoes.setdefault("sessoes", {})
            if sessao.id in sessoes:
                raise ValueError("Já existe uma sessão com esse identificador.")
            sessoes[sessao.id] = deepcopy(sessao)
            return cast(SessaoAutenticada, deepcopy(sessoes[sessao.id]))

    def renovar_sessao(
        self,
        digest_token: str,
        agora: datetime,
        tempo_sessao_min: int,
    ) -> tuple[SessaoAutenticada | None, bool]:
        """Valida e renova atividade, ou remove sessão expirada atomicamente."""

        if tempo_sessao_min <= 0:
            raise ValueError("O tempo de sessão deve ser maior que zero.")

        with self._lock:
            sessoes = self._colecoes.get("sessoes", {})
            sessao = cast(SessaoAutenticada | None, sessoes.get(digest_token))
            if sessao is None:
                return None, False

            if agora - sessao.ultima_atividade >= timedelta(minutes=tempo_sessao_min):
                del sessoes[digest_token]
                return None, True

            sessao_atualizada = deepcopy(sessao)
            sessao_atualizada.ultima_atividade = agora
            sessoes[digest_token] = sessao_atualizada
            return deepcopy(sessao_atualizada), False

    def invalidar_sessao(self, digest_token: str) -> SessaoAutenticada | None:
        """Remove e devolve a sessão para impedir sua reutilização."""

        with self._lock:
            sessoes = self._colecoes.get("sessoes", {})
            sessao = sessoes.pop(digest_token, None)
            return cast(SessaoAutenticada | None, deepcopy(sessao))

    def registrar_evento_autenticacao(
        self,
        acao: str,
        usuario_id: str | None,
        agora: datetime,
    ) -> RegistroAuditoria:
        """Audita somente categorias permitidas e identificadores internos."""

        acoes_permitidas = {
            "login_sucesso",
            "login_falhou",
            "login_bloqueado",
            "logout",
        }
        if acao not in acoes_permitidas:
            raise ValueError("A ação de autenticação não é permitida na auditoria.")

        registro = RegistroAuditoria(
            id=f"auditoria-{uuid4().hex}",
            usuario_id=usuario_id,
            acao=acao,
            entidade="Autenticacao",
            entidade_id=usuario_id or "",
            criado_em=agora,
        )
        return self.criar("auditoria", registro)

    def registrar_evento_acesso_negado(
        self,
        usuario_id: str | None,
        operacao: str,
        agora: datetime,
    ) -> RegistroAuditoria:
        """Audita uma operação negada sem aceitar dados livres como identificador."""

        if not isinstance(operacao, str) or re.fullmatch(r"[a-z][a-z0-9_]{0,63}", operacao) is None:
            raise ValueError("A operação de autorização deve ser um identificador técnico válido.")

        registro = RegistroAuditoria(
            id=f"auditoria-{uuid4().hex}",
            usuario_id=usuario_id,
            acao="acesso_negado",
            entidade="Operacao",
            entidade_id=operacao,
            criado_em=agora,
        )
        return self.criar("auditoria", registro)

    def obter_configuracao(self, chave: str, padrao: T) -> T:
        """Lê uma configuração protegida pelo mesmo lock do repositório."""

        with self._lock:
            valor = self._configuracoes.get(chave, padrao)
            return cast(T, deepcopy(valor))

    def salvar_configuracao(self, chave: str, valor: object) -> None:
        """Salva uma configuração compartilhada sob o lock."""

        with self._lock:
            self._configuracoes[chave] = deepcopy(valor)

    def atualizar_configuracao(
        self,
        chave: str,
        padrao: T,
        transformacao: Callable[[T], T],
    ) -> T:
        """Lê, valida e grava uma configuração em uma única transação."""

        with self._lock:
            atual = cast(T, deepcopy(self._configuracoes.get(chave, padrao)))
            atualizado = transformacao(atual)
            self._configuracoes[chave] = deepcopy(atualizado)
            return cast(T, deepcopy(atualizado))

    def restaurar_estado_inicial(self) -> None:
        """Limpa as coleções e reconstroi o estado definido pelo seed."""

        with self._lock:
            self._colecoes.clear()
            self._configuracoes.clear()
            from app.dados.seed import carregar_seed

            carregar_seed(self)

    def listar_atendimentos(self) -> list[Atendimento]:
        """Lista cópias dos atendimentos armazenados."""

        with self._lock:
            atendimentos = [
                registro
                for registro in self._colecoes.get("atendimentos", {}).values()
                if isinstance(registro, Atendimento)
            ]
            return cast(list[Atendimento], deepcopy(atendimentos))

    def obter_atendimento(self, identificador: str) -> Atendimento | None:
        """Obtém uma cópia de um atendimento pelo identificador."""

        with self._lock:
            atendimento = self._colecoes.get("atendimentos", {}).get(identificador)
            return deepcopy(atendimento) if isinstance(atendimento, Atendimento) else None

    def listar_atendimentos_ativos_do_paciente(self, paciente_id: str) -> list[Atendimento]:
        """Lista atendimentos ativos de um paciente sem expor referências mutáveis."""

        with self._lock:
            ativos = []
            for registro in self._colecoes.get("atendimentos", {}).values():
                if (
                    isinstance(registro, Atendimento)
                    and registro.paciente_id == paciente_id
                    and registro.status in {
                        StatusAtendimento.AGUARDANDO,
                        StatusAtendimento.EM_ATENDIMENTO,
                    }
                ):
                    ativos.append(registro)
            return cast(list[Atendimento], deepcopy(ativos))

    def criar_atendimento(self, atendimento: Atendimento) -> Atendimento:
        """Cria um atendimento validando id e duplicidade ativa sob o mesmo lock."""

        if not isinstance(atendimento, Atendimento):
            raise ValueError("O atendimento informado não é válido.")

        with self._lock:
            registros = self._colecoes.setdefault("atendimentos", {})
            if atendimento.id in registros:
                raise ValueError(f"Já existe um atendimento com o identificador {atendimento.id}.")
            for registro in registros.values():
                if (
                    isinstance(registro, Atendimento)
                    and registro.paciente_id == atendimento.paciente_id
                    and registro.status in {
                        StatusAtendimento.AGUARDANDO,
                        StatusAtendimento.EM_ATENDIMENTO,
                    }
                ):
                    raise ValueError("O paciente já possui um atendimento ativo.")
            registros[atendimento.id] = deepcopy(atendimento)
            return cast(Atendimento, deepcopy(registros[atendimento.id]))

    def atualizar_atendimento(self, atendimento: Atendimento) -> Atendimento:
        """Atualiza um atendimento existente preservando seu identificador."""

        if not isinstance(atendimento, Atendimento):
            raise ValueError("O atendimento informado não é válido.")

        with self._lock:
            registros = self._colecoes.get("atendimentos", {})
            if atendimento.id not in registros:
                raise ValueError("O atendimento informado não existe.")
            registros[atendimento.id] = deepcopy(atendimento)
            return cast(Atendimento, deepcopy(registros[atendimento.id]))

    def criar_atendimento_auditado(
        self,
        atendimento: Atendimento,
        *,
        usuario_id: str,
        agora: datetime,
        capacidade_fila: int | None = None,
    ) -> Atendimento:
        """Cria e audita um atendimento de forma transacional sob o lock."""

        with self._lock:
            if capacidade_fila is not None:
                if not isinstance(capacidade_fila, int) or isinstance(capacidade_fila, bool) or capacidade_fila < 1:
                    raise ValueError("A capacidade da fila deve ser válida.")
                ativos = sum(
                    1
                    for registro in self._colecoes.get("atendimentos", {}).values()
                    if isinstance(registro, Atendimento)
                    and registro.status in {
                        StatusAtendimento.AGUARDANDO,
                        StatusAtendimento.EM_ATENDIMENTO,
                    }
                )
                if ativos >= capacidade_fila:
                    raise ValueError("A capacidade da fila foi atingida.")
            criado = self.criar_atendimento(atendimento)
            detalhes = {
                "status": self._texto_auditoria(criado.status),
                "pontuacao_total": self._texto_auditoria(criado.pontuacao_total),
                "classificacao_risco": self._texto_auditoria(criado.classificacao_risco),
            }
            try:
                self._registrar_evento_operacao(
                    usuario_id=usuario_id,
                    acao="atendimento_aberto",
                    entidade="Atendimento",
                    entidade_id=criado.id,
                    detalhes=detalhes,
                    agora=agora,
                )
            except Exception:
                self._colecoes["atendimentos"].pop(criado.id, None)
                raise
            return criado

    def atualizar_atendimento_auditado(
        self,
        atendimento: Atendimento,
        *,
        usuario_id: str,
        agora: datetime,
    ) -> Atendimento:
        """Atualiza e audita somente os campos alterados de um atendimento."""

        with self._lock:
            anterior = self._colecoes.get("atendimentos", {}).get(atendimento.id)
            if not isinstance(anterior, Atendimento):
                raise ValueError("O atendimento informado não existe.")
            anterior = deepcopy(anterior)
            detalhes = {
                campo: self._texto_auditoria(getattr(atendimento, campo))
                for campo in ("status", "pontuacao_total", "classificacao_risco")
                if getattr(anterior, campo) != getattr(atendimento, campo)
            }
            if not detalhes:
                return anterior

            atualizado = self.atualizar_atendimento(atendimento)
            try:
                self._registrar_evento_operacao(
                    usuario_id=usuario_id,
                    acao="atendimento_atualizado",
                    entidade="Atendimento",
                    entidade_id=atualizado.id,
                    detalhes=detalhes,
                    agora=agora,
                )
            except Exception:
                self._colecoes["atendimentos"][anterior.id] = deepcopy(anterior)
                raise
            return atualizado

    def cancelar_atendimento_auditado(
        self,
        identificador: str,
        *,
        motivo: str,
        usuario_id: str,
        agora: datetime,
    ) -> Atendimento:
        """Cancela atendimento aguardando e audita a operação atomicamente."""

        motivo_normalizado = " ".join(motivo.split()) if isinstance(motivo, str) else ""
        if not motivo_normalizado:
            raise ValueError("Informe o motivo do cancelamento.")

        with self._lock:
            atual = self._colecoes.get("atendimentos", {}).get(identificador)
            if not isinstance(atual, Atendimento):
                raise ValueError("O atendimento informado não existe.")
            if atual.status is not StatusAtendimento.AGUARDANDO:
                raise ValueError("Somente atendimentos AGUARDANDO podem ser cancelados.")

            anterior = deepcopy(atual)
            cancelado = deepcopy(atual)
            cancelado.status = StatusAtendimento.CANCELADO
            cancelado.data_hora_fim = agora
            cancelado.observacoes = (
                f"{cancelado.observacoes}\nCancelamento: {motivo_normalizado}".strip()
            )
            registros = self._colecoes.setdefault("atendimentos", {})
            registros[identificador] = deepcopy(cancelado)
            try:
                self._registrar_evento_operacao(
                    usuario_id=usuario_id,
                    acao="atendimento_cancelado",
                    entidade="Atendimento",
                    entidade_id=identificador,
                    detalhes={"status": "cancelado", "motivo": motivo_normalizado},
                    agora=agora,
                )
            except Exception:
                registros[identificador] = anterior
                raise
            return cast(Atendimento, deepcopy(cancelado))

    @staticmethod
    def normalizar_codigo_atendimento(codigo: str) -> str:
        """Normaliza código público removendo espaços e caixa."""

        if not isinstance(codigo, str):
            return ""
        return "-".join(codigo.strip().upper().split()).casefold()

    def obter_atendimento_por_codigo(self, codigo: str) -> Atendimento | None:
        """Localiza um atendimento por código normalizado sem retornar dados por compatibilidade."""

        codigo_normalizado = normalizar_codigo_atendimento(codigo)
        if not codigo_normalizado:
            return None
        with self._lock:
            for registro in self._colecoes.get("atendimentos", {}).values():
                if (
                    isinstance(registro, Atendimento)
                    and normalizar_codigo_atendimento(registro.id) == codigo_normalizado
                ):
                    return deepcopy(registro)
            return None

    def registrar_consulta_paciente(
        self,
        *,
        atendimento_id: str | None,
        realizada: bool,
        agora: datetime,
    ) -> RegistroAuditoria:
        """Audita consulta pública sem CPF, código completo ou dados de terceiros."""

        return self._registrar_evento_operacao(
            usuario_id=None,
            acao="consulta_paciente_realizada" if realizada else "consulta_paciente_tentada",
            entidade="ConsultaPaciente",
            entidade_id="consulta-publica",
            detalhes={
                "resultado": "encontrado" if realizada else "sem_correspondencia_segura",
                "status_consulta": "validado" if realizada else "tentativa_segura",
            },
            agora=agora,
        )


_repositorio = RepositorioMemoria()
_bloqueio_inicializacao_seed = RLock()
_seed_carregado = False


def inicializar_repositorio() -> RepositorioMemoria:
    """Carrega o seed uma vez e devolve o repositório compartilhado."""

    global _seed_carregado
    with _bloqueio_inicializacao_seed:
        if not _seed_carregado:
            _seed_carregado = True
            try:
                from app.dados.seed import carregar_seed

                carregar_seed(_repositorio)
            except Exception:
                _seed_carregado = False
                raise
    return _repositorio


def obter_repositorio() -> RepositorioMemoria:
    """Devolve o repositório compartilhado depois de garantir o seed."""

    return inicializar_repositorio()


inicializar_repositorio()