import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { errorMessage, readableMessage, fieldLabel } from "../i18n/errors";
import { ApiError } from "../api/client";
import { review, type ConfirmView, confirm, snapshot, type Edits, type Extraction, type LenderKind, type MoneyItem, type Snapshot } from "../api/intake";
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

function initialEdits(data: Snapshot): Edits {
  const extraction = data.extraction!;
  const previous = data.confirmed;
  const overrides: Record<string, unknown> = {}; // Reopening is not an edit.
  return { schema_version: "1.0", extraction_id: extraction.extraction_id, based_on_version: previous?.version ?? null,
    lender_kind: data.classification?.lender_kind_user ?? "unknown", field_overrides: overrides,
    money_item_decisions: extraction.money_items.map(item => {
      const found = previous?.money_items.find(m => m.id === item.id);
      return found ? { ...decisionFor(item), amount: found.amount, payer: found.payer, payee: found.payee, mandatory: found.mandatory, refundable: found.refundable, deducted_from_disbursement: found.deducted_from_disbursement ? "yes" : "no", payee_designated_by_lender: found.payee_designated_by_lender, timing: found.timing } : decisionFor(item);
    }), unaccounted_decisions: [], confirmed_fields: [], review_required: true, confirmed_derived: [], acknowledged_warnings: [] };
}

