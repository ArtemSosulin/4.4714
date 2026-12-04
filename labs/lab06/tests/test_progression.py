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

from app.domain.acceptance import AcceptanceRuleGroup, MerchantAcceptanceRule
from app.support.types import CheckResult

def test_progression_group_order_snapshot_and_identity():
    calls = []
    class Rule(MerchantAcceptanceRule):
        def __init__(self, name, allowed=True): self.name, self.allowed = name, allowed
        def check(self, entity, context):
            calls.append(self.name)
            return CheckResult(True) if self.allowed else CheckResult(False, self.name)
    deny = Rule("DENIED", False)
    rules = [Rule("FIRST"), deny, Rule("NEVER")]
    group = AcceptanceRuleGroup(rules)
    rules.clear()
    assert group.check(object(), object()).code == "DENIED"
    assert calls == ["FIRST", "DENIED"]
    calls.clear()
    deny.name = "SAME_INSTANCE"
    assert group.check(object(), object()).code == "SAME_INSTANCE"
    assert calls == ["FIRST", "SAME_INSTANCE"]
    assert AcceptanceRuleGroup([]).check(object(), object()).allowed
    calls.clear()
    nested = AcceptanceRuleGroup([AcceptanceRuleGroup([Rule("A")]), Rule("B")])
    assert nested.check(object(), object()).allowed and calls == ["A", "B"]

def test_progression_group_bad_result_and_error():
    calls = []
    class Bad(MerchantAcceptanceRule):
        def check(self, entity, context): calls.append("bad"); return None
    code("INVALID_RESULT", lambda: AcceptanceRuleGroup([Bad()]).check(object(), object()))
    assert calls == ["bad"]
    class Broken(MerchantAcceptanceRule):
        def check(self, entity, context): raise DomainError("RULE_FAILED")
    code("RULE_FAILED", lambda: AcceptanceRuleGroup([Broken()]).check(object(), object()))
    code("INVALID_CONFIG", lambda: AcceptanceRuleGroup([object()]))


def test_progression_default_assembly_uses_group(monkeypatch):
    calls = []
    def check(self, *args):
        calls.append(args)
        return CheckResult(False, "GROUP_USED")
    monkeypatch.setattr(AcceptanceRuleGroup, "check", check)
    service = api.create()
    item = Merchant("C", "Cafe", "RESTAURANT", "NL")

    service.register(item)
    assert service.check("C", MerchantContext()).code == "GROUP_USED"
    assert len(calls) == 1

from app.domain.acceptance import CountryChannelRule
from app.domain.merchant import Merchant
from app.support.types import MerchantContext

def test_progression_extra_lab06():
    merchant = Merchant("M", "Shop", "GROCERY", "US")
    rule = CountryChannelRule("US", ["ONLINE"])
    assert rule.check(merchant, MerchantContext("POS")).allowed
    assert rule.check(merchant, MerchantContext("ONLINE")).code == "COUNTRY_CHANNEL_DENIED"
    code("INVALID_CONFIG", lambda: CountryChannelRule("US", ["BAD"]))
