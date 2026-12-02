import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { BookOpen, BotMessageSquare, FileText, Scale, Send, ShieldAlert } from "lucide-react";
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

const initial = (name?: string) => ((name ?? "").trim()[0] ?? "B").toLocaleUpperCase("vi-VN");
function BotAvatar() { return <span className="chat-avatar bot" aria-hidden="true"><BotMessageSquare size={16} /></span>; }
function UserAvatar({ name }: { name?: string }) { return <span className="chat-avatar user" aria-hidden="true">{initial(name)}</span>; }

function Message({ turn, userName }: { turn: ChatTurn; userName?: string }) {
  if (turn.role === "user") return <li className="chat-row user"><div className="chat-msg user"><span className="visually-hidden">Bạn: </span><p>{turn.content}</p></div><UserAvatar name={userName} /></li>;
  return <li className="chat-row assistant"><BotAvatar /><div className={`chat-msg assistant outcome-${turn.outcome ?? "answered"}`}>
    <span className="chat-author">Trợ lý CVfy</span>
    {turn.outcome && turn.outcome !== "answered" && <p className="chat-outcome"><ShieldAlert size={14} aria-hidden="true" />{chatText.outcome[turn.outcome]}</p>}
    <p>{turn.content}</p>
    {!!turn.citations?.length && <div className="chat-citations" aria-label={chatText.sources}>
      <span className="muted">{chatText.sources}:</span>{turn.citations.map((c, i) => <Citation key={`${c.kind}-${c.ref}-${i}`} c={c} />)}
    </div>}
  </div></li>;
}

// Chatbot theo đúng hợp đồng của phiên (ADR 0004). Câu trả lời chỉ hiện sau khi backend đã kiểm
// nguồn và con số; giao diện không tự diễn giải hay tính toán gì thêm.
export default function ContractChat({ chatPath, report, saved = false, userName, queued }: {
  chatPath: string; report: Report; saved?: boolean; userName?: string;
  /** Câu hỏi gửi từ nơi khác trong báo cáo (ví dụ ô thuật ngữ); mỗi `id` mới được gửi một lần. */
  queued?: { id: number; text: string };
}) {
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [left, setLeft] = useState<number | null>(null);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const listRef = useRef<HTMLOListElement>(null);
  const controller = useRef<AbortController>();
  const handled = useRef(0);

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

  // Gửi câu hỏi được chuyển tới khi lịch sử đã tải xong và không có câu nào đang chờ.
  useEffect(() => {
    if (!queued || !loaded || pending || queued.id === handled.current) return;
    handled.current = queued.id;
    void send(queued.text);
  });

  function submit(e: FormEvent) { e.preventDefault(); void send(draft); }
  function onKey(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void send(draft); }
  }

  const suggestions = suggestedQuestions(report).filter(q => !turns.some(t => t.role === "user" && t.content === q));
  const exhausted = left === 0;
  const placeholder = report.contract_type === "rental_housing" ? chatText.placeholderRental : chatText.placeholder;
  return <section className="panel contract-chat" aria-labelledby="chat-heading">
    <div className="section-heading"><h2 id="chat-heading"><BotAvatar />{chatText.heading}</h2>
      {left !== null && <span className="count-tag">{chatText.left(left)}</span>}</div>
    <p className="muted">{chatText.intro}</p>

    <ol className="chat-log" ref={listRef} aria-live="polite" aria-busy={!!pending}>
      {loaded && !turns.length && !pending && <li className="chat-empty muted">{chatText.empty}</li>}
      {turns.map((t, i) => <Message key={i} turn={t} userName={userName} />)}
      {pending && <>
        <li className="chat-row user"><div className="chat-msg user"><p>{pending}</p></div><UserAvatar name={userName} /></li>
        <li className="chat-row assistant"><BotAvatar /><div className="chat-msg assistant pending" role="status"><span className="typing" aria-hidden="true"><i /><i /><i /></span>{chatText.thinking}</div></li>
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
