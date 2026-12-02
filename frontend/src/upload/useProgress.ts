import { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import type { Progress } from "../i18n/progress";

export const PROGRESS_POLL_MS = 1500;

export type ProgressState = {
  data: Progress | null;
  /** Lúc (giờ máy người dùng) nhận được phản hồi gần nhất: chứng minh máy chủ vẫn chạy. */
  lastContact: number | null;
  /** Giờ máy người dùng − giờ máy chủ, để tính thời gian từng bước theo mốc của máy chủ. */
  clockOffsetMs: number;
};

const EMPTY: ProgressState = { data: null, lastContact: null, clockOffsetMs: 0 };

/** Hỏi tiến độ đọc hợp đồng mỗi 1,5 giây khi `active`. Lỗi mạng chỉ làm dấu "phản hồi" cũ đi. */
export function useProgress(sessionId: string | undefined, active: boolean): ProgressState {
  const [state, setState] = useState<ProgressState>(EMPTY);
  useEffect(() => {
    if (!sessionId || !active) return;
    setState(EMPTY);
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    const poll = async () => {
      try {
        const data = await apiRequest<Progress>(`/sessions/${encodeURIComponent(sessionId)}/progress`, { signal: controller.signal });
        const now = Date.now();
        setState({ data, lastContact: now, clockOffsetMs: now - Date.parse(data.server_time) });
      } catch {
        if (controller.signal.aborted) return;
      }
      if (!controller.signal.aborted) timer = setTimeout(poll, PROGRESS_POLL_MS);
    };
    poll();
    return () => { controller.abort(); if (timer) clearTimeout(timer); };
  }, [sessionId, active]);
  return state;
}
