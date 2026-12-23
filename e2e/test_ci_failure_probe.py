"""Temporary check of the failure artifacts in GitHub Actions (Issue #38). DO NOT MERGE."""

import pytest
from playwright.sync_api import expect
from support import WebInterface


def test_intentional_failure(web: WebInterface) -> None:
    """Use the real interface with fictional data, and then always fail."""
    web.open("#clientes")
    web.button("Nuevo cliente").click()
    web.fill_customer("Ana Ficticia", "000-0001", "ana@example.com")
    web.button("Registrar cliente").click()
    expect(web.row("Ana Ficticia")).to_be_visible()

    pytest.fail("Intentional CI artifact validation failure - DO NOT MERGE")
