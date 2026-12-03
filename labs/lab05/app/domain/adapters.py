from app.domain.acceptance import MerchantAcceptanceRule
from app.support.types import CheckResult


class LegacyAdapter(MerchantAcceptanceRule):

    def __init__(self, legacy):
        # Сохраняем старый фильтр категорий
        self._legacy = legacy

    def check(self, entity, context):
        # Проверяем категорию магазина через старый фильтр
        if self._legacy.is_blocked(entity.category):

            # Возвращаем отказ, если категория запрещена
            return CheckResult(False, "MERCHANT_CATEGORY_DENIED")

        # Разрешаем операцию, если категория не запрещена
        return CheckResult(True)
