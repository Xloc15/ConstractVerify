"""legal_rate → rate_zone (Data_Contracts §9.2). Vùng xám ±grey của mỗi ngưỡng."""

from decimal import Decimal

from app.contracts.enums import RateZone
from app.platform.knowledge.models import RuleSetDef


class Thresholds:
    def __init__(self, rule_set: RuleSetDef):
        self.cap = rule_set.rule("R-RATE-CAP").param("max_annual_rate")
        self.criminal = self.cap * rule_set.rule("R-CRIMINAL-MULT").param(
            "criminal_threshold_multiplier"
        )
        self.grey = Decimal(rule_set.grey_zone_relative)

    def zone(self, rate: Decimal | None) -> RateZone:
        if rate is None:
            return RateZone.UNKNOWN
        low, high = 1 - self.grey, 1 + self.grey
        if rate <= self.cap * low:
            return RateZone.WITHIN_CAP
        if rate <= self.cap:
            return RateZone.NEAR_CAP_BELOW
        if rate <= self.cap * high:
            return RateZone.NEAR_CAP_ABOVE
        if rate < self.criminal * low:
            return RateZone.ABOVE_CAP
        if rate < self.criminal * high:
            return RateZone.NEAR_CRIMINAL
        return RateZone.CRIMINAL_LEVEL

    def side(self, rate: Decimal) -> int:
        """Phía nào của hai ngưỡng 20% và 100% (dùng cho zone_depends_on, §8.3)."""
        return 0 if rate <= self.cap else (1 if rate < self.criminal else 2)
