import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { confirm, snapshot, type Edits, type Extraction, type LenderKind, type MoneyItem, type Snapshot } from "../api/intake";
import IntakeLayout from "../components/common/IntakeLayout";
import FieldEditor from "../components/confirm/FieldEditor";
import MoneyItemEditor, { decisionFor, Select } from "../components/confirm/MoneyItemEditor";
import TermsEditor from "../components/confirm/TermsEditor";
import ExtraTerms from "../components/confirm/ExtraTerms";
import LenderKindSelect from "../components/upload/LenderKindSelect";
import { vi } from "../i18n/vi";

function initialEdits(data: Snapshot): Edits {
  const extraction = data.extraction!;
  const previous = data.confirmed;
  const overrides: Record<string, unknown> = {};
  if (previous) {
    for (const name of ["principal_stated", "amount_received", "disbursement_date", "term", "late_interest", "breach_penalty", "prepayment", "signature_blocks"] as const) overrides[`fields.${name}`] = previous[name].value;
    overrides["fields.interest"] = previous.stated_interest.value;
    overrides["fields.repayment"] = { schedule: previous.repayment_schedule.items, rule: null };
  }
  return { schema_version: "1.0", extraction_id: extraction.extraction_id, based_on_version: previous?.version ?? null,
    lender_kind: data.classification?.lender_kind_user ?? "unknown", field_overrides: overrides,
    money_item_decisions: extraction.money_items.map(item => {
      const found = previous?.money_items.find(m => m.id === item.id);
      return found ? { ...decisionFor(item), amount: found.amount, payer: found.payer, payee: found.payee, mandatory: found.mandatory, refundable: found.refundable, deducted_from_disbursement: found.deducted_from_disbursement ? "yes" : "no", payee_designated_by_lender: found.payee_designated_by_lender, timing: found.timing } : decisionFor(item);
    }), unaccounted_decisions: [], confirmed_derived: [], acknowledged_warnings: [] };
}

