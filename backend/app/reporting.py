from .models import LoanInfo, Report, Finding
from .calculation import calculate

TRAPS = [
    ('P01',['phí hồ sơ','phí tư vấn','phí thẩm định'],'Phí có thể làm tăng chi phí vay; cần đối chiếu tiền thực nhận và nghĩa vụ trả.'),
    ('P02',['phạt chậm trả','lãi chậm trả'],'Điều khoản trả chậm có thể làm tăng đáng kể số tiền phải trả.'),
    ('P03',['liên hệ người thân','giữ căn cước','giữ cccd'],'Biện pháp đòi nợ có thể ảnh hưởng quyền riêng tư hoặc giấy tờ cá nhân.'),
]

def build_report(loan: LoanInfo, input_hash: str) -> Report:
    calc = calculate(loan)
    if loan.contract_type == 'credit_institution':
        return Report(input_hash=input_hash, conclusion='out_of_scope', summary='Hợp đồng ngoài phạm vi MVP.', calculation=calc, findings=[], coverage='0/1 nhóm pháp lý')
    if loan.contract_type == 'unknown':
        return Report(input_hash=input_hash, conclusion='insufficient_basis', summary='Cần xác minh loại hợp đồng trước khi đối chiếu pháp luật.', calculation=calc, findings=[], coverage='0/1 nhóm pháp lý')
    findings = []
    for clause in loan.clauses:
        lowered = clause.text.lower()
        for code,keywords,explanation in TRAPS:
            if any(keyword in lowered for keyword in keywords) and not any(negation + ' ' + keyword in lowered for negation in ('không thu','miễn','không áp dụng','không được') for keyword in keywords):
                findings.append(Finding(type='unfavorable', trap_code=code, clause_id=clause.id, original_text=clause.text, explanation=explanation, action='Yêu cầu bên cho vay giải thích rõ điều khoản.'))
    findings.append(Finding(type='insufficient_basis', explanation='Quy tắc và công thức pháp lý chưa được xác minh từ nguồn chính thức.', action='Nhờ người có chuyên môn kiểm tra căn cứ và cách tính.'))
    if calc.status != 'ok':
        findings.append(Finding(type='insufficient_basis', explanation=calc.reason or 'Chưa tính được lãi suất.'))
    return Report(input_hash=input_hash, conclusion='insufficient_basis', summary='Đã phân tích chi phí và điều khoản; chưa đủ căn cứ kết luận an toàn pháp lý.', calculation=calc, findings=findings, coverage='Rà soát điều khoản sơ bộ; 0/1 nhóm pháp lý')
