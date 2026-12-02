"""Compatibility exports for the shared Vietnamese amount parser."""

from app.contracts.vn_money import parse_daily_rate, parse_money, under_thousand

__all__ = ["parse_daily_rate", "parse_money", "under_thousand"]
