import { pendingLabel, amountMessage } from "../components/confirm/amountLabels";
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { errorMessage, readableMessage, fieldLabel } from "../i18n/errors";
import { ApiError } from "../api/client";
import { saveDraft, review, type ConfirmView, confirm, snapshot, type Edits, type Extraction, type LenderKind, type MoneyDecision, type MoneyItem, type Snapshot } from "../api/intake";
import IntakeLayout from "../components/common/IntakeLayout";
import DocumentViewer from "../components/common/DocumentViewer";
import SplitPane from "../components/common/SplitPane";
import { ui } from "../i18n/intake";
import FieldExplanation from "../components/confirm/FieldExplanation";
import ConfirmationHistory from "../components/confirm/ConfirmationHistory";
import FieldEditor from "../components/confirm/FieldEditor";
import MoneyItemEditor, { decisionFor, Select } from "../components/confirm/MoneyItemEditor";
import TermsEditor from "../components/confirm/TermsEditor";
import DraftEditor, { summarize } from "../components/common/DraftEditor";
import RepaymentEditor, { type RepaymentDraft } from "../components/confirm/RepaymentEditor";
import ExtraTerms from "../components/confirm/ExtraTerms";
import LenderKindSelect from "../components/upload/LenderKindSelect";
import { vi } from "../i18n/vi";
import RentalConfirmScreen from "./RentalConfirmScreen";
import StatusBadge, { loanFieldTone } from "../components/common/StatusBadge";

function initialEdits(data: Snapshot): Edits {
  if (data.draft) return data.draft;
  if (data.saved_edits && data.confirmed) return { ...data.saved_edits, field_overrides: {}, based_on_version: data.confirmed.version };
  const extraction = data.extraction!;
  const previous = data.confirmed;
  const overrides: Record<string, unknown> = {}; // Reopening is not an edit.
  return { schema_version: "1.0", extraction_id: extraction.extraction_id, based_on_version: previous?.version ?? null,
    manual_money_items: [], lender_kind: data.classification?.lender_kind_user ?? "unknown", field_overrides: overrides,
    money_item_decisions: extraction.money_items.map(item => {
      const found = previous?.money_items.find(m => m.id === item.id);
      return found ? { ...decisionFor(item), amount: found.amount, payer: found.payer, payee: found.payee, mandatory: found.mandatory, refundable: found.refundable, deducted_from_disbursement: found.deducted_from_disbursement ? "yes" : "no", payee_designated_by_lender: found.payee_designated_by_lender, timing: found.timing } : decisionFor(item);
    }), unaccounted_decisions: [], confirmed_fields: [], review_required: true, confirmed_derived: [], acknowledged_warnings: [] };
}

import { changedEdits } from "../components/confirm/confirmationState";
import ProcessingOverlay from "../components/confirm/ProcessingOverlay";

/** Dữ kiện còn thiếu khiến một khoản tiền chưa được tính là đã xác nhận (cùng điều kiện với máy chủ). */
function missingFacts(d: MoneyDecision): string[] {
  const out: string[] = [];
  if (!d.payer || d.payer === "unknown") out.push("Ai trả");
  if (!d.payee || d.payee === "unknown") out.push("Ai nhận");
  if (!d.deducted_from_disbursement || d.deducted_from_disbursement === "unclear") out.push("Có trừ ngay vào tiền giải ngân không");
  if (d.payee === "third_party" && d.payee_designated_by_lender == null) out.push("Bên nhận có do bên cho vay chỉ định không");
  return out;
}

type Decision = NonNullable<Edits["unaccounted_decisions"]>[number];
type Unaccounted = Extraction["unaccounted_amounts"][number];
const ZERO_REASON = "Đã đối chiếu nguồn: khoản này bằng 0 đồng, không phát sinh tiền phải trả.";
const IGNORE_REASON = "Đã đối chiếu nguồn: đây không phải khoản tiền bên vay phải trả.";

/** Khoản thu mới dựng từ câu gốc; gợi ý sẵn người vay trả, bên cho vay nhận (người dùng sửa được). */
function newMoneyItem(amount: Unaccounted): Decision["money_item"] {
  return { label_in_contract: amount.raw_text, raw_text: amount.raw_text, evidence: { page: amount.page, clause_id: amount.clause_id, quote: amount.raw_text, bbox: null }, amount_kind: "fixed", amount: amount.amount, percent: null, percent_base: null, payee_designated_by_lender: null, frequency: null, occurrences: null, payer: "borrower", payee: "lender", mandatory: "unclear", refundable: "unclear", timing: "at_disbursement", deducted_from_disbursement: "unclear", nature: "unknown", nature_reason: "", confidence: 0 } as Decision["money_item"];
}

/** Đề xuất cách xử lý: bằng 0 → không phải trả; khớp một số liệu (máy chủ kiểm) → liên kết; còn lại → khoản thu riêng. */
function suggestDecision(amount: Unaccounted, candidates: string[]): Decision {
  if (amount.amount === 0) return { id: amount.id, action: "ignore", field: null, money_item: null, reason: ZERO_REASON };
  if (candidates.length) return { id: amount.id, action: "part_of_field", field: candidates[0], reason: "", money_item: null };
  return { id: amount.id, action: "add_as_money_item", field: null, reason: "", money_item: newMoneyItem(amount) };
}

