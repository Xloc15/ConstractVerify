import type { Edits } from "../../api/intake";
// Only invalidate fields whose inputs changed. Derived values are rechecked by the server.
export function changedEdits(previous: Edits, next: Edits): Edits {
  const changed = new Set<string>();
  const a = previous.field_overrides ?? {}, b = next.field_overrides ?? {};
  for (const key of new Set([...Object.keys(a), ...Object.keys(b)])) {
    if (JSON.stringify(a[key]) !== JSON.stringify(b[key])) changed.add(key);
  }
  for (const item of next.money_item_decisions ?? []) {
    if (JSON.stringify(item) !== JSON.stringify(previous.money_item_decisions?.find(x => x.id === item.id))) changed.add(`money_items[${item.id}]`);
  }
  const costDecisionsChanged = JSON.stringify(previous.unaccounted_decisions ?? []) !== JSON.stringify(next.unaccounted_decisions ?? [])
    || JSON.stringify(previous.manual_money_items ?? []) !== JSON.stringify(next.manual_money_items ?? []);
  return { ...next, confirmed_fields: (next.confirmed_fields ?? previous.confirmed_fields ?? []).filter(p => !changed.has(p)),
    confirmed_derived: changed.size || costDecisionsChanged ? [] : previous.confirmed_derived,
    acknowledged_warnings: changed.size || costDecisionsChanged ? [] : previous.acknowledged_warnings };
}