export default function ConfirmScreen() {
  const { sessionId = "" } = useParams();
  const [data, setData] = useState<Snapshot>();
  const [edits, setEdits] = useState<Edits>();
  const [error, setError] = useState<Error>();
  const [drafts, setDrafts] = useState<Record<string, boolean>>({});
  const editing = (key: string) => (active: boolean) => { setDrafts(current => ({ ...current, [key]: active })); if (active) setAccepted(false); };
  const hasDraft = Object.values(drafts).some(Boolean);
  const [onlyPending, setOnlyPending] = useState(false);
  const [view, setView] = useState<ConfirmView>();
  const [reviewError, setReviewError] = useState("");
  const [activePage, setActivePage] = useState(1);
  const [busy, setBusy] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [saved, setSaved] = useState(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true; let timer: ReturnType<typeof setTimeout>;
    setData(undefined); setEdits(undefined); setView(undefined); setError(undefined); setSaved(false);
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
    setView(undefined); setReviewError("");
    const timer = setTimeout(() => {
      review(sessionId, edits).then(v => { if (active) setView(v); }).catch(e => { if (active) setReviewError(errorMessage(e)); });
    }, 200);
    return () => { active = false; clearTimeout(timer); };
  }, [edits, sessionId, saved]);
  function acknowledge(path: string) {
    if (!edits) return;
    setView(undefined); setAccepted(false);
    setEdits({ ...edits, confirmed_fields: [...new Set([...(edits.confirmed_fields ?? []), path])] });
  }
  function change(next: Edits) {
    setView(undefined);
    setEdits({ ...next, confirmed_fields: [], confirmed_derived: [], acknowledged_warnings: [] });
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
    setBusy(true); setError(undefined);
    try { const result = await confirm(sessionId, next); setData(result); setEdits(initialEdits(result)); setSaved(true); }
    catch (err) { setError(err instanceof Error ? err : new Error(vi.upload.failed)); }
    finally { setBusy(false); }
  }
  const derived = view?.derived ?? (error instanceof ApiError && error.code === "CONFIRM_DERIVED_REQUIRED" ? error.detail : null);
  const warning = error instanceof ApiError && error.code === "CONFIRM_ACK_REQUIRED" ? error.detail.warning as string : null;
  const repayment = value("repayment") as { schedule?: { due?: string | null; amount: number }[] | null; rule?: unknown } | null;

  const extraItems: MoneyItem[] = (edits?.unaccounted_decisions ?? []).flatMap(d => d.action === "add_as_money_item" && d.money_item ? [{ ...d.money_item, id: `m_from_${d.id}` } as MoneyItem] : []);
  const highlights = (view?.fields ?? []).filter(f => f.page).map(f => ({ id: f.path, page: f.page!, label: ui.fieldLabels[f.path] ?? f.path }));
  const pages = (data?.page_urls ?? []).filter(url => url.startsWith(`/api/sessions/${encodeURIComponent(sessionId)}/`));
  const confirmReason = busy ? "Đang lưu dữ liệu…" : hasDraft ? ui.unsaved : !view ? "Đợi hệ thống kiểm tra dữ liệu hiện tại." : view.pending_count > 0 ? ui.pending(view.pending_count) : !accepted ? "Đánh dấu đã kiểm tra các dữ kiện để tiếp tục." : "";
  function goToPending(path: string) {
    setOnlyPending(false);
    requestAnimationFrame(() => {
      const target = document.getElementById(path) ?? document.getElementById(path.replace(/^unaccounted_amounts/, "unaccounted"));
      target?.scrollIntoView({ block: "center", behavior: "smooth" });
      target?.focus({ preventScroll: true });
    });
  }
  // Hợp đồng thuê nhà ở (ADR 0005) có bộ trường và màn kiểm tra riêng.
  if (data?.contract_type === "rental_housing") return <RentalConfirmScreen sessionId={sessionId} />;
  return <IntakeLayout step={2}><SplitPane document={<DocumentViewer pages={pages} highlights={highlights} activePage={activePage} onPageChange={setActivePage} onSelect={id => { setOnlyPending(false); requestAnimationFrame(() => document.getElementById(id)?.scrollIntoView({ block: "center", behavior: "smooth" })); }} />}>
    {!data && !error && <p role="status">{vi.confirm.loading}</p>}
    {error && <div className="error" role="alert">{errorMessage(error)}<div className="actions"><button onClick={() => { if (extraction && edits) { setError(undefined); setEdits({ ...edits }); } else setReload(n => n + 1); }}>{extraction && edits ? "Kiểm tra lại dữ liệu" : vi.confirm.retry}</button></div></div>}
    {data?.classification?.scope === "out_of_scope" ? <section className="panel"><h1>{vi.confirm.outside}</h1><Link to={`/sessions/${sessionId}/report`}>Xem lý do ngoài phạm vi</Link><Link to="/upload">{vi.confirm.back}</Link></section> : extraction && edits && <>
      {!!extraction.recovery_issues?.length && <div className="notice" role="status"><strong>Một số trường AI trả về chưa hợp lệ.</strong><p>Đã giữ văn bản và các trường hợp lệ. Giá trị lỗi được để trống; hãy đối chiếu ảnh và bổ sung hoặc xác nhận chưa có thông tin.</p><ul>{extraction.recovery_issues.map(item => <li key={item.field}>{item.issue_codes.includes("money_words_unreadable") ? "Số tiền bằng chữ chưa đọc được; hãy đối chiếu và sửa theo bản gốc" : item.issue_codes.includes("unsupported_optional_interest_amount") ? "Số tiền lãi chưa có bằng chứng trong đoạn trích; giữ lịch trả và kiểm tra nguồn" : ui.fieldLabels[item.field] ?? (item.field.startsWith("money_items.") ? "Khoản phí/tiền cần xác minh" : item.field.startsWith("contract_type_signals.") ? "Tín hiệu phân loại bên cho vay" : item.field === "document" ? "Lượt sửa AI tạm gián đoạn; đang dùng phần đã kiểm tra" : item.field)}{item.page ? ` · Trang ${item.page}` : " · Chưa xác minh được vị trí trích dẫn"}</li>)}</ul></div>}
      {!!extraction.evidence_review_pages?.length && <p className="notice">{ui.sourceReview} {extraction.evidence_review_pages.join(", ")}</p>}
      {Object.values(extraction.fields).some(f => f.data_state === "blank") && <p className="notice">{ui.templateIncomplete}</p>}
      <section className="panel review-summary" aria-live="polite">
        <h2>{view ? ui.pending(view.pending_count) : ui.checking}</h2>
        {reviewError && <p role="alert">{readableMessage(reviewError)}<button onClick={() => setEdits({ ...edits })}>{vi.confirm.retry}</button></p>}
        <label><input type="checkbox" checked={onlyPending} onChange={e => setOnlyPending(e.target.checked)} />{ui.onlyPending}</label>
        {(view?.fields ?? []).filter(f => !onlyPending || !f.confirmed).map(f => <article id={f.path} tabIndex={-1} key={f.path} className={`review-field ${f.source === "derived" ? "inferred" : f.status !== "found" ? "missing" : f.confidence != null && f.confidence < view!.confidence_threshold ? "low" : ""}`}>
          <strong>{ui.fieldLabels[f.path]}</strong><p>{typeof f.value === "number" ? f.value.toLocaleString("vi-VN") : typeof f.value === "string" ? f.value : f.value == null ? ui.noValue : summarize(f.value)}</p><span>{f.confirmed ? ui.confirmed : ui.status[f.data_state ?? f.status] ?? f.status}</span>
          <button disabled={busy || hasDraft || f.confirmed} onClick={() => acknowledge(f.path)}>{f.value == null ? ui.acceptMissing : ui.accept}</button>
          {f.page && <button onClick={() => setActivePage(f.page!)}>{ui.page(f.page)}</button>}
          {f.quote && <><p className="muted">Nguồn trích xuất ban đầu — không tự chứng minh giá trị bạn đã sửa.</p><blockquote>{f.quote}</blockquote></>}
          {f.explanation && <FieldExplanation explanation={f.explanation} onPage={setActivePage} />}
        </article>)}
        {!!extraction.inconsistencies.length && <div className="notice"><h3>{ui.inconsistencies}</h3>{extraction.inconsistencies.map((item, i) => <p key={i}>{item.detail_code === "WORDS_DIGITS_MISMATCH" ? `Số và chữ khác nhau: ${value("principal_stated")} đồng; bằng chữ: ${value("principal_in_words")}. Hãy đối chiếu bản gốc.` : item.detail_code === "RECEIVED_DIFFERS" ? "Tiền thực nhận khác tiền gốc ghi giấy. Hãy kiểm tra các khoản khấu trừ." : "Số liệu cần đối chiếu với bản gốc."}</p>)}</div>}
      </section>
      {!!view?.additional_explanations?.length && <details className="panel"><summary>Nguồn của các điều kiện khác</summary>{view.additional_explanations.map(item => <FieldExplanation key={item.path} explanation={item} onPage={setActivePage} />)}</details>}
      {data?.confirmed?.intake_explanation && <ConfirmationHistory explanation={data.confirmed.intake_explanation} />}
      <section className="panel"><h1>{vi.confirm.heading}</h1><p className="muted">{vi.confirm.help}</p>
        <details><summary>Vì sao có phạm vi rà soát này?</summary>{!view && !saved ? <p>Đang kiểm tra phạm vi theo lựa chọn hiện tại…</p> : (view?.scope_explanations ?? data?.classification?.reason_explanations ?? []).map((text, i) => <p key={i}>{text}</p>)}<p>Đây là phân loại phạm vi xử lý, không phải xác minh danh tính bên cho vay hay kết luận hợp đồng hợp pháp.</p></details>
        {data?.classification?.scope === "needs_verification" && <p className="notice">{vi.confirm.warningScope}</p>}
        {data?.classification?.scope === "needs_verification" && data.classification.lender_kind !== "unknown" && <p className="notice">Tài liệu khai báo loại bên cho vay: {({ individual: "cá nhân", pawn_shop: "tiệm cầm đồ", app_lender: "app vay", credit_institution: "tổ chức tín dụng" } as Record<string, string>)[data.classification.lender_kind] ?? data.classification.lender_kind}. Hãy đối chiếu và chọn loại bên cho vay để xác nhận phạm vi; đây không phải xác minh danh tính thực tế.</p>}
        {!!extraction.source_facts?.length && <details className="panel"><summary>Thông tin một phần cần đối chiếu</summary><p>Giữ nguyên phần đã đọc; chưa dùng các đoạn này để tự tạo ngày hoặc dòng tiền.</p>{extraction.source_facts.map((fact, i) => <blockquote key={i}><p>{({term: "Thời hạn vay", signing_date: "Ngày giao kết", disbursement_plan: "Kế hoạch giao tiền"} as Record<string,string>)[fact.field] ?? fact.field} · Trang {fact.evidence.page}</p><p>{fact.evidence.quote}</p><button type="button" onClick={() => setActivePage(fact.evidence.page)}>Xem trang gốc</button></blockquote>)}</details>}
        <fieldset disabled={busy} className="stack"><LenderKindSelect value={edits.lender_kind ?? "unknown"} onChange={(lender: LenderKind) => change({ ...edits, lender_kind: lender })} />
          <div className="grid">{([ ["principal_stated", vi.confirm.principal, "number"], ["amount_received", vi.confirm.received, "number"], ["disbursement_date", vi.confirm.date, "date"] ] as const).map(([name, label, type]) => <div key={name} hidden={onlyPending && edits.confirmed_fields?.includes(`fields.${name}`)}><FieldEditor label={label} type={type} value={value(name) as string | number | null} source={extraction.fields[name]} onEditing={editing(name)} onChange={v => field(name, v)} /></div>)}</div>
          <details hidden={onlyPending && edits.confirmed_fields?.includes("fields.interest")}><summary>{vi.confirm.interest}</summary><blockquote className="evidence">{extraction.fields.interest.raw_text}</blockquote><TermsEditor onEditing={editing("interest")} value={value("interest") as Record<string, unknown> | null} onChange={v => field("interest", v)} /></details>
          {([ ["late_interest", vi.confirm.late], ["breach_penalty", vi.confirm.penalty] ] as const).map(([name, label]) => <details key={name}><summary>{label}</summary><blockquote className="evidence">{extraction.fields[name].raw_text}</blockquote><TermsEditor penalty onEditing={editing(name)} value={value(name) as Record<string, unknown> | null} onChange={v => field(name, v)} /></details>)}
          <ExtraTerms onEditing={editing("extra")} onSaveAll={v => change({ ...edits, field_overrides: { ...edits.field_overrides, "fields.term": v.term, "fields.prepayment": v.prepayment } })} term={value("term") as Record<string, unknown> | null} prepayment={value("prepayment") as Record<string, unknown> | null} change={field} />
        </fieldset></section>
      <section className="panel" hidden={onlyPending && edits.confirmed_fields?.includes("fields.repayment")}><h2>{vi.confirm.schedule}</h2><blockquote className="evidence">{extraction.fields.repayment.raw_text}</blockquote>
        <fieldset disabled={busy}><DraftEditor label={vi.confirm.schedule} value={repayment as RepaymentDraft} onSave={v => field("repayment", v)} onEditing={editing("repayment")}>{(draft, setDraft) => <RepaymentEditor value={draft} onChange={setDraft} />}</DraftEditor></fieldset></section>
      <section className="panel"><h2>{vi.confirm.fees}</h2>{!extraction.money_items.length && !extraItems.length && <p>{ui.noFeesFound}</p>}<fieldset disabled={busy}>{[...extraction.money_items, ...extraItems].map(item => <div key={item.id} id={`money_items[${item.id}]`} tabIndex={-1}><MoneyItemEditor item={item}
        onEditing={editing(item.id)} onConfirm={() => { if (!hasDraft) acknowledge(`money_items[${item.id}]`); }} confirmed={edits.confirmed_fields?.includes(`money_items[${item.id}]`)} value={edits.money_item_decisions?.find(d => d.id === item.id) ?? decisionFor(item)} onChange={next => change({ ...edits, money_item_decisions: [...(edits.money_item_decisions ?? []).filter(d => d.id !== item.id), next] })} /></div>)}</fieldset></section>
      {!!extraction.unaccounted_amounts.length && <section className="panel"><h2>{vi.confirm.unknownAmounts}</h2><p className="muted">Đối chiếu từng khoản với câu gốc: chọn số liệu đã chứa khoản này, thêm khoản thu riêng, hoặc giải thích vì sao không phải tiền phải trả. Không gán phí bằng 0 vào tiền thực nhận.</p>{extraction.unaccounted_amounts.map(amount => {
        const selected = edits.unaccounted_decisions?.find(d => d.id === amount.id);
        function decision(next: NonNullable<Edits["unaccounted_decisions"]>[number]) { change({ ...edits!, unaccounted_decisions: [...(edits!.unaccounted_decisions ?? []).filter(d => d.id !== amount.id), next], money_item_decisions: (edits!.money_item_decisions ?? []).filter(d => d.id !== `m_from_${amount.id}`) }); }
        return <div className="money-card" id={`unaccounted[${amount.id}]`} tabIndex={-1} key={amount.id}><blockquote className="evidence">{amount.context}</blockquote><Select label={vi.confirm.chooseAction} value={selected?.action}
          options={{ ignore: "Không phải tiền phải trả (kể cả phí bằng 0)", part_of_field: vi.confirm.part, add_as_money_item: vi.confirm.newItem }} onChange={action => {
            const item: MoneyItem = { id: `m_from_${amount.id}`, label_in_contract: amount.raw_text, raw_text: amount.raw_text, evidence: { page: amount.page, clause_id: amount.clause_id, quote: amount.raw_text, bbox: null }, amount_kind: "fixed", amount: amount.amount, percent: null, percent_base: null, payee_designated_by_lender: null, frequency: null, occurrences: null, payer: "unknown", payee: "unknown", mandatory: "unclear", refundable: "unclear", timing: "at_disbursement", deducted_from_disbursement: "unclear", nature: "unknown", nature_reason: "", confidence: 0 };
            decision({ id: amount.id, action: action as "ignore" | "part_of_field" | "add_as_money_item", reason: "", field: null, money_item: action === "add_as_money_item" ? Object.fromEntries(Object.entries(item).filter(([key]) => key !== "id")) as typeof item : null });
          }} />
          {selected?.action === "ignore" && <label>{vi.confirm.reason}<input value={selected.reason ?? ""} onChange={e => decision({ ...selected, reason: e.target.value })} /></label>}
          {selected?.action === "part_of_field" && <Select label={vi.confirm.linkField} value={selected.field} options={{ "fields.principal_stated": vi.confirm.principal, "fields.amount_received": vi.confirm.received, "fields.interest": vi.confirm.interest, "fields.repayment": vi.confirm.schedule, "fields.prepayment": vi.confirm.prepayment }} onChange={v => decision({ ...selected, field: v })} />}
        </div>;
      })}</section>}
      <details className="panel"><summary>{vi.confirm.source}</summary>
        {data?.page_quality?.some(q => q.warnings.length > 0) && <p className="notice">{vi.upload.glare}</p>}
        {data?.page_urls?.filter(url => url.startsWith(`/api/sessions/${encodeURIComponent(sessionId)}/`)).map((url, i) => <img key={url} src={url} alt={`${vi.confirm.page} ${i + 1}`} style={{ width: "100%", maxWidth: 600 }} />)}
        {extraction.clauses.map(clause => <blockquote className="evidence" key={clause.id}>{clause.text}</blockquote>)}</details>
      {derived && <section className="panel"><h2>{vi.confirm.seeDerived}</h2>
        {typeof derived.amount_received === "number" && <p>{vi.confirm.received}: {derived.amount_received.toLocaleString("vi-VN")}</p>}
        {Array.isArray(derived.repayment_schedule) && <div>{(derived.repayment_schedule as {due: string; amount: number}[]).map((s, i) => <p key={i}>{s.due}: {s.amount.toLocaleString("vi-VN")} đ</p>)}</div>}
        {derived.money_amounts && typeof derived.money_amounts === "object" ? Object.entries(derived.money_amounts).map(([id, amount]) => <p key={id}>{id}: {String(amount)} đ</p>) : null}
        {derived.money_dates && typeof derived.money_dates === "object" ? Object.entries(derived.money_dates).map(([id, dates]) => <p key={id}>{id}: {Array.isArray(dates) ? dates.join(", ") : ""}</p>) : null}
        <button disabled={busy || hasDraft} onClick={() => { const next = { ...edits, confirmed_derived: derived.fields as string[] }; setView(undefined); setEdits(next); }}>{vi.confirm.acceptDerived}</button></section>}
      {warning && <button disabled={busy || hasDraft} onClick={() => { const next = { ...edits, acknowledged_warnings: [...(edits.acknowledged_warnings ?? []), warning] }; setEdits(next); save(next); }}>{vi.confirm.acknowledge}</button>}
      {saved && <section className="panel" role="status"><h2>{vi.confirm.saved}</h2><p>{vi.confirm.awaitingReport}</p>
        {!!data?.confirmed?.unresolved.length && <p className="notice">{vi.confirm.unresolved}: {data.confirmed.unresolved.map(u => fieldLabel(u.field)).join(", ")}</p>}
        <Link to={`/sessions/${sessionId}/report`}>{vi.confirm.goReport}</Link></section>}
      <div className="sticky confirm-actions"><label className="consent-line"><input type="checkbox" checked={accepted} onChange={e => setAccepted(e.target.checked)} />{vi.confirm.confirmAll}</label>
        <div className="actions"><button className="primary" aria-describedby={confirmReason ? "confirm-reason" : undefined} disabled={!accepted || busy || hasDraft || !view || view.pending_count > 0} onClick={() => save()}>{busy ? vi.confirm.saving : vi.confirm.submit}</button></div>
        {confirmReason && <p id="confirm-reason" role="status" className="muted">{confirmReason}</p>}
        {!!view?.pending?.length && <div className="pending-links" aria-label="Chuyển đến mục cần xác nhận">{view.pending.map(path => <button key={path} onClick={() => goToPending(path)}>{fieldLabel(path)}</button>)}</div>}
      </div>
    </>}
    {data && !extraction && <p role="status">{vi.confirm.noExtraction}</p>}
  </SplitPane></IntakeLayout>;
}
