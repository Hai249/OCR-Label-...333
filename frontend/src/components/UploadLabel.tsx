"use client";
import Image from "next/image";
import React, { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";

interface Props {
  onUpload: (file: File) => void;
  isLoading?: boolean;
}

export default function UploadLabel({ onUpload, isLoading }: Props) {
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
      <div
        {...getRootProps()}
        className={`rounded-3xl border-2 border-dashed p-8 text-center transition duration-200 ease-in-out
          ${isDragActive ? "border-blue-500 bg-blue-50" : "border-slate-300 bg-white hover:border-blue-400"}
          ${isLoading ? "opacity-60 cursor-not-allowed" : "cursor-pointer"}`}
      >
        <input {...getInputProps()} />
        <p className="text-lg font-semibold text-slate-900">
          {isDragActive ? "Thả ảnh vào đây" : "Kéo thả hoặc chọn ảnh nhãn sản phẩm"}
        </p>
        <p className="mt-2 text-sm text-slate-500">
          Hỗ trợ JPG, PNG, WEBP, TIFF. Chọn một tệp ảnh để quét OCR nhanh chóng.
        </p>
        {isLoading && (
          <p className="mt-3 text-sm text-blue-600">Đang tải ảnh lên và xử lý OCR...</p>
        )}
      </div>

      {fileName && (
        <div className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">
          <span className="font-medium">Tệp hiện tại:</span> {fileName}
        </div>
      )}

      {preview && (
        <div className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
          <Image
            src={preview}
            alt="xem trước ảnh nhãn"
            width={1200}
            height={800}
            unoptimized
            className="h-auto w-full object-contain"
          />
        </div>
      )}
    </div>
  );
}
