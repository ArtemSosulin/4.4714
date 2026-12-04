import pytest
from decimal import Decimal
from datetime import date, datetime, timezone, timedelta
from app import api
from app.support.errors import DomainError
from app.support.types import Repository, CheckResult, Money, money


def error(code, operation):
    with pytest.raises(DomainError) as caught:
        operation()
    assert caught.value.code == code


def invoke(service, method, *args, **kwargs):
    return api.call(service, method, *args, **kwargs)

from app.support.types import MerchantContext

def context():
    return MerchantContext()

def entity(key='M1'):
    return api.make(key, "Coffee", "RESTAURANT", "NL")

def prepared(key='M1'):
    service = api.create()
    item = entity(key)
    invoke(service, "register", item)
    return service, item

def test_basic_lifecycle_and_isolation():
    service, item = prepared()
    other = entity("OTHER")
    invoke(service, "register", other)
    assert invoke(service, "check", 'M1', context()).allowed
    invoke(service, 'suspend', 'M1')
    assert invoke(service, "check", 'M1', context()).code == 'MERCHANT_SUSPENDED'
    assert api.view(other)["status"] == 'ACTIVE'
    invoke(service, 'activate', 'M1')
    assert invoke(service, "check", 'M1', context()).allowed
    assert invoke(service, "get", 'M1') is item

def test_repositories_are_independent():
    service, item = prepared()
    error("NOT_FOUND", lambda: invoke(api.create(), "get", 'M1'))

def test_checks_do_not_change_entity():
    service, item = prepared()
    before = api.view(item)
    invoke(service, "check", 'M1', context())
    invoke(service, "check", 'M1', context())
    assert api.view(item) == before

def test_closed_is_terminal():
    service, item = prepared()
    item.close()
    error("INVALID_STATE", item.activate)
    assert item.status == "CLOSED"
    assert invoke(service, "check", 'M1', context()).code == 'MERCHANT_CLOSED'

def test_repeat_pause_does_not_change_status():
    service, item = prepared()
    item.suspend()
    error("INVALID_STATE", item.suspend)
    assert item.status == 'SUSPENDED'

def test_status_is_read_only():
    service, item = prepared()
    with pytest.raises(AttributeError):
        item.status = "CLOSED"
def test_name_is_validated():
    error("INVALID_NAME", lambda: api.make("X", "   ", "RESTAURANT", "NL"))
    assert api.make("X", " Alice ", "RESTAURANT", "NL").name == "Alice"
@pytest.mark.parametrize("code", ["nl", "NLD", "1L"])
def test_country_is_validated(code):
    error("INVALID_COUNTRY", lambda: api.make("X", "Cafe", "RESTAURANT", code))

from app.domain.acceptance import MerchantAcceptanceRule, RestrictedCategoryRule, AcceptedChannelRule

def test_abc_is_abstract():
    with pytest.raises(TypeError):
        MerchantAcceptanceRule()

def test_first_rule_negative_and_immutable_config():
    values = {"GAMBLING"}
    rule = RestrictedCategoryRule(values)
    values.clear()
    assert rule.check(api.make("X", "Casino", "GAMBLING", "NL"), context()).code == 'MERCHANT_CATEGORY_DENIED'

def test_second_rule_negative():
    assert AcceptedChannelRule(set()).check(entity(), context()).code == 'MERCHANT_CHANNEL_DENIED'

def test_rules_used_by_service(monkeypatch):
    calls = []
    def check(self, item, ctx):
        calls.append(item)
        return CheckResult(False, "CONTROL")
    monkeypatch.setattr(RestrictedCategoryRule, "check", check)
    service, item = prepared()
    assert invoke(service, "check", 'M1', context()).code == "CONTROL"
    assert calls == [item]

from app.services.merchant_service import MerchantService

def test_injection_and_container_copy():
    calls = []
    class Control(MerchantAcceptanceRule):
        def check(self, item, ctx):
            calls.append(item)
            return CheckResult(False, "CONTROL")
    repository = Repository('merchant_id')
    item = entity()
    repository.add(item)

    rules = [Control()]
    service = MerchantService(repository, rules)
    rules.clear()
    assert service.check('M1', context()).code == "CONTROL"
    assert calls == [item]
    assert MerchantService(repository, []).check('M1', context()).allowed
    item.close()
    assert MerchantService(repository, []).check('M1', context()).code == 'MERCHANT_CLOSED'

def test_dependency_failure_is_not_permission():
    class Broken(MerchantAcceptanceRule):
        def check(self, item, ctx):
            raise DomainError("RULE_FAILED")
    repository = Repository('merchant_id')
    item = entity()
    repository.add(item)

    before = api.view(item)
    service = MerchantService(repository, [Broken()])
    error("RULE_FAILED", lambda: service.check('M1', context()))
    assert api.view(item) == before

def test_wrong_rule_result_is_rejected():
    class Wrong(MerchantAcceptanceRule):
        def check(self, item, ctx):
            return None
    repository = Repository('merchant_id')
    item = entity()
    repository.add(item)

    error("INVALID_RESULT", lambda: MerchantService(repository, [Wrong()]).check('M1', context()))

from app.domain.acceptance import AllowedMerchantCountryRule

def test_extension_denies_only_its_condition():
    item = api.make("X", "Cafe", "RESTAURANT", "FR")
    rule = AllowedMerchantCountryRule({"NL", "DE"})
    assert rule.check(item, context()).code == 'MERCHANT_COUNTRY_DENIED'
    assert rule.check(entity(), context()).allowed

def test_extension_is_registered():
    item = api.make("X", "Cafe", "RESTAURANT", "FR")
    service = api.create()
    invoke(service, "register", item)

    key = api.view(item)['merchant_id']
    assert invoke(service, "check", key, context()).code == 'MERCHANT_COUNTRY_DENIED'
