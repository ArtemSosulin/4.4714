from app.domain.merchant import Merchant
from app.support.types import CheckResult, checked, MerchantContext


class MerchantService:

    def __init__(self, repository, rules=()):
        # Сохраняем переданное хранилище магазинов
        self._repository = repository

        # Сохраняем правила в неизменяемом кортеже
        self._rules = tuple(rules)

    def register(self, entity):
        # Регистрация магазина
        return self._repository.add(entity)

    def get(self, key):
        # Получение магазина по идентификатору
        return self._repository.get(key)

    def suspend(self, key):
        # Приостановка работы магазина
        self.get(key).suspend()

    def activate(self, key):
        # Активация магазина
        self.get(key).activate()

    def close(self, key):
        # Закрытие магазина
        self.get(key).close()

    def check(self, key, context):
        # Получаем магазин из хранилища
        entity = self.get(key)

        # Проверяем текущую доступность магазина
        result = entity.availability()

        # Если магазин недоступен, возвращаем отказ
        if not result.allowed:
            return result

        # Последовательно проверяем все правила
        for rule in self._rules:
            result = rule.check(entity, context)

            # Проверяем корректность результата
            checked(result)

            # Возвращаем первый полученный отказ
            if not result.allowed:
                return result

        # Если все проверки пройдены, разрешаем операцию
        return CheckResult(True)

    def check_channels(self, merchant_id, channels):
        # Проверяем каждый переданный канал оплаты
        return tuple(
            (channel, self.check(
                merchant_id, MerchantContext(channel=channel)
            ))
            for channel in channels
        )

    def allowed_channels(self, merchant_id, channels):
        # Возвращаем только разрешённые каналы оплаты
        return tuple(
            channel
            for channel, result in self.check_channels(
                merchant_id, channels
            )
            if result.allowed
        )


def make_entity(*args, **kwargs):
    return Merchant(*args, **kwargs)


def invoke(service, method, *args, **kwargs):
    return getattr(service, method)(*args, **kwargs)


def view(entity):
    return {
        'merchant_id': entity.merchant_id,
        'name': entity.name,
        'category': entity.category,
        'country': entity.country,
        'status': entity.status
    }
