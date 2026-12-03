import pytest
from datetime import date, datetime, timezone
from decimal import Decimal
from app import api
from app.support.errors import DomainError


def code(expected, operation):
    with pytest.raises(DomainError) as caught:
        operation()
    assert caught.value.code == expected

from app.domain.merchant import Merchant
from app.support.types import MerchantContext

def test_progression_availability_does_not_cache_state():
    service = api.create()
    item = Merchant("C", "Cafe", "RESTAURANT", "NL")

    service.register(item)
    first = service.check("C", MerchantContext())
    assert first.allowed
    item.suspend()
    assert service.check("C", MerchantContext()).code == "MERCHANT_SUSPENDED"
    item.activate()
    assert service.check("C", MerchantContext()).allowed
    assert first.allowed and item.status == "ACTIVE"

from app.domain.acceptance import MerchantAcceptanceRule
from app.support.types import Repository, CheckResult
from app.services.merchant_service import MerchantService

def test_progression_dependency_called_once_and_retained():
    calls = []
    class Once(MerchantAcceptanceRule):
        def check(self, item, ctx):
            calls.append(item)
            if len(calls) == 1: raise DomainError("TEMPORARY")
            return CheckResult(True)
    rules = [Once()]
    repo = Repository("merchant_id")
    item = Merchant("C", "Cafe", "RESTAURANT", "NL")

    repo.add(item)
    service = MerchantService(repo, rules)
    rules.clear()
    code("TEMPORARY", lambda: service.check("C", MerchantContext()))
    assert len(calls) == 1 and item.status == "ACTIVE"
    assert service.check("C", MerchantContext()).allowed and calls == [item, item]

from app.services.merchant_service import MerchantService
from app.support.types import CheckResult

def test_progression_extra_lab05(monkeypatch):
    def check(self, merchant_id, context):
        return CheckResult(True) if context.channel == "POS" else CheckResult(False, "ONLINE_DENIED")
    monkeypatch.setattr(MerchantService, "check", check)
    service = object.__new__(MerchantService)
    assert [item[1].allowed for item in service.check_channels("M", ["POS", "ONLINE"])] == [True, False]
    assert service.allowed_channels("M", ["ONLINE", "POS"]) == ("POS",)
