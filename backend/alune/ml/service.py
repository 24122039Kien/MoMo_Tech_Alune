"""Interface duy nhất mà Backend dùng để gọi vào ML (implementation_plan.md mục 3.3).

Tu cài đặt bản thật; bản giả `service_stub.py` (TU-01) có cùng chữ ký.
Backend chọn bản nào qua biến môi trường ML_IMPL=stub|real.
"""

from typing import Protocol

from alune.schemas import CreditResult, Decision, FeatureValue, Money, Tier, WhatIfPath


class MLService(Protocol):
    def get_features(self, user_id: str) -> list[FeatureValue]: ...

    def score(self, user_id: str) -> CreditResult: ...

    def decide(self, user_id: str, amount: Money) -> Decision: ...

    def what_if(self, user_id: str, target_tier: Tier) -> list[WhatIfPath]: ...