function describeDecision(d: Decision): string {
  if (d.action === "ignore") return `Không phải tiền bạn phải trả — ${d.reason?.trim() || "chưa ghi lý do"}`;
  if (d.action === "part_of_field") return d.field ? `Khoản này đã nằm trong "${fieldLabel(d.field)}".` : "Thuộc một số liệu ở trên — chưa chọn số liệu.";
  return "Là một khoản thu riêng — đã thêm vào mục Các khoản thu khác để bạn kiểm tra.";
}

type RecoveryIssue = NonNullable<Extraction["recovery_issues"]>[number];
/** Diễn đạt một mục AI đọc chưa chắc bằng lời thường, không lộ tên trường kỹ thuật. */
function recoveryText(item: RecoveryIssue): string {
  const page = item.page ?? item.evidence?.page;
  const where = page ? ` (xem trang ${page} của hợp đồng)` : "";
  if (item.issue_codes.includes("money_words_unreadable")) return `Số tiền viết bằng chữ chưa đọc được — hãy đối chiếu và sửa theo bản gốc${where}.`;
  if (item.issue_codes.includes("unsupported_optional_interest_amount")) return `Số tiền lãi chưa tìm thấy trong đoạn văn bản — hãy kiểm tra lại lịch trả${where}.`;
  if (item.field === "document") return "Một lượt đọc lại bị gián đoạn — hệ thống đang dùng phần đã kiểm tra.";
  const name = item.field.startsWith("money_items.") ? "Một khoản phí hoặc khoản tiền" : item.field.startsWith("contract_type_signals.") ? "Thông tin về loại bên cho vay" : fieldLabel(item.field);
  return `${name}: cần bạn kiểm tra lại${where}.`;
}