export default function ConfirmScreen() {
  const { sessionId = "" } = useParams();
  const [data, setData] = useState<Snapshot>();
  const [edits, setEdits] = useState<Edits>();
  const [error, setError] = useState<Error>();
  const [busy, setBusy] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [saved, setSaved] = useState(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true; let timer: ReturnType<typeof setTimeout>;
    setData(undefined); setEdits(undefined); setError(undefined); setSaved(false);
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
  function change(next: Edits) {
    setEdits({ ...next, confirmed_derived: [], acknowledged_warnings: [] });
    setAccepted(false); setSaved(false); setError(undefined);
  }
  function field(name: string, value: unknown) { if (edits) change({ ...edits, field_overrides: { ...edits.field_overrides, [`fields.${name}`]: value } }); }
  const extraction = data?.extraction;
  function value(name: keyof Extraction["fields"]): unknown {
    const key = `fields.${name}`;
    return edits?.field_overrides && key in edits.field_overrides ? edits.field_overrides[key] : extraction?.fields[name].value;
  }
  async function save(next = edits) {
    if (!next) return;
    setBusy(true); setError(undefined);
    try { const result = await confirm(sessionId, next); setData(result); setEdits(initialEdits(result)); setSaved(true); }
    catch (err) { setError(err instanceof Error ? err : new Error(vi.upload.failed)); }
    finally { setBusy(false); }
  }
  const derived = error instanceof ApiError && error.code === "CONFIRM_DERIVED_REQUIRED" ? error.detail : null;
  const warning = error instanceof ApiError && error.code === "CONFIRM_ACK_REQUIRED" ? error.detail.warning as string : null;
  const repayment = value("repayment") as { schedule?: { due?: string | null; amount: number }[] | null; rule?: unknown } | null;
  const schedule = repayment?.schedule ?? [];
  const extraItems: MoneyItem[] = (edits?.unaccounted_decisions ?? []).flatMap(d => d.action === "add_as_money_item" && d.money_item ? [d.money_item as MoneyItem] : []);
  return <IntakeLayout step={2}>
    {!data && !error && <p role="status">{vi.confirm.loading}</p>}
    {error && <div className="error" role="alert">{error.message}<div className="actions"><button onClick={() => setReload(n => n + 1)}>{vi.confirm.retry}</button></div></div>}
    {data?.classification?.scope === "out_of_scope" ? <section className="panel"><h1>{vi.confirm.outside}</h1><Link to="/upload">{vi.confirm.back}</Link></section> : extraction && edits && <>
      <section className="panel"><h1>{vi.confirm.heading}</h1><p className="muted">{vi.confirm.help}</p>
        {data?.classification?.scope === "needs_verification" && <p className="notice">{vi.confirm.warningScope}</p>}
        <fieldset disabled={busy} className="stack"><LenderKindSelect value={edits.lender_kind ?? "unknown"} onChange={(lender: LenderKind) => change({ ...edits, lender_kind: lender })} />
          <div className="grid">{([ ["principal_stated", vi.confirm.principal, "number"], ["amount_received", vi.confirm.received, "number"], ["disbursement_date", vi.confirm.date, "date"] ] as const).map(([name, label, type]) => <FieldEditor key={name} label={label} type={type} value={value(name) as string | number | null} source={extraction.fields[name]} onChange={v => field(name, v)} />)}</div>
          <details><summary>{vi.confirm.interest}</summary><blockquote className="evidence">{extraction.fields.interest.raw_text}</blockquote><TermsEditor value={value("interest") as Record<string, unknown> | null} onChange={v => field("interest", v)} /></details>
          {([ ["late_interest", vi.confirm.late], ["breach_penalty", vi.confirm.penalty] ] as const).map(([name, label]) => <details key={name}><summary>{label}</summary><blockquote className="evidence">{extraction.fields[name].raw_text}</blockquote><TermsEditor penalty value={value(name) as Record<string, unknown> | null} onChange={v => field(name, v)} /></details>)}
          <ExtraTerms term={value("term") as Record<string, unknown> | null} prepayment={value("prepayment") as Record<string, unknown> | null} change={field} />
        </fieldset></section>
      <section className="panel"><h2>{vi.confirm.schedule}</h2><blockquote className="evidence">{extraction.fields.repayment.raw_text}</blockquote>
        {!schedule.length && <p className="notice">{vi.confirm.noAmount}</p>}
        <fieldset disabled={busy}>{schedule.map((item, i) => <div className="schedule-row" key={i}>
          <label>{vi.confirm.due}<input type="date" value={item.due ?? ""} onChange={e => field("repayment", { schedule: schedule.map((v, j) => j === i ? { due: e.target.value || null, amount: v.amount } : v), rule: null })} /></label>
          <label>{vi.confirm.amount}<input type="number" min="0" step="1" value={item.amount} onChange={e => field("repayment", { schedule: schedule.map((v, j) => j === i ? { due: v.due, amount: Number(e.target.value) } : v), rule: null })} /></label>
          <button onClick={() => field("repayment", { schedule: schedule.filter((_, j) => i !== j), rule: null })}>{vi.confirm.remove}</button>
        </div>)}<button onClick={() => field("repayment", { schedule: [...schedule, { due: null, amount: 0 }], rule: null })}>{vi.confirm.add}</button></fieldset></section>
      <section className="panel"><h2>{vi.confirm.fees}</h2><fieldset disabled={busy}>{[...extraction.money_items, ...extraItems].map(item => <MoneyItemEditor key={item.id} item={item}
        value={edits.money_item_decisions?.find(d => d.id === item.id) ?? decisionFor(item)} onChange={next => change({ ...edits, money_item_decisions: [...(edits.money_item_decisions ?? []).filter(d => d.id !== item.id), next] })} />)}</fieldset></section>
      {!!extraction.unaccounted_amounts.length && <section className="panel"><h2>{vi.confirm.unknownAmounts}</h2>{extraction.unaccounted_amounts.map(amount => {
        const selected = edits.unaccounted_decisions?.find(d => d.id === amount.id);
        function decision(next: NonNullable<Edits["unaccounted_decisions"]>[number]) { change({ ...edits!, unaccounted_decisions: [...(edits!.unaccounted_decisions ?? []).filter(d => d.id !== amount.id), next], money_item_decisions: (edits!.money_item_decisions ?? []).filter(d => d.id !== `m_from_${amount.id}`) }); }
        return <div className="money-card" key={amount.id}><blockquote className="evidence">{amount.context}</blockquote><Select label={vi.confirm.chooseAction} value={selected?.action}
          options={{ ignore: vi.confirm.ignore, part_of_field: vi.confirm.part, add_as_money_item: vi.confirm.newItem }} onChange={action => {
            const item: MoneyItem = { id: `m_from_${amount.id}`, label_in_contract: amount.raw_text, raw_text: amount.raw_text, evidence: { page: amount.page, clause_id: amount.clause_id, quote: amount.raw_text, bbox: null }, amount_kind: "fixed", amount: amount.amount ?? 0, percent: null, percent_base: null, payee_designated_by_lender: null, frequency: null, occurrences: null, payer: "unknown", payee: "unknown", mandatory: "unclear", refundable: "unclear", timing: "at_disbursement", deducted_from_disbursement: "unclear", nature: "unknown", nature_reason: "", confidence: 0 };
            decision({ id: amount.id, action: action as "ignore" | "part_of_field" | "add_as_money_item", reason: "", field: null, money_item: action === "add_as_money_item" ? item : null });
          }} />
          {selected?.action === "ignore" && <label>{vi.confirm.reason}<input value={selected.reason ?? ""} onChange={e => decision({ ...selected, reason: e.target.value })} /></label>}
          {selected?.action === "part_of_field" && <Select label={vi.confirm.linkField} value={selected.field} options={{ "fields.principal_stated": vi.confirm.principal, "fields.amount_received": vi.confirm.received, "fields.interest": vi.confirm.interest, "fields.repayment": vi.confirm.schedule }} onChange={v => decision({ ...selected, field: v })} />}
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
        <button disabled={busy} onClick={() => { const next = { ...edits, confirmed_derived: derived.fields as string[] }; setEdits(next); save(next); }}>{vi.confirm.acceptDerived}</button></section>}
      {warning && <button disabled={busy} onClick={() => { const next = { ...edits, acknowledged_warnings: [...(edits.acknowledged_warnings ?? []), warning] }; setEdits(next); save(next); }}>{vi.confirm.acknowledge}</button>}
      {saved && <section className="panel" role="status"><h2>{vi.confirm.saved}</h2><p>{vi.confirm.awaitingReport}</p>
        {!!data?.confirmed?.unresolved.length && <p className="notice">{vi.confirm.unresolved}: {data.confirmed.unresolved.map(u => u.field).join(", ")}</p>}
        <Link to={`/sessions/${sessionId}/report`}>{vi.confirm.goReport}</Link></section>}
      <div className="sticky"><label><input type="checkbox" checked={accepted} onChange={e => setAccepted(e.target.checked)} />{vi.confirm.confirmAll}</label>
        <div className="actions"><button className="primary" disabled={!accepted || busy} onClick={() => save()}>{busy ? vi.confirm.saving : vi.confirm.submit}</button></div></div>
    </>}
    {data && !extraction && <p role="status">{vi.confirm.noExtraction}</p>}
  </IntakeLayout>;
}
