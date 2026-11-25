from datetime import date
from decimal import Decimal
from app.models import LoanInfo, Payment, Clause
from app.calculation import calculate
from app.reporting import build_report

def test_cashflow_and_safe_gate():
    loan=LoanInfo(contract_type='civil_loan',amount_received=Decimal('8000000'),disbursement_date=date(2026,11,25),schedule=[Payment(due=date(2027,2,25),amount=Decimal('10300000'))],clauses=[Clause(id='c1',page=1,text='Phí hồ sơ 2.000.000 đồng')])
    result=calculate(loan)
    assert result.status=='ok'
    assert result.nominal_annual>Decimal('0.20')
    report=build_report(loan,'abc')
    assert report.conclusion=='insufficient_basis'
    assert any(f.trap_code=='P01' for f in report.findings)

def test_missing_schedule_is_not_zero_rate():
    loan=LoanInfo(amount_received=Decimal('1000000'),disbursement_date=date(2026,11,25))
    assert calculate(loan).status=='insufficient_basis'

def test_one_year_effective_rate():
    loan=LoanInfo(amount_received=Decimal('1000000'),disbursement_date=date(2026,11,25),schedule=[Payment(due=date(2027,11,25),amount=Decimal('1100000'))])
    result=calculate(loan)
    assert result.status=='ok'
    assert abs(result.effective_annual-Decimal('0.1'))<Decimal('1e-18')

def test_out_of_scope_never_applies_civil_cap():
    loan=LoanInfo(contract_type='credit_institution',amount_received=Decimal('1000000'),disbursement_date=date(2026,11,25),schedule=[Payment(due=date(2027,11,25),amount=Decimal('2000000'))])
    assert build_report(loan,'abc').conclusion=='out_of_scope'

def test_negated_fee_does_not_warn():
    loan=LoanInfo(contract_type='civil_loan',clauses=[Clause(id='c1',page=1,text='Bên vay không thu phí hồ sơ.')])
    report=build_report(loan,'abc')
    assert not any(f.trap_code=='P01' for f in report.findings)
