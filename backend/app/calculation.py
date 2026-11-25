from datetime import date
from decimal import Decimal, localcontext
from .models import LoanInfo, CalculationResult

def npv(rate: Decimal, flows: list[tuple[date,Decimal]]) -> Decimal:
    origin = flows[0][0]
    return sum((amount / ((1 + rate) ** (d-origin).days) for d,amount in flows), Decimal(0))

def calculate(loan: LoanInfo) -> CalculationResult:
    if loan.amount_received is None or loan.disbursement_date is None or not loan.schedule:
        return CalculationResult(status='insufficient_basis', reason='Cần xác nhận tiền thực nhận, ngày nhận và lịch trả.')
    flows = [(loan.disbursement_date, loan.amount_received)] + [(p.due,-p.amount) for p in loan.schedule]
    if loan.amount_received <= 0 or any(d <= loan.disbursement_date for d,_ in flows[1:]):
        return CalculationResult(status='insufficient_basis', reason='Ngày hoặc số tiền không hợp lệ.', cashflows=flows)
    with localcontext() as ctx:
        ctx.prec = 42
        left, right = Decimal('-0.9'), Decimal('1')
        low, high = npv(left,flows), npv(right,flows)
        for _ in range(32):
            if low*high <= 0: break
            right = right*2+1
            high = npv(right,flows)
        if low*high > 0:
            return CalculationResult(status='insufficient_basis', reason='Không tìm được nghiệm lãi suất phù hợp.', cashflows=flows)
        for _ in range(220):
            mid = (left+right)/2
            value = npv(mid,flows)
            if abs(value) < Decimal('0.0000001') and right-left < Decimal('1e-24'): break
            if low*value <= 0: right = mid
            else: left,low = mid,value
        daily = (left+right)/2
        return CalculationResult(status='ok', cashflows=flows, nominal_annual=+(daily*365), effective_annual=+((1+daily)**365-1))
