"use client";

import React, { useState } from "react";

interface Props {
  onSearch?: (query: string) => void;
}

export default function SearchSection({ onSearch }: Props) {
  const [searchQuery, setSearchQuery] = useState("");

  const filters = [
    { label: "Loại hàng", icon: "📦" },
    { label: "Laptop", icon: "💻" },
    { label: "Theo nhóm", icon: "🏷️" },
    { label: "Camera", icon: "📷" },
  ];

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-white">Tìm kiếm & hình ảnh tương ứng</h2>

      <div className="relative">
        <input
          type="text"
          placeholder="Nhập tên sản phẩm, mã code, từ khóa..."
          value={searchQuery}
          onChange={(event) => {
            setSearchQuery(event.target.value);
            onSearch?.(event.target.value);
          }}
          className="w-full rounded-xl border border-slate-700 bg-slate-800/50 px-4 py-3 text-white placeholder-slate-500 focus:border-blue-500 focus:bg-slate-800/80 focus:outline-none"
        />
      </div>

      <div className="flex flex-wrap gap-2">
        {filters.map((filter) => (
          <button
            key={filter.label}
            className="rounded-full border border-slate-700 bg-slate-800/50 px-4 py-2 text-sm text-slate-300 transition hover:border-blue-500 hover:text-blue-400"
          >
            {filter.icon} {filter.label}
          </button>
        ))}
      </div>

      <div>
        <p className="mb-3 text-sm text-slate-400">Các nút lọc:</p>
        <div className="flex flex-wrap gap-2">
          {["Điện tử", "Đồng hồ", "Tìm thay thế", "So sánh"].map((tag) => (
            <button
              key={tag}
              className="rounded-full border border-slate-700 bg-slate-800/50 px-3 py-1 text-xs text-slate-400 transition hover:border-blue-500 hover:text-blue-400"
            >
              {tag}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-6">
        <p className="mb-3 text-sm text-slate-400">Hình ảnh sản phẩm liên quan</p>
        <div className="grid grid-cols-3 gap-2">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div
              key={i}
              className="flex aspect-square cursor-pointer items-center justify-center rounded-lg border border-slate-700 bg-slate-800/50 text-slate-600 transition hover:border-blue-500"
            >
              <span className="text-2xl">📷</span>
            </div>
          ))}
        </div>
        <p className="mt-3 text-center text-xs text-slate-500">Tìm kiếm sản phẩm liên quan</p>
      </div>
    </div>
  );
}
