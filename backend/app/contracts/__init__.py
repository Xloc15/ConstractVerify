"""Dữ liệu chuyển giữa các module.

Đặc tả: docs/ConstractVerify_Data_Contracts.md (nguồn sự thật). Sửa qua PR có người kia duyệt
(Phan_cong.md §5.1); đổi schema thì sửa mọi fixture trong cùng PR.

- base.py: ContractModel (extra=forbid), FrozenContractModel (§0.2)
- enums.py: Toàn bộ enum (§1)
- common.py: Money, Rate, Date, Path; Evidence, FieldValue, ConfirmedValue (§0.1, §2)
- ingest.py: UploadedFile, PageSet (§3)
- extraction.py: ExtractionResult và khối con (§4)
- classification.py: Classification (§5)
- loan.py: ConfirmEdits, ConfirmedLoanInfo (§6, §7)
- calc.py: CalculationResult (§8)
- finding.py: Finding, ClauseFindingRaw (§9.1)
- report.py: AggregatedResult, ReportDraft, Report (ADR 0003) (§9.4, §10)
"""
