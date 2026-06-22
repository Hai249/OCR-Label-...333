"use client";
import React, { useMemo } from "react";
import type { ProductFields } from "../services/ocrApi";

interface Props {
  fields:     ProductFields;
  confidence: number;
  onSave:     (fields: ProductFields) => void;
}

const FIELD_LABELS: Record<keyof ProductFields, string> = {
  product_name:       "Tên sản phẩm",
  manufacturer:       "Nhà sản xuất",
  batch_number:       "Số lô",
  manufacturing_date: "Ngày sản xuất",
  expiry_date:        "Hạn sử dụng",
  net_weight:         "Khối lượng tịnh",
  barcode:            "Mã vạch",
  ingredients:        "Thành phần",
  usage:              "Hướng dẫn sử dụng",
  storage_conditions: "Bảo quản",
};

export default function OCRResultForm({ fields, confidence, onSave }: Props) {
  const fieldItems = useMemo(
    () => (
      Object.keys(FIELD_LABELS) as (keyof ProductFields)[]
    ).map((key) => ({
      key,
      label: FIELD_LABELS[key],
      value: fields[key] || "Chưa có dữ liệu",
    })),
    [fields],
  );

  const statusClass = confidence >= 0.8 ? "bg-emerald-100 text-emerald-700" : confidence >= 0.5 ? "bg-amber-100 text-amber-700" : "bg-rose-100 text-rose-700";

  return (
    <div className="rounded-[28px] border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-sm uppercase tracking-[0.3em] text-slate-500">Kết quả</p>
          <h2 className="text-2xl font-semibold text-slate-900">Thông tin đã trích xuất</h2>
        </div>
        <div className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold ${statusClass}`}>
          <span>Độ tin cậy</span>
          <span>{(confidence * 100).toFixed(1)}%</span>
        </div>
      </div>

      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        {fieldItems.map((item) => (
          <div key={item.key} className="rounded-3xl border border-slate-200 bg-slate-50 p-4">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">{item.label}</p>
            <p className={`mt-3 text-sm leading-6 ${item.value === "Chưa có dữ liệu" ? "text-slate-400 italic" : "text-slate-900"}`}>
              {item.value}
            </p>
          </div>
        ))}
      </div>

      <div className="mt-6 flex justify-end">
        <button
          type="button"
          onClick={() => onSave(fields)}
          className="inline-flex items-center justify-center rounded-full bg-blue-600 px-6 py-3 text-sm font-semibold text-white transition hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-400"
        >
          Lưu kết quả
        </button>
      </div>
    </div>
  );
}
