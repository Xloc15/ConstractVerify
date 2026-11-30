import { afterEach, describe, expect, it, vi } from "vitest";
import { prepareUpload } from "../src/upload/prepare";

afterEach(() => vi.restoreAllMocks());
const photo = () => new File([new Uint8Array(1000)], "trang.png", {type:"image/png"});

describe("Upload preparation", () => {
  it("preserves fixture bytes and order without decoding", async () => {
    const decode=vi.fn(); vi.stubGlobal("createImageBitmap", decode);
    const files=[photo(),photo()];
    const result=await prepareUpload(files,"fixture");
    expect(result.files).toEqual(files); expect(result.files[0]).toBe(files[0]);
    expect(decode).not.toHaveBeenCalled();
  });
  it("resizes in display orientation, keeps aspect ratio and closes decoded image", async () => {
    const image={width:4000,height:3000,close:vi.fn()};
    const decode=vi.fn().mockResolvedValue(image); vi.stubGlobal("createImageBitmap",decode);
    const context={fillStyle:"",fillRect:vi.fn(),drawImage:vi.fn()};
    vi.spyOn(HTMLCanvasElement.prototype,"getContext").mockReturnValue(context as unknown as CanvasRenderingContext2D);
    let size=[0,0];
    vi.spyOn(HTMLCanvasElement.prototype,"toBlob").mockImplementation(function(this:HTMLCanvasElement, callback) { size=[this.width,this.height]; callback(new Blob(["jpeg"],{type:"image/jpeg"})); });
    const original=photo(); const result=await prepareUpload([original],"real");
    expect(size).toEqual([2000,1500]);
    expect(decode).toHaveBeenCalledWith(original,{imageOrientation:"from-image"});
    expect(result.files[0].type).toBe("image/jpeg"); expect(result.files[0].name).toBe("trang.jpg");
    expect(result.preparedBytes).toBeLessThan(result.originalBytes); expect(image.close).toHaveBeenCalledOnce();
  });
  it("preserves PDF and HEIC and falls back to original if decoding fails", async () => {
    const decode=vi.fn().mockRejectedValue(new Error("unsupported")); vi.stubGlobal("createImageBitmap",decode);
    const files=[new File(["pdf"],"a.pdf"),new File(["heic"],"b.HEIC"),photo()];
    const result=await prepareUpload(files,"real");
    expect(result.files).toEqual(files); expect(decode).toHaveBeenCalledTimes(1);
    expect(result.fallbackNames).toEqual(["trang.png"]);
  });
  it("stops on cancellation instead of treating it as a compression fallback", async () => {
    const controller=new AbortController(); controller.abort();
    await expect(prepareUpload([photo()],"real",controller.signal)).rejects.toMatchObject({name:"AbortError"});
  });
});
