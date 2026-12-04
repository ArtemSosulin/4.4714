from app.services.merchant_service import MerchantService
from app.support.types import Repository
from app.domain.acceptance import (
    RestrictedCategoryRule,
    AcceptedChannelRule,
    AllowedMerchantCountryRule,
    AcceptanceRuleGroup
)


def build_service(repository=None, rules=None):
    # Используем переданное хранилище или создаём новое
    repository = (
        repository if repository is not None
        else Repository("merchant_id")
    )

    # Если правила не переданы, создаём стандартную группу
    if rules is None:
        rules = [
            AcceptanceRuleGroup([
                # Запрещаем категорию азартных игр
                RestrictedCategoryRule({"GAMBLING"}),

                # Разрешаем два канала оплаты
                AcceptedChannelRule({"POS", "ONLINE"}),

                # Устанавливаем разрешённые страны
                AllowedMerchantCountryRule({"NL", "DE"})
            ])
        ]

    # Создаём сервис с хранилищем и правилами
    return MerchantService(repository, rules)