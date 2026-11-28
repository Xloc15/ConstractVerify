import { useEffect, useState } from "react";
import { vi } from "../../i18n/vi";

function Thumbnail({ file }: { file: File }) {
  const [url, setUrl] = useState("");
  useEffect(() => { const local = URL.createObjectURL(file); setUrl(local); return () => URL.revokeObjectURL(local); }, [file]);
  return file.type.startsWith("image/") && !file.name.toLowerCase().endsWith(".heic") ? <img src={url} alt="" /> : <span aria-hidden>▤</span>;
}

export default function PageList({ files, onChange }: { files: File[]; onChange: (files: File[]) => void }) {
  function move(index: number, direction: number) {
    const next = [...files]; [next[index], next[index + direction]] = [next[index + direction], next[index]]; onChange(next);
  }
  return <div>{files.map((file, index) => <div className="file-row" key={`${file.name}-${index}`}>
    <Thumbnail file={file} /><span className="filename">{index + 1}. {file.name}</span>
    <button type="button" disabled={!index} onClick={() => move(index, -1)} aria-label={vi.upload.up}>↑</button>
    <button type="button" disabled={index === files.length - 1} onClick={() => move(index, 1)} aria-label={vi.upload.down}>↓</button>
    <button type="button" onClick={() => onChange(files.filter((_, i) => i !== index))}>{vi.upload.remove}</button>
  </div>)}</div>;
}
