import { useEffect, useRef } from "react";
export function ImagePreview({ file }: { file: File }) {
  const image = useRef<HTMLImageElement>(null);
  useEffect(() => {
    const next = URL.createObjectURL(file);
    if (image.current) image.current.src = next;
    return () => URL.revokeObjectURL(next);
  }, [file]);
  return (
    <img
      ref={image}
      alt={file.name}
      className="max-h-64 rounded-lg object-contain"
    />
  );
}
