"use client";
import Image from "next/image";
import React, { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";

interface Props {
  onUpload: (file: File) => void;
  isLoading?: boolean;
}

export default function UploadSection({ onUpload, isLoading }: Props) {
  const [preview, setPreview] = useState<string | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);

  const onDrop = useCallback((accepted: File[]) => {
    const file = accepted[0];
    if (!file) return;
    setPreview(URL.createObjectURL(file));
    setFileName(file.name);
    onUpload(file);
  }, [onUpload]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "image/*": [".jpg", ".jpeg", ".png", ".webp", ".tiff"] },
    maxFiles: 1,
    disabled: isLoading,
  });

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-white">TẢI ẢNH LẾN</h2>
      
      <div
        {...getRootProps()}
        className={`rounded-2xl border-2 border-dashed p-6 text-center transition duration-200 cursor-pointer
          ${isDragActive ? "border-blue-500 bg-blue-500/10" : "border-slate-600 bg-slate-800/50 hover:border-blue-400"}
          ${isLoading ? "opacity-60 cursor-not-allowed" : ""}`}
      >
        <input {...getInputProps()} />
        <div className="flex justify-center mb-3">
          <div className="w-12 h-12 rounded-lg border border-slate-600 flex items-center justify-center">
            <span className="text-xl">📁</span>
          </div>
        </div>
        <p className="text-white font-medium">Kéo thả ảnh hoặc chọn file</p>
        <p className="text-sm text-slate-400 mt-2">JPG, PNG, WEBP, TIFF - Tối đa 50MB</p>
      </div>

      {fileName && (
        <div className="bg-slate-800/50 border border-slate-700 rounded-2xl px-4 py-3 text-sm text-slate-300">
          <span className="font-medium">Tệp:</span> {fileName}
        </div>
      )}

      {preview && (
        <div className="rounded-2xl border border-slate-700 overflow-hidden bg-black">
          <Image
            src={preview}
            alt="preview"
            width={1200}
            height={800}
            unoptimized
            className="h-auto max-h-64 w-full object-cover"
          />
        </div>
      )}

      <button
        disabled={!fileName || isLoading}
        className="w-full bg-gradient-to-r from-blue-600 to-purple-600 text-white font-semibold py-3 rounded-xl hover:from-blue-700 hover:to-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transition"
      >
        {isLoading ? "Đang xử lý..." : "Trích xuất văn bản"}
      </button>
    </div>
  );
}
