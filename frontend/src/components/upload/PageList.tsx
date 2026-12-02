import { useEffect, useState } from "react";
import { ui } from "../../i18n/intake";
import { vi } from "../../i18n/vi";

function Thumbnail({ file }: { file: File }) {
  const [url, setUrl] = useState("");
  useEffect(() => { const local = URL.createObjectURL(file); setUrl(local); return () => URL.revokeObjectURL(local); }, [file]);
  return file.type.startsWith("image/") && !/\.hei[cf]$/i.test(file.name) ? <img src={url} alt="" /> : <span aria-hidden>▤</span>;
}

export default function PageList({ files, onChange }: { files: File[]; onChange: (files: File[]) => void }) {
  function move(index: number, direction: number) {
    const next = [...files]; [next[index], next[index + direction]] = [next[index + direction], next[index]]; onChange(next);
  }
  return <div className="file-list">{files.map((file, index) => <div className="file-row" key={`${file.name}-${index}`}>
    <Thumbnail file={file} /><span className="filename">{index + 1}. {file.name}</span>
    <button type="button" disabled={!index} onClick={() => move(index, -1)} aria-label={vi.upload.up}>↑</button>
    <button type="button" disabled={index === files.length - 1} onClick={() => move(index, 1)} aria-label={vi.upload.down}>↓</button>
    <label className="replace-file"><span>{ui.replace}</span><input type="file" accept="image/jpeg,image/png,image/heic,image/heif,application/pdf,.heic,.heif" onChange={e => { const replacement = e.target.files?.[0]; if (replacement) onChange(files.map((f, i) => i === index ? replacement : f)); e.target.value = ""; }} /></label>
    <button type="button" onClick={() => onChange(files.filter((_, i) => i !== index))}>{vi.upload.remove}</button>
  </div>)}</div>;
}
