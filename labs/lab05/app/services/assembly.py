from app.services.merchant_service import MerchantService
from app.support.types import Repository
from app.domain.acceptance import (
    RestrictedCategoryRule,
    AcceptedChannelRule
)


def build_service(repository=None, rules=None):

    # Создаём хранилище, если оно не было передано
    if repository is None:
        repository = Repository("merchant_id")

    # Создаём стандартные правила, если они не переданы
    if rules is None:
        rules = (
            RestrictedCategoryRule({"GAMBLING"}),
            AcceptedChannelRule({"POS", "ONLINE"})
        )

    # Передаём готовые зависимости в сервис
    return MerchantService(repository, rules)
