import { fieldLabel, readableMessage } from "../../i18n/errors";

export function pendingLabel(path: string, amounts: readonly { id: string }[]): string {
  const match = /^unaccounted(?:_amounts|_decisions)?\[([^\]]+)\]/.exec(path);
  if (match) {
    const index = amounts.findIndex(amount => amount.id === match[1]);
    return index >= 0 ? `Khoản ${index + 1}` : "Khoản tiền cần làm rõ";
  }
  // Internal IDs are for linking and persistence, not user-facing labels.
  return fieldLabel(path);
}

export function amountMessage(message: string, amounts: readonly { id: string }[]): string {
  return readableMessage(message).replace(/Khoản ([^\s:;,]+)/g, (original, id: string) => {
    const index = amounts.findIndex(amount => amount.id === id);
    return index >= 0 ? `Khoản ${index + 1}` : original;
  });
}
