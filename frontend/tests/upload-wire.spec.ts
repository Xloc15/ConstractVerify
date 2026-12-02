import { afterEach, expect, it, vi } from "vitest";
import { retryExtraction, scan } from "../src/api/intake";

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it.each(["real", "fixture"])("sends prepared bytes only in %s mode", async mode => {
  const file = new File([new Uint8Array(1000)], "source.png", {type:"image/png"});
  const decode = vi.fn().mockResolvedValue({width:4000,height:3000,close:vi.fn()});
  vi.stubGlobal("createImageBitmap",decode);
  vi.spyOn(HTMLCanvasElement.prototype,"getContext").mockReturnValue({fillStyle:"",fillRect:vi.fn(),drawImage:vi.fn()} as unknown as CanvasRenderingContext2D);
  vi.spyOn(HTMLCanvasElement.prototype,"toBlob").mockImplementation(callback => callback(new Blob(["jpeg"],{type:"image/jpeg"})));
  const requests: {url:string; init?:RequestInit}[] = [];
  vi.stubGlobal("fetch",vi.fn(async (url:string,init?:RequestInit) => {
    requests.push({url,init});
    return {ok:true,json:async()=> url === "/api/config" ? {extraction_mode:mode} : url === "/api/sessions" ? {session_id:"s1"} : {session_id:"s1",status:"ready"}};
  }));
  await scan([file],"individual",new AbortController().signal);
  const sent = requests.find(r=>r.url.endsWith("/pages"))!.init!.body as FormData;
  const image=sent.get("files") as File;
  expect(image.size).toBe(mode === "real" ? 4 : 1000);
  expect(image.name).toBe(mode === "real" ? "source.jpg" : "source.png");
  expect(sent.get("order")).toBe("[0]");
  if(mode === "fixture") expect(decode).not.toHaveBeenCalled();
});


it("retries extraction on the existing session without uploading again", async () => {
  const fetcher = vi.fn(async (_url: string, init?: RequestInit) => ({ok: true, json: async () => init?.method === "POST" ? {session_id:"s1",status:"ready"} : {session_id:"s1",status:"failed"}}));
  vi.stubGlobal("fetch", fetcher);
  await retryExtraction("s1", "unknown", new AbortController().signal);
  expect(fetcher).toHaveBeenCalledTimes(2);
  expect(fetcher.mock.calls.every(([url]) => url === "/api/sessions/s1/extraction")).toBe(true);
});

it("does not submit a duplicate while the previous request is still running", async () => {
  const fetcher = vi.fn(async () => ({ok: true, json: async () => ({status:"extracting"})}));
  vi.stubGlobal("fetch", fetcher);
  await expect(retryExtraction("s1", "unknown", new AbortController().signal)).rejects.toMatchObject({code:"EXTRACTION_IN_PROGRESS"});
  expect(fetcher).toHaveBeenCalledTimes(1);
});
