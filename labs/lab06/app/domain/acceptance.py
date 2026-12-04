from app.support.types import CheckResult, checked
from abc import ABC, abstractmethod
from app.support.types import CheckResult, checked, identifier, choice, boolean, date_only, Repository
from app.support.types import name as valid_name, country as valid_country
from app.support.errors import DomainError

class MerchantAcceptanceRule(ABC):
    @abstractmethod
    def check(self, entity, context):
        raise NotImplementedError

class RestrictedCategoryRule(MerchantAcceptanceRule):
    def __init__(self, values):
        self._values = frozenset(values)
        for value in self._values:
            choice(value, ('GROCERY', 'RESTAURANT', 'FUEL', 'TRAVEL', 'GAMBLING', 'OTHER'), "INVALID_CONFIG")

    def check(self, entity, context):
        if entity.category in self._values:
            return CheckResult(False, 'MERCHANT_CATEGORY_DENIED')
        return CheckResult(True)

class AcceptedChannelRule(MerchantAcceptanceRule):
    def __init__(self, values):
        self._values = frozenset(values)
        for value in self._values:
            choice(value, ('POS', 'ONLINE'), "INVALID_CONFIG")

    def check(self, entity, context):
        if context.channel not in self._values:
            return CheckResult(False, 'MERCHANT_CHANNEL_DENIED')
        return CheckResult(True)

class AllowedMerchantCountryRule(MerchantAcceptanceRule):
    def __init__(self, countries):
        # Проверяем коды стран и сохраняем их в неизменяемом множестве
        self._countries = frozenset(
            valid_country(value) for value in countries
        )

    def check(self, entity, context):
        # Если страны магазина нет в разрешённом списке — отказ
        if entity.country not in self._countries:
            return CheckResult(False, 'MERCHANT_COUNTRY_DENIED')

        # Если страна разрешена — успешная проверка
        return CheckResult(True)


class AcceptanceRuleGroup(MerchantAcceptanceRule):
    def __init__(self, rules):
        # Сохраняем правила в неизменяемом кортеже
        self._rules = tuple(rules)

        # Проверяем, что каждый объект является правилом
        for rule in self._rules:
            if not isinstance(rule, MerchantAcceptanceRule):
                raise DomainError("INVALID_CONFIG")

    def check(self, entity, context):
        # Последовательно вызываем каждое правило
        for rule in self._rules:
            # Выполняем правило и проверяем тип результата
            result = checked(rule.check(entity, context))

            # При первом отказе прекращаем проверку
            if not result.allowed:
                return result

        # Если все правила пройдены, возвращаем разрешение
        return CheckResult(True)


class CountryChannelRule(MerchantAcceptanceRule):
    def __init__(self, country_code, blocked_channels):
        # Проверяем и сохраняем код страны
        self._country_code = valid_country(country_code)

        # Сохраняем запрещённые каналы оплаты
        self._blocked_channels = frozenset(blocked_channels)

        # Проверяем корректность названий каналов
        for channel in self._blocked_channels:
            choice(channel, ('POS', 'ONLINE'), 'INVALID_CONFIG')

    def check(self, entity, context):
        # Проверяем совпадение страны и запрещённого канала
        if (entity.country == self._country_code
                and context.channel in self._blocked_channels):
            return CheckResult(False, 'COUNTRY_CHANNEL_DENIED')

        # В остальных случаях разрешаем операцию
        return CheckResult(True)