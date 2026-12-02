import { useRef } from "react";
import { vi } from "../../i18n/vi";
import { Select } from "./MoneyItemEditor";
type Row = { due?: string | null; amount: number | null; principal_part?: number | null; interest_part?: number | null };
type Rule = { frequency: string; count: number | null; amount_per_installment: number | null; first_due: string | null; principal: string };
export type RepaymentDraft = { schedule?: Row[] | null; rule?: Rule | null } | null;
export default function RepaymentEditor({ value, onChange }: { value: RepaymentDraft; onChange: (next: RepaymentDraft) => void }) {
 const modes = useRef<Record<string,RepaymentDraft>>({});
 const schedule = value?.schedule ?? [];
 const update = (i: number, key: keyof Row, next: unknown) => onChange({schedule:schedule.map((row,j)=>i===j?{...row,[key]:next}:row),rule:null});
 return <><Select label="Cách nhập lịch trả" value={value?.rule ? "rule" : "schedule"} options={{schedule:"Nhập từng kỳ",rule:"Nhập quy tắc định kỳ"}} onChange={mode=>{ modes.current[value?.rule ? "rule" : "schedule"] = value; onChange(modes.current[mode] ?? (mode==="rule" ? {schedule:null,rule:{frequency:"month",count:null,amount_per_installment:null,first_due:null,principal:"installments"}} : {schedule:[],rule:null})); }}/>
 {value?.rule ? <div className="grid">
 <Select label="Tần suất" value={value.rule.frequency} options={vi.confirm.periods} onChange={frequency=>onChange({...value,rule:{...value.rule!,frequency}})}/>
 {(["count","amount_per_installment"] as const).map(key=><label key={key}>{key==="count"?"Số kỳ":"Tổng tiền mỗi kỳ (đồng)"}<input required type="number" min="1" step="1" value={value.rule![key]??""} onChange={e=>onChange({...value,rule:{...value.rule!,[key]:e.target.value===""?null:Number(e.target.value)}})}/></label>)}
 <label>Ngày trả đầu tiên (để trống: suy ra từ ngày giải ngân)<input type="date" value={value.rule.first_due??""} onChange={e=>onChange({...value,rule:{...value.rule!,first_due:e.target.value||null}})}/></label>
 </div> : <>{!schedule.length && <p className="notice">{vi.confirm.noAmount}</p>}
 {schedule.map((item,i)=><fieldset className="schedule-row" key={i}><legend>Kỳ {i+1}</legend>
 <label>Ngày trả<input required type="date" value={item.due??""} onChange={e=>update(i,"due",e.target.value||null)}/></label>
 {(["amount","principal_part","interest_part"] as const).map(key=><label key={key}>{{amount:"Tổng tiền (đồng)",principal_part:"Phần gốc (đồng)",interest_part:"Phần lãi (đồng)"}[key]}<input required={key==="amount"} type="number" min="0" step="1" value={item[key]??""} onChange={e=>update(i,key,e.target.value===""?null:Number(e.target.value))}/></label>)}
 {item.principal_part!=null && item.interest_part!=null && item.amount!==item.principal_part+item.interest_part && <p role="alert">Tổng tiền phải bằng phần gốc cộng phần lãi.</p>}
 <button type="button" onClick={()=>onChange({schedule:schedule.filter((_,j)=>j!==i),rule:null})}>Bỏ kỳ {i+1}</button></fieldset>)}
 <button type="button" onClick={()=>onChange({schedule:[...schedule,{due:null,amount:null}],rule:null})}>{vi.confirm.add}</button></>}
 </>;
}
