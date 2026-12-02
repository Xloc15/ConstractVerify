export type PreparedUpload = { files: File[]; originalBytes: number; preparedBytes: number; fallbackNames: string[] };

function checkAbort(signal?: AbortSignal) {
  if (signal?.aborted) throw new DOMException("Aborted", "AbortError");
}

/** Decode in display orientation once, then encode a bounded image. Never process PDFs/HEIC. */
export async function compressPhoto(file: File, signal?: AbortSignal): Promise<File> {
  checkAbort(signal);
  if (/\.(pdf|hei[cf])$/i.test(file.name) || !(/image\/(jpeg|png)/.test(file.type) || /\.(jpe?g|png)$/i.test(file.name))) return file;
  const image = await createImageBitmap(file, { imageOrientation: "from-image" });
  try {
    checkAbort(signal);
    if (Math.max(image.width, image.height) <= 2000) return file;
    const scale = 2000 / Math.max(image.width, image.height);
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(image.width * scale));
    canvas.height = Math.max(1, Math.round(image.height * scale));
    const context = canvas.getContext("2d");
    if (!context) throw new Error("CANVAS_UNAVAILABLE");
    context.fillStyle = "white";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise<Blob>((resolve, reject) => canvas.toBlob(b => b ? resolve(b) : reject(new Error("ENCODE_FAILED")), "image/jpeg", .9));
    checkAbort(signal);
    // Avoid increasing upload size. Backend still bounds the original in this rare case.
    if (blob.size >= file.size) return file;
    return new File([blob], file.name.replace(/\.[^.]+$/, "") + ".jpg", { type: "image/jpeg", lastModified: file.lastModified });
  } finally { image.close(); }
}

export async function prepareUpload(files: File[], mode: string, signal?: AbortSignal): Promise<PreparedUpload> {
  const result: PreparedUpload = { files: [], originalBytes: files.reduce((n, f) => n + f.size, 0), preparedBytes: 0, fallbackNames: [] };
  // Sequential decoding avoids holding multiple full camera images in memory at once.
  for (const original of files) {
    checkAbort(signal);
    let prepared = original;
    if (mode === "real") {
      try { prepared = await compressPhoto(original, signal); }
      catch (e) {
        checkAbort(signal);
        if (e instanceof DOMException && e.name === "AbortError") throw e;
        result.fallbackNames.push(original.name);
      }
    }
    result.files.push(prepared); result.preparedBytes += prepared.size;
  }
  return result;
}
