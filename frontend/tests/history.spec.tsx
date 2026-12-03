import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, it, vi } from "vitest";
import { AuthProvider } from "../src/auth/AuthProvider";
import AccountMenu from "../src/components/common/AccountMenu";
import SaveToHistory from "../src/components/report/SaveToHistory";
import HistoryScreen from "../src/screens/HistoryScreen";

const api = vi.hoisted(() => ({ apiRequest: vi.fn() }));
vi.mock("../src/api/client", async original => ({ ...await original<object>(), ...api }));

const user = { id: "u1", display_name: "Lan", provider: "dev" };
const base = { google_enabled: true, dev_login_enabled: false, retention_days: 90 };
const item = { id: "a1", title: "Hợp đồng vay 10.000.000 đ · Rủi ro cao", verdict: "high_risk",
  created_at: "2026-12-02T08:00:00Z", expires_at: "2027-03-02T08:00:00Z" };

function serve(loggedIn: boolean, extra: (path: string, init?: RequestInit) => unknown = () => undefined) {
  api.apiRequest.mockImplementation(async (path: string, init?: RequestInit) => {
    const custom = extra(path, init);
    if (custom !== undefined) return custom;
    if (path === "/auth/me") return { ...base, user: loggedIn ? user : null };
    if (path === "/history" && !init?.method) return { items: [item], retention_days: 90 };
    return undefined;
  });
}
const mount = (ui: React.ReactNode, path = "/") => render(<MemoryRouter initialEntries={[path]}><AuthProvider>
  <Routes><Route path="*" element={ui} /></Routes></AuthProvider></MemoryRouter>);

beforeEach(() => vi.clearAllMocks());

it("guest sees a Google sign-in that returns to the current page, and no save checkbox", async () => {
  serve(false);
  mount(<SaveToHistory sessionId="s1" />, "/sessions/s1/report");
  const link = await screen.findByRole("link", { name: "Đăng nhập bằng Google để lưu" });
  expect(link).toHaveAttribute("href", "/api/auth/google/start?return_to=%2Fsessions%2Fs1%2Freport");
  expect(screen.queryByRole("checkbox")).toBeNull();
});

it("saving requires explicit consent and links to the saved record", async () => {
  serve(true, (path, init) => path === "/history" && init?.method === "POST" ? item : undefined);
  mount(<SaveToHistory sessionId="s1" />);
  const button = await screen.findByRole("button", { name: "Lưu vào lịch sử" });
  expect(button).toBeDisabled();
  expect(screen.getByText(/không lưu ảnh hợp đồng/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(button);
  expect(await screen.findByRole("link", { name: "Xem trong Lịch sử" })).toHaveAttribute("href", "/history/a1");
  const post = api.apiRequest.mock.calls.find(([p, i]) => p === "/history" && i?.method === "POST");
  expect(JSON.parse(post![1].body)).toEqual({ session_id: "s1", consent: true });
});

it("account menu: guests only see Google sign-in (no trial login)", async () => {
  serve(false);
  mount(<AccountMenu />);
  fireEvent.click(await screen.findByRole("button", { name: "Đăng nhập" }));
  expect(screen.getByRole("link", { name: /Tiếp tục với Google/ })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Đăng nhập thử/ })).toBeNull();
  expect(screen.queryByText(/Người dùng thử/)).toBeNull();
});

it("account menu: name, history link and logout when signed in", async () => {
  let signedIn = true;
  serve(true, path => {
    if (path === "/auth/me") return { ...base, user: signedIn ? user : null };
    if (path === "/auth/logout") { signedIn = false; return null; }
    return undefined;
  });
  mount(<AccountMenu />);
  expect(await screen.findByText("Lan")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Lịch sử" })).toHaveAttribute("href", "/history");
  fireEvent.click(screen.getByRole("button", { name: "Đăng xuất" }));
  expect(await screen.findByRole("button", { name: "Đăng nhập" })).toBeInTheDocument();
});

it("history list shows saved contracts and deletes only after confirmation", async () => {
  serve(true, (path, init) => path === "/history/a1" && init?.method === "DELETE" ? null : undefined);
  mount(<HistoryScreen />, "/history");
  expect(await screen.findByRole("link", { name: item.title })).toHaveAttribute("href", "/history/a1");
  expect(screen.getByText(/Rủi ro cao · tự xóa sau/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: `Xóa ${item.title}` }));
  expect(api.apiRequest).not.toHaveBeenCalledWith("/history/a1", expect.objectContaining({ method: "DELETE" }));
  fireEvent.click(screen.getByRole("button", { name: "Xóa" }));
  await waitFor(() => expect(screen.queryByRole("link", { name: item.title })).toBeNull());
  expect(screen.getByText("Chưa có hợp đồng nào được lưu")).toBeInTheDocument();
});

it("history asks guests to sign in instead of showing data", async () => {
  serve(false);
  mount(<HistoryScreen />, "/history");
  expect(await screen.findByText("Đăng nhập để xem lịch sử")).toBeInTheDocument();
  expect(api.apiRequest).not.toHaveBeenCalledWith("/history", expect.anything());
});
