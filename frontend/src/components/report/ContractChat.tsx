import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { BookOpen, FileText, LoaderCircle, MessageSquare, Scale, Send, ShieldAlert } from "lucide-react";
import { askChat, chatHistory, type ChatCitation, type ChatTurn } from "../../api/chat";
import type { components } from "../../api/types.gen";
import { errorMessage } from "../../i18n/errors";
import { chatText, suggestedQuestions } from "../../i18n/chat";

type Report = components["schemas"]["Report"];
const MAX_CHARS = 1000;
const safeUrl = (url?: string | null) => !!url && /^https?:\/\//i.test(url);
const CITATION_ICON = { clause: FileText, legal: Scale, glossary: BookOpen } as const;

/** Một nguồn của câu trả lời: bấm để mở câu gốc / đoạn luật / định nghĩa (XAI). */
function Citation({ c }: { c: ChatCitation }) {
  const Icon = CITATION_ICON[c.kind] ?? FileText;
  return <details className="chat-citation">
    <summary><Icon size={13} aria-hidden="true" />{c.label}</summary>
    <blockquote><p>{c.text}</p>{safeUrl(c.url) && <a href={c.url!} target="_blank" rel="noopener noreferrer">{chatText.openSource}</a>}</blockquote>
  </details>;
}

function Message({ turn }: { turn: ChatTurn }) {
  if (turn.role === "user") return <li className="chat-msg user"><p>{turn.content}</p></li>;
  return <li className={`chat-msg assistant outcome-${turn.outcome ?? "answered"}`}>
    {turn.outcome && turn.outcome !== "answered" && <p className="chat-outcome"><ShieldAlert size={14} aria-hidden="true" />{chatText.outcome[turn.outcome]}</p>}
    <p>{turn.content}</p>
    {!!turn.citations?.length && <div className="chat-citations" aria-label={chatText.sources}>
      <span className="muted">{chatText.sources}:</span>{turn.citations.map((c, i) => <Citation key={`${c.kind}-${c.ref}-${i}`} c={c} />)}
    </div>}
  </li>;
}

// Chatbot theo đúng hợp đồng của phiên (ADR 0004). Câu trả lời chỉ hiện sau khi backend đã kiểm
// nguồn và con số; giao diện không tự diễn giải hay tính toán gì thêm.
export default function ContractChat({ chatPath, report, saved = false }: { chatPath: string; report: Report; saved?: boolean }) {
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [left, setLeft] = useState<number | null>(null);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const listRef = useRef<HTMLOListElement>(null);
  const controller = useRef<AbortController>();

  useEffect(() => {
    const c = new AbortController();
    chatHistory(chatPath, c.signal)
      .then(h => { setTurns(h.turns ?? []); setLeft(h.questions_left); })
      .catch(err => { if (!c.signal.aborted) setError(errorMessage(err)); })
      .finally(() => { if (!c.signal.aborted) setLoaded(true); });
    return () => { c.abort(); controller.current?.abort(); };
  }, [chatPath, report.input_hash]);

  useEffect(() => {
    const el = listRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [turns, pending]);

  async function send(text: string) {
    const message = text.trim();
    if (!message || pending || left === 0) return;
    setError(""); setPending(message); setDraft("");
    controller.current = new AbortController();
    try {
      const answer = await askChat(chatPath, message, controller.current.signal);
      const now = new Date().toISOString();
      setTurns(t => [...t,
        { role: "user", content: message, citations: [], outcome: null, created_at: now },
        { role: "assistant", content: answer.answer, citations: answer.citations ?? [], outcome: answer.outcome, created_at: now }]);
      setLeft(answer.questions_left);
    } catch (err) {
      if (controller.current?.signal.aborted) return;
      setDraft(message); // giữ câu hỏi để người dùng gửi lại
      setError(errorMessage(err));
    } finally { setPending(null); }
  }

  function submit(e: FormEvent) { e.preventDefault(); void send(draft); }
  function onKey(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void send(draft); }
  }

  const suggestions = suggestedQuestions(report).filter(q => !turns.some(t => t.role === "user" && t.content === q));
  const exhausted = left === 0;
  const placeholder = report.contract_type === "rental_housing" ? chatText.placeholderRental : chatText.placeholder;
  return <section className="panel contract-chat" aria-labelledby="chat-heading">
    <div className="section-heading"><h2 id="chat-heading"><MessageSquare size={20} aria-hidden="true" />{chatText.heading}</h2>
      {left !== null && <span className="count-tag">{chatText.left(left)}</span>}</div>
    <p className="muted">{chatText.intro}</p>

    <ol className="chat-log" ref={listRef} aria-live="polite" aria-busy={!!pending}>
      {loaded && !turns.length && !pending && <li className="chat-empty muted">{chatText.empty}</li>}
      {turns.map((t, i) => <Message key={i} turn={t} />)}
      {pending && <>
        <li className="chat-msg user"><p>{pending}</p></li>
        <li className="chat-msg assistant pending" role="status"><LoaderCircle className="spin" size={16} aria-hidden="true" />{chatText.thinking}</li>
      </>}
    </ol>

    {!exhausted && !!suggestions.length && <div className="chat-suggestions" aria-label={chatText.suggest}>
      {suggestions.map(q => <button type="button" key={q} disabled={!!pending} onClick={() => void send(q)}>{q}</button>)}
    </div>}

    {error && <p className="error" role="alert">{error}</p>}
    {exhausted ? <p className="notice">{chatText.exhausted}</p> :
      <form className="chat-form" onSubmit={submit}>
        <label className="visually-hidden" htmlFor="chat-input">{placeholder}</label>
        <textarea id="chat-input" rows={2} maxLength={MAX_CHARS} value={draft} disabled={!!pending}
          placeholder={placeholder} onChange={e => setDraft(e.target.value)} onKeyDown={onKey} />
        <div className="chat-form-actions">
          <span className="muted">{draft.length}/{MAX_CHARS}</span>
          <button className="primary" type="submit" disabled={!!pending || !draft.trim()}><Send size={16} aria-hidden="true" />{chatText.send}</button>
        </div>
      </form>}
    <p className="muted fine-print">{saved ? chatText.disclaimerSaved : chatText.disclaimer}</p>
  </section>;
}