export default function ConfirmScreen() {
  const { sessionId = "" } = useParams();
  const [data, setData] = useState<Snapshot>();
  const [edits, setEdits] = useState<Edits>();
  const [error, setError] = useState<Error>();
  const [drafts, setDrafts] = useState<Record<string, boolean>>({});
  const editing = (key: string) => (active: boolean) => { setDrafts(current => ({ ...current, [key]: active })); if (active) { setAccepted(false); setSaved(false); } };
  const hasDraft = Object.values(drafts).some(Boolean);
  const [onlyPending, setOnlyPending] = useState(false);
  const [manual, setManual] = useState<Record<string, boolean>>({});
  const [view, setView] = useState<ConfirmView>();
  const [reviewError, setReviewError] = useState("");
  const [activePage, setActivePage] = useState(1);
  const [busy, setBusy] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const navigate = useNavigate();
  const [accepted, setAccepted] = useState(false);
  const [saved, setSaved] = useState(false);
  const [reload, setReload] = useState(0);
  const [reviewing, setReviewing] = useState(true);
  const [draftNotice, setDraftNotice] = useState("");
  const moneyBranches = useRef<Record<string, NonNullable<Edits["money_item_decisions"]>[number]>>({});
  const branches = useRef<Record<string, Record<string, NonNullable<Edits["unaccounted_decisions"]>[number]>>>({});
  async function persistDraft() {
    if (!edits || !data) return;
    setBusy(true);
    try { const result = await saveDraft(sessionId, edits, data.draft_revision ?? 0); setData(result); setDraftNotice("Đã lưu bản nháp trong phiên. Bản nháp sẽ hết hạn cùng phiên."); }
    catch(e) { setError(e instanceof Error ? e : new Error("Chưa lưu được bản nháp.")); }
    finally { setBusy(false); }
  }
  useEffect(() => {
    let active = true; let timer: ReturnType<typeof setTimeout>;
    setData(undefined); setEdits(undefined); setView(undefined); setManual({}); setError(undefined); setSaved(false); setDrafts({}); setAccepted(false); setOnlyPending(false); setActivePage(1); setReviewError(""); setDraftNotice(""); branches.current = {};
    async function load() {
      try {
        const result = await snapshot(sessionId);
        if (!active) return;
        setData(result);
        if (result.extraction) setEdits(initialEdits(result));
        if (result.status === "extracting" || result.status === "uploaded") timer = setTimeout(load, 1200);
      } catch (err) { if (active) setError(err instanceof Error ? err : new Error(vi.upload.failed)); }
    }
    load();
    return () => { active = false; clearTimeout(timer); };
  }, [sessionId, reload]);
  useEffect(() => {
    if (!edits || saved) return;
    let active = true;
    setReviewing(true); setReviewError("");
    const timer = setTimeout(() => {
      review(sessionId, edits).then(v => { if (active) setView(v); }).catch(e => { if (active) setReviewError(errorMessage(e)); }).finally(() => { if (active) setReviewing(false); });
    }, 200);
    return () => { active = false; clearTimeout(timer); };
  }, [edits, sessionId, saved]);
  useEffect(() => {
    if (!edits || saved) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener("beforeunload",warn);
    return ()=>window.removeEventListener("beforeunload",warn);
  },[edits,saved]);
  function removeManual(id: string) {
    if (!edits) return;
    const index = Number(id.replace("manual_", ""))-1;
    const decisions = (edits.money_item_decisions ?? []).filter(d=>d.id!==id).map(d=>{
      const n = d.id.startsWith("manual_") ? Number(d.id.replace("manual_", "")) : 0;
      return n > index+1 ? {...d,id:`manual_${n-1}`} : d;
    });
    change({...edits,manual_money_items:edits.manual_money_items?.filter((_,i)=>i!==index),money_item_decisions:decisions,confirmed_fields:edits.confirmed_fields?.filter(p=>!p.startsWith("money_items[manual_"))});
  }
  function acknowledge(path: string) {
    if (!edits) return;
    setReviewing(true); setAccepted(false);
    setEdits({ ...edits, confirmed_fields: [...new Set([...(edits.confirmed_fields ?? []), path])] });
  }
  function change(next: Edits) {
    setReviewing(true); setDraftNotice("");
    setEdits(changedEdits(edits!, next));
    setAccepted(false); setSaved(false); setError(undefined);
  }
  function field(name: string, value: unknown) { if (edits) change({ ...edits, field_overrides: { ...edits.field_overrides, [`fields.${name}`]: value } }); }
  const extraction = data?.extraction;
  function value(name: keyof Extraction["fields"]): unknown {
    const key = `fields.${name}`;
    if (edits?.field_overrides && key in edits.field_overrides) return edits.field_overrides[key];
    const previous = data?.confirmed;
    if (previous) {
      if (name === "repayment") return previous.repayment_schedule.items.length ? { schedule: previous.repayment_schedule.items, rule: null } : null;
      if (name === "interest") return previous.stated_interest.value;
      if (name !== "principal_in_words") return previous[name].value;
    }
    return extraction?.fields[name].value;
  }
  async function save(next = edits) {
    if (!next) return;
    setBusy(true); setSubmitting(true); setError(undefined);
    try { const result = await confirm(sessionId, next); setData(result); setEdits(initialEdits(result)); setView(undefined); setAccepted(false); setSaved(true); }
    catch (err) { setError(err instanceof Error ? err : new Error(vi.upload.failed)); }
    finally { setBusy(false); setSubmitting(false); }
  }
  const derived = view?.derived ?? (error instanceof ApiError && error.code === "CONFIRM_DERIVED_REQUIRED" ? error.detail : null);
  const warning = view?.warning ?? (error instanceof ApiError && error.code === "CONFIRM_ACK_REQUIRED" ? error.detail.warning as string : null);
  const repayment = value("repayment") as RepaymentDraft;

  const extraItems: MoneyItem[] = (edits?.unaccounted_decisions ?? []).flatMap(d => d.action === "add_as_money_item" && d.money_item ? [{ ...d.money_item, id: `m_from_${d.id}` } as MoneyItem] : []);
  const highlights = (view?.fields ?? []).filter(f => f.page).map(f => ({ id:f.path, page:f.page!, label:fieldLabel(f.path) }));
  const pages = (data?.page_urls ?? []).filter(url => url.startsWith(`/api/sessions/${encodeURIComponent(sessionId)}/`));
  // Khoản tiền chưa giải thích đã có đề xuất ngay trên thẻ của nó; không nhắc lại ở khung "Thông tin cần xử lý".
  const otherIssues = (view?.issues ?? []).filter(i => !String(i.field ?? "").startsWith("unaccounted_amounts"));
  const confirmReason = saved ? "Dữ liệu đã được xác nhận. Bạn có thể xem báo cáo." : busy ? "Đang lưu dữ liệu…" : hasDraft ? ui.unsaved : reviewing || !!reviewError || !view ? "Đợi hệ thống kiểm tra dữ liệu hiện tại." : otherIssues.length ? "Có dữ liệu chưa hợp lệ. Xem mục Thông tin cần xử lý." : view.issues?.length ? ui.pending(view.pending_count) : view.pending_count > 0 ? ui.pending(view.pending_count) : !accepted ? "Đánh dấu đã kiểm tra các dữ kiện để tiếp tục." : "";
  // Lý do duy nhất là còn mục chưa xác nhận: chỉ hiện một dòng đếm số mục (tô đỏ), không lặp lại.
  const pendingOnly = !!view && view.pending_count > 0 && confirmReason === ui.pending(view.pending_count);
  function goToPending(path: string) {
    setOnlyPending(false);
    requestAnimationFrame(() => {
      const normalized = path === "repayment_schedule" ? "fields.repayment" : path.replace(/(money_items\[[^\]]+\])\..*/, "$1").replace(/^unaccounted_amounts/, "unaccounted");
      const target = document.getElementById(path) ?? document.getElementById(normalized);
      if (target) { let parent = target.parentElement; while (parent) { if (parent instanceof HTMLDetailsElement) parent.open = true; parent = parent.parentElement; } }
      target?.scrollIntoView({ block: "center", behavior: "smooth" });
      target?.focus({ preventScroll: true });
    });
  }
  // Hợp đồng thuê nhà ở (ADR 0005) có bộ trường và màn kiểm tra riêng.
  if (data?.contract_type === "rental_housing") return <RentalConfirmScreen sessionId={sessionId} />;
  return <IntakeLayout step={2}><SplitPane document={<DocumentViewer pages={pages} highlights={highlights} activePage={activePage} onPageChange={setActivePage} onSelect={id => { setOnlyPending(false); requestAnimationFrame(() => document.getElementById(id)?.scrollIntoView({ block: "center", behavior: "smooth" })); }} />}>
    {!data && !error && <p role="status">{vi.confirm.loading}</p>}
    {error && <div className="error" role="alert">{errorMessage(error)}<div className="actions"><button onClick={() => { if (extraction && edits) { setError(undefined); setEdits({ ...edits }); } else setReload(n => n + 1); }}>{extraction && edits ? "Kiểm tra lại dữ liệu" : vi.confirm.retry}</button>{error instanceof ApiError && ["CONFIRM_VERSION_CONFLICT","REQUEST_TIMEOUT"].includes(error.code) && <button onClick={()=>{ if (window.confirm("Tải bản trên máy chủ sẽ thay bản chỉnh sửa hiện tại. Tiếp tục?")) setReload(n=>n+1); }}>Đối chiếu bản đã lưu trên máy chủ</button>}</div></div>}
    {data?.classification?.scope === "out_of_scope" ? <section className="panel"><h1>{vi.confirm.outside}</h1><Link to={`/sessions/${sessionId}/report`}>Xem lý do ngoài phạm vi</Link><Link to="/upload">{vi.confirm.back}</Link></section> : extraction && edits && <>
      {!!extraction.recovery_issues?.length && <div className="notice" role="status"><strong>Một vài thông tin chưa đọc được rõ ràng.</strong><p>Hệ thống đã giữ lại những gì đọc chắc chắn và để trống các mục dưới đây. Hãy nhìn bản hợp đồng bên trái, điền lại cho đúng, hoặc xác nhận là hợp đồng không ghi.</p><ul>{extraction.recovery_issues.map(item => <li key={item.field}>{recoveryText(item)}</li>)}</ul></div>}
      {!!extraction.evidence_review_pages?.length && <p className="notice">{ui.sourceReview} {extraction.evidence_review_pages.join(", ")}</p>}
      {Object.values(extraction.fields).some(f => f.data_state === "blank") && <p className="notice">{ui.templateIncomplete}</p>}
      <section className="panel review-summary" aria-live="polite">
        <h1>Kiểm tra số liệu</h1>
        <div className="notice" role="note" aria-label="Thứ tự kiểm tra số liệu">
          <strong>Thực hiện theo thứ tự từ trên xuống</strong>
          <ol>
            {!!extraction.unaccounted_amounts.length && <li><strong>Xử lý các khoản tiền chưa được giải thích bên dưới.</strong> Đối chiếu câu gốc rồi chọn cách xử lý cho từng khoản: liên kết với số liệu đã có, bổ sung khoản thu riêng, hoặc ghi lý do không phải tiền phải trả. Nếu chưa liên kết được do số liệu sai hoặc thiếu, sửa số liệu ở phần tiếp theo rồi quay lại khoản này.</li>}
            <li><strong>Kiểm tra số liệu và các khoản thu.</strong> Bấm Sửa nếu cần, Lưu để áp dụng rồi bấm Đúng. Nếu thêm khoản thu riêng, hoàn thành dữ kiện và xác nhận khoản đó.</li>
            <li><strong>Xác nhận sau cùng.</strong> Chờ hết mục cần xử lý, kiểm tra các số liệu suy ra hoặc cảnh báo nếu có, rồi tích “Tôi đã kiểm tra…” và bấm “Xác nhận dữ liệu” để mở báo cáo.</li>
          </ol>
          <p>Ô xác nhận cuối trang không thay thế việc xử lý từng khoản. Dùng Lưu bản nháp trước khi rời trang.</p>
        </div><h2>{view ? ui.pending(view.pending_count) : ui.checking}</h2>{reviewing && <p role="status">Đang kiểm tra thay đổi…</p>}
        {reviewError && <p role="alert">{readableMessage(reviewError)}<button onClick={() => setEdits({ ...edits })}>{vi.confirm.retry}</button></p>}
        <label><input type="checkbox" checked={onlyPending} disabled={hasDraft || busy} onChange={e => setOnlyPending(e.target.checked)} />{ui.onlyPending}</label>
      </section>
      {!!extraction.unaccounted_amounts.length && <section className="panel"><h2>{vi.confirm.unknownAmounts}</h2><fieldset disabled={busy}><p className="muted">Hệ thống đã đề xuất sẵn cách xử lý cho từng khoản dựa trên câu gốc. Đối chiếu rồi bấm <strong>Đúng</strong>, hoặc chọn cách khác nếu đề xuất chưa đúng.</p>{extraction.unaccounted_amounts.map((amount, amountIndex) => {
        const selected = edits.unaccounted_decisions?.find(d => d.id === amount.id);
        const issue = view?.issues?.find(i => i.field === `unaccounted_amounts[${amount.id}]`);
        const candidates = Array.isArray(issue?.candidate_fields) ? issue.candidate_fields.filter((p): p is string => typeof p === "string") : [];
        const resolved = !reviewing && !!selected && !!view && !view.pending.includes(`unaccounted_amounts[${amount.id}]`) && !issue;
        const showManual = manual[amount.id] || (!!selected && !resolved);
        function decision(next: Decision) { change({ ...edits!, unaccounted_decisions: [...(edits!.unaccounted_decisions ?? []).filter(d => d.id !== amount.id), next], money_item_decisions: next.action === "add_as_money_item" ? [...(edits!.money_item_decisions ?? []).filter(d=>d.id!==`m_from_${amount.id}`), ...(moneyBranches.current[amount.id] ? [moneyBranches.current[amount.id]] : [])] : (edits!.money_item_decisions ?? []).filter(d => d.id !== `m_from_${amount.id}`) }); }
        const suggestion = suggestDecision(amount, candidates);
        return <div className={`money-card unaccounted-card ${resolved ? "is-confirmed" : "is-pending"}`} id={`unaccounted[${amount.id}]`} tabIndex={-1} key={amount.id} onFocus={() => setActivePage(amount.page)}><h3>Khoản {amountIndex + 1}: {amount.amount == null ? "Chưa rõ số tiền" : amount.amount.toLocaleString("vi-VN") + " đồng"}</h3><blockquote className="evidence">{amount.context}</blockquote>
          {resolved && selected ? <div className="decision-row" role="status"><StatusBadge tone="confirmed" label="Đã xác nhận" /><span>{describeDecision(selected)}</span>
            {!manual[amount.id] && <button type="button" onClick={() => setManual(m => ({ ...m, [amount.id]: true }))}>Chọn lại</button>}</div>
          : reviewing ? <p role="status">Đang kiểm tra lựa chọn…</p>
          : !selected && !manual[amount.id] ? <div className="suggestion">
            <p><span className="suggestion-tag">Hệ thống đề xuất</span>{describeDecision(suggestion)}</p>
            <div className="edit-actions"><button type="button" className="confirm-btn" onClick={() => decision(suggestion)}>Đúng</button>
              <button type="button" onClick={() => setManual(m => ({ ...m, [amount.id]: true }))}>Chọn cách khác</button></div>
          </div>
          : issue && <p role="status">{amountMessage(String(issue.message ?? "Chọn cách xử lý và hoàn thành thông tin bên dưới."), extraction.unaccounted_amounts)}</p>}
          {showManual && <div className="manual-choice">
          <Select label={vi.confirm.chooseAction} value={selected?.action}
          options={{ ignore: "Không phải tiền phải trả (kể cả phí bằng 0)", part_of_field: vi.confirm.part, add_as_money_item: vi.confirm.newItem }} onChange={action => {
            if (selected) (branches.current[amount.id] ??= {})[selected.action] = selected;
            const money = edits.money_item_decisions?.find(d=>d.id===`m_from_${amount.id}`);
            if (money) moneyBranches.current[amount.id] = money;
            const cached = branches.current[amount.id]?.[action];
            if (cached) { decision(cached); return; }
            // Chọn cách nào cũng điền sẵn phần còn lại để lựa chọn hợp lệ ngay; người dùng vẫn sửa được.
            decision(action === "ignore" ? { id: amount.id, action: "ignore", field: null, money_item: null, reason: amount.amount === 0 ? ZERO_REASON : IGNORE_REASON }
              : action === "part_of_field" ? { id: amount.id, action: "part_of_field", field: candidates[0] ?? null, reason: "", money_item: null }
              : { id: amount.id, action: "add_as_money_item", field: null, reason: "", money_item: newMoneyItem(amount) });
          }} />
          {selected?.action === "ignore" && <label>{vi.confirm.reason}<input placeholder="Ví dụ: nguồn ghi phí bằng 0, không phát sinh khoản thu" value={selected.reason ?? ""} onChange={e => decision({ ...selected, reason: e.target.value })} /></label>}
          {selected?.action === "add_as_money_item" && <button type="button" onClick={()=>goToPending(`money_items[m_from_${amount.id}]`)}>Kiểm tra khoản thu vừa thêm</button>}
          {selected?.action === "part_of_field" && <Select label={vi.confirm.linkField} value={selected.field} options={{ "fields.principal_stated": vi.confirm.principal, "fields.amount_received": vi.confirm.received, "fields.interest": vi.confirm.interest, "fields.repayment": vi.confirm.schedule, "fields.prepayment": vi.confirm.prepayment }} onChange={v => decision({ ...selected, field: v })} />}
          {resolved && <button type="button" onClick={() => setManual(m => ({ ...m, [amount.id]: false }))}>Xong</button>}
          </div>}
        </div>;
      })}</fieldset></section>}
      <section className="panel">
        <h2>Đối chiếu và xác nhận các số liệu</h2>
        {(view?.fields ?? (["principal_stated","amount_received","disbursement_date","interest","repayment"] as const).map(name=>({path:`fields.${name}`,value:value(name),status:extraction.fields[name].status,confirmed:edits.confirmed_fields?.includes(`fields.${name}`),source:"extracted",page:null,quote:null,confidence:null,explanation:null,data_state:null}))).filter(f => !onlyPending || !f.confirmed).map(f => <article id={f.path} tabIndex={-1} key={f.path} onFocus={() => { if (f.page) setActivePage(f.page); }} onClick={() => { if (f.page) setActivePage(f.page); }} className={`review-field ${f.confirmed ? "is-confirmed" : "is-pending"} tone-${loanFieldTone(f, view?.confidence_threshold)} ${f.source === "derived" ? "inferred" : f.status !== "found" ? "missing" : f.confidence != null && f.confidence < view!.confidence_threshold ? "low" : ""}`}>
          <strong>{ui.fieldLabels[f.path]}</strong><p>{typeof f.value === "number" ? f.value.toLocaleString("vi-VN") : typeof f.value === "string" ? f.value : f.value == null ? ui.noValue : summarize(f.value)}</p><StatusBadge tone={loanFieldTone(f, view?.confidence_threshold)} label={f.confirmed ? ui.confirmed : f.source === "derived" ? "Giá trị suy ra — cần bạn xác nhận" : ui.status[f.data_state ?? f.status] ?? f.status} />
          {(() => { const accept = <button type="button" className="confirm-btn" disabled={busy || hasDraft || reviewing || !!f.confirmed} onClick={() => acknowledge(f.path)}>{f.confirmed ? ui.confirmed : f.value == null ? ui.acceptMissing : ui.accept}</button>;
          return <fieldset disabled={busy}>{["principal_stated", "amount_received", "disbursement_date"].includes(f.path.replace("fields.", "")) ? <FieldEditor compact label={f.path === "fields.principal_stated" ? vi.confirm.principal : f.path === "fields.amount_received" ? vi.confirm.received : fieldLabel(f.path)} type={f.path.endsWith("date") ? "date" : "number"} value={value(f.path.replace("fields.", "") as keyof Extraction["fields"]) as string | number | null} source={extraction.fields[f.path.replace("fields.", "") as keyof Extraction["fields"]]} onEditing={editing(f.path)} onChange={v => field(f.path.replace("fields.", ""), v)} extraAction={accept} /> : f.path === "fields.interest" ? <TermsEditor compact extraAction={accept} onEditing={editing("interest")} value={value("interest") as Record<string,unknown> | null} onChange={v => field("interest",v)} /> : f.path === "fields.repayment" ? <DraftEditor compact extraAction={accept} label={vi.confirm.schedule} value={repayment} onSave={v=>field("repayment",v)} onEditing={editing("repayment")}>{(draft,setDraft)=><RepaymentEditor value={draft} onChange={setDraft}/>}</DraftEditor> : accept}</fieldset>; })()}
          {f.quote && <><p className="muted">Nguồn trích xuất ban đầu — không tự chứng minh giá trị bạn đã sửa.</p><blockquote>{f.quote}</blockquote></>}
          {f.explanation && <FieldExplanation explanation={f.explanation} />}
        </article>)}
        {!Object.keys(edits.field_overrides ?? {}).length && !!extraction.inconsistencies.length && <div className="notice"><h3>{ui.inconsistencies}</h3>{extraction.inconsistencies.map((item, i) => <p key={i}>{item.detail_code === "WORDS_DIGITS_MISMATCH" ? `Số và chữ khác nhau: ${value("principal_stated")} đồng; bằng chữ: ${value("principal_in_words")}. Hãy đối chiếu bản gốc.` : item.detail_code === "RECEIVED_DIFFERS" ? "Tiền thực nhận khác tiền gốc ghi giấy. Hãy kiểm tra các khoản khấu trừ." : "Số liệu cần đối chiếu với bản gốc."}</p>)}</div>}
      </section>
      {view?.scope === "out_of_scope" && <p className="notice">Lựa chọn hiện tại nằm ngoài phạm vi. Xác nhận dữ liệu để ghi nhận phân loại và xem lý do; hệ thống không áp dụng quy tắc vay dân sự.</p>}
      {!!otherIssues.length && <section className="notice" role="alert"><h2>Thông tin cần xử lý</h2>{otherIssues.map((issue,i)=><p key={i}>{amountMessage(String(issue.message ?? "Kiểm tra lại dữ liệu."), extraction.unaccounted_amounts)}{typeof issue.field === "string" && <button onClick={()=>goToPending(issue.field as string)}>Tới mục cần sửa</button>}</p>)}</section>}
      {!!view?.additional_explanations?.length && <details className="panel"><summary>Nguồn của các điều kiện khác</summary>{view.additional_explanations.map(item => <FieldExplanation key={item.path} explanation={item} />)}</details>}
      {data?.confirmed?.intake_explanation && <ConfirmationHistory explanation={data.confirmed.intake_explanation} />}
      <section className="panel"><h2>{vi.confirm.heading}</h2><p className="muted">{vi.confirm.help}</p>
        <details><summary>Vì sao có phạm vi rà soát này?</summary>{!view && !saved ? <p>Đang kiểm tra phạm vi theo lựa chọn hiện tại…</p> : (view?.scope_explanations ?? data?.classification?.reason_explanations ?? []).map((text, i) => <p key={i}>{text}</p>)}<p>Đây là phân loại phạm vi xử lý, không phải xác minh danh tính bên cho vay hay kết luận hợp đồng hợp pháp.</p></details>
        {data?.classification?.scope === "needs_verification" && <p className="notice">{vi.confirm.warningScope}</p>}
        {data?.classification?.scope === "needs_verification" && data.classification.lender_kind !== "unknown" && <p className="notice">Tài liệu khai báo loại bên cho vay: {({ individual: "cá nhân", pawn_shop: "tiệm cầm đồ", app_lender: "app vay", credit_institution: "tổ chức tín dụng" } as Record<string, string>)[data.classification.lender_kind] ?? data.classification.lender_kind}. Hãy đối chiếu và chọn loại bên cho vay để xác nhận phạm vi; đây không phải xác minh danh tính thực tế.</p>}
        {!!extraction.source_facts?.length && <details className="panel"><summary>Thông tin một phần cần đối chiếu</summary><p>Giữ nguyên phần đã đọc; chưa dùng các đoạn này để tự tạo ngày hoặc dòng tiền.</p>{extraction.source_facts.map((fact, i) => <blockquote key={i} onClick={() => setActivePage(fact.evidence.page)}><p><strong>{({term: "Thời hạn vay", signing_date: "Ngày giao kết", disbursement_plan: "Kế hoạch giao tiền"} as Record<string,string>)[fact.field] ?? "Thông tin khác"}</strong></p><p>{fact.evidence.quote}</p></blockquote>)}</details>}
        <fieldset disabled={busy} className="stack"><LenderKindSelect value={edits.lender_kind ?? "unknown"} onChange={(lender: LenderKind) => change({ ...edits, lender_kind: lender })} />
          <div id="fields.principal_in_words" tabIndex={-1}><FieldEditor label="Số tiền bằng chữ" type="text" value={value("principal_in_words") as string | null} source={extraction.fields.principal_in_words} onChange={v=>field("principal_in_words",v)} onEditing={editing("principal_in_words")}/></div>
          {([ ["late_interest", vi.confirm.late], ["breach_penalty", vi.confirm.penalty] ] as const).map(([name, label]) => <details id={`fields.${name}`} tabIndex={-1} key={name}><summary>{label}</summary><blockquote className="evidence">{extraction.fields[name].raw_text}</blockquote><TermsEditor label={label} penalty onEditing={editing(name)} value={value(name) as Record<string, unknown> | null} onChange={v => field(name, v)} /></details>)}
          <div id="fields.term" tabIndex={-1}><div id="fields.prepayment" tabIndex={-1}><ExtraTerms onEditing={editing("extra")} onSaveAll={v => change({ ...edits, field_overrides: { ...edits.field_overrides, "fields.term": v.term, "fields.prepayment": v.prepayment } })} term={value("term") as Record<string, unknown> | null} prepayment={value("prepayment") as Record<string, unknown> | null} change={field} /></div></div>
        </fieldset></section>
      <section className="panel"><h2>{vi.confirm.fees}</h2><p>Kiểm tra cả khoản AI chưa nhận ra. Khoản bổ sung thủ công do bạn cung cấp, không được coi là câu trích AI đã xác minh.</p><button disabled={busy} onClick={()=>{
 const id = `manual_${(edits.manual_money_items?.length ?? 0)+1}`;
 const item = {label_in_contract:"Khoản bổ sung thủ công",raw_text:"Người dùng bổ sung — cần đối chiếu hợp đồng",evidence:{page:1,clause_id:"user",quote:null,bbox:null},amount_kind:"fixed" as const,amount:null,percent:null,percent_base:null,payer:"unknown" as const,payee:"unknown" as const,mandatory:"unclear" as const,refundable:"unclear" as const,deducted_from_disbursement:"unclear" as const,timing:"at_disbursement" as const,payee_designated_by_lender:null,frequency:null,occurrences:null,nature:"unknown" as const,nature_reason:"Người dùng bổ sung",confidence:0};
 change({...edits,manual_money_items:[...(edits.manual_money_items ?? []),item],money_item_decisions:[...(edits.money_item_decisions??[]),decisionFor({...item,id})]});
 }}>Bổ sung khoản thu bị bỏ sót</button>{!extraction.money_items.length && !extraItems.length && <p>{ui.noFeesFound}</p>}<fieldset disabled={busy}>{[...extraction.money_items, ...extraItems, ...(edits.manual_money_items ?? []).map((item,i)=>({...item,id:`manual_${i+1}`} as MoneyItem))].map(item => <div key={item.id} id={`money_items[${item.id}]`} tabIndex={-1} onFocus={() => { if (item.evidence?.page) setActivePage(item.evidence.page); }} hidden={onlyPending && edits.confirmed_fields?.includes(`money_items[${item.id}]`)}>{item.id.startsWith("manual_") && <label>Tên khoản thu và căn cứ bạn đối chiếu<input disabled={busy} value={item.label_in_contract} onChange={e=>change({...edits,manual_money_items:edits.manual_money_items?.map((v,i)=>item.id===`manual_${i+1}`?{...v,label_in_contract:e.target.value,raw_text:e.target.value}:v)})}/></label>}{item.id.startsWith("manual_") && <button type="button" disabled={busy || hasDraft} onClick={()=>removeManual(item.id)}>Bỏ khoản bổ sung này</button>}<MoneyItemEditor item={item}
        onEditing={editing(item.id)} onConfirm={() => { if (!hasDraft) acknowledge(`money_items[${item.id}]`); }} confirmed={edits.confirmed_fields?.includes(`money_items[${item.id}]`)}
        done={!!view && !reviewing && !!edits.confirmed_fields?.includes(`money_items[${item.id}]`) && !view.pending.includes(`money_items[${item.id}]`)}
        missing={missingFacts({ ...decisionFor(item), ...Object.fromEntries(Object.entries(edits.money_item_decisions?.find(d => d.id === item.id) ?? {}).filter(([, v]) => v != null)) } as MoneyDecision)} value={edits.money_item_decisions?.find(d => d.id === item.id) ?? decisionFor(item)} onChange={next => change({ ...edits, money_item_decisions: [...(edits.money_item_decisions ?? []).filter(d => d.id !== item.id), next] })} /></div>)}</fieldset></section>
      {data?.page_quality?.some(q => q.warnings.length > 0) && <p className="notice">{vi.upload.glare}</p>}
      {derived && <section className="panel"><h2>{vi.confirm.seeDerived}</h2>
        {typeof derived.amount_received === "number" && <p>{vi.confirm.received}: {derived.amount_received.toLocaleString("vi-VN")}</p>}
        {Array.isArray(derived.repayment_schedule) && <div>{(derived.repayment_schedule as {due: string; amount: number}[]).map((s, i) => <p key={i}>{s.due}: {s.amount.toLocaleString("vi-VN")} đ</p>)}</div>}
        {derived.money_amounts && typeof derived.money_amounts === "object" ? Object.entries(derived.money_amounts).map(([id, amount]) => <p key={id}>{id}: {String(amount)} đ</p>) : null}
        {derived.money_dates && typeof derived.money_dates === "object" ? Object.entries(derived.money_dates).map(([id, dates]) => <p key={id}>{id}: {Array.isArray(dates) ? dates.join(", ") : ""}</p>) : null}
        <button disabled={busy || hasDraft} onClick={() => { const next = { ...edits, confirmed_derived: derived.fields as string[] }; setError(undefined); setReviewing(true); setEdits(next); }}>{vi.confirm.acceptDerived}</button></section>}
      {warning && <button disabled={busy || hasDraft} onClick={() => { const next = { ...edits, acknowledged_warnings: [...(edits.acknowledged_warnings ?? []), warning] }; setError(undefined); setReviewing(true); setEdits(next); }}>{vi.confirm.acknowledge}</button>}
      {saved && <section className="panel" role="status"><h2>{vi.confirm.saved}</h2><p>{vi.confirm.awaitingReport}</p>
        {!!data?.confirmed?.unresolved.length && <p className="notice">{vi.confirm.unresolved}: {data.confirmed.unresolved.map(u => fieldLabel(u.field)).join(", ")}</p>}
        <Link to={`/sessions/${sessionId}/report`}>{vi.confirm.goReport}</Link></section>}
      {(busy && submitting) || saved ? <ProcessingOverlay done={saved} onDone={() => navigate(`/sessions/${sessionId}/report`)} /> : null}
      <div className="sticky confirm-actions"><button type="button" disabled={busy || hasDraft || saved} onClick={persistDraft}>Lưu bản nháp trong phiên</button>{draftNotice && <p role="status">{draftNotice}</p>}<label className="consent-line"><input type="checkbox" disabled={busy || saved} checked={accepted} onChange={e => setAccepted(e.target.checked)} />{vi.confirm.confirmAll}</label>
        <div className="actions"><button className="primary" aria-describedby={confirmReason ? "confirm-reason" : undefined} disabled={saved || !accepted || busy || hasDraft || reviewing || !!reviewError || !view || !!view.issues?.length || view.pending_count > 0} onClick={() => save()}>{busy ? vi.confirm.saving : vi.confirm.submit}</button></div>
        {confirmReason && !pendingOnly && <p id="confirm-reason" role="status" className="muted">{confirmReason}</p>}
        {!!view?.pending_count && !saved && <p className="pending-count" role="status" id={pendingOnly ? "confirm-reason" : undefined}><span>{view.pending_count}</span> mục chưa xác nhận — các ô tô đỏ nhạt ở trên.</p>}
      </div>
    </>}
    {data && !extraction && <p role="status">{vi.confirm.noExtraction}</p>}
  </SplitPane></IntakeLayout>;
}
