"""Sanitização, validação e formatação de CPFs fictícios ou informados."""


def sanitizar_cpf(cpf: str) -> str:
    """Remove a máscara usual de CPF e devolve exatamente onze dígitos."""

    if not isinstance(cpf, str):
        raise ValueError("Informe um CPF válido com 11 dígitos.")
    if any(
        not (caractere in "0123456789" or caractere in ".- \t")
        for caractere in cpf
    ):
        raise ValueError("Informe somente dígitos no CPF.")

    digitos = "".join(caractere for caractere in cpf if caractere in "0123456789")
    if len(digitos) != 11:
        raise ValueError("O CPF deve conter 11 dígitos.")
    return digitos


def _calcular_digito_verificador(base: str) -> str:
    peso_inicial = len(base) + 1
    soma = sum(
        int(digito) * peso
        for digito, peso in zip(base, range(peso_inicial, 1, -1))
    )
    resto = (soma * 10) % 11
    return "0" if resto == 10 else str(resto)


def validar_cpf(cpf: str) -> bool:
    """Valida formato, sequências repetidas e os dois dígitos verificadores."""

    try:
        digitos = sanitizar_cpf(cpf)
    except ValueError:
        return False
    if len(set(digitos)) == 1:
        return False

    primeiro = _calcular_digito_verificador(digitos[:9])
    segundo = _calcular_digito_verificador(digitos[:9] + primeiro)
    return digitos[-2:] == primeiro + segundo


def formatar_cpf(cpf: str) -> str:
    """Formata um CPF válido como XXX.XXX.XXX-XX."""

    digitos = sanitizar_cpf(cpf)
    if not validar_cpf(digitos):
        raise ValueError("Informe um CPF com dígitos verificadores válidos.")
    return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"