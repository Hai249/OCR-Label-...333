"use client";

import Image from "next/image";
import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useDropzone } from "react-dropzone";
import {
  analyzeIndexedImage,
  askGemini,
  getSearchRecord,
  searchProducts,
  toAbsoluteImageUrl,
  uploadLabel,
  type FieldDetail,
  type OCRResult,
  type SearchItem,
  type SearchRecord,
} from "../services/ocrApi";

type ChatMessage = {
  id: string;
  role: "assistant" | "user";
  text: string;
};

type DisplayStatus = "confirmed" | "review" | "failed";

type DisplayField = {
  key: string;
  value?: string | null;
  detail?: FieldDetail;
  displayStatus: DisplayStatus;
};

type SearchGroup = {
  key: string;
  display: ReturnType<typeof buildSearchDisplay>;
  representative: SearchItem;
  items: SearchItem[];
};

const fieldLabels: Record<string, string> = {
  product_name: "Tên sản phẩm",
  brand: "Thương hiệu",
  category: "Nhóm sản phẩm",
  model: "Mẫu / mã sản phẩm",
  manufacturer: "Nhà sản xuất",
  distributor: "Nhà phân phối",
  origin: "Xuất xứ",
  batch_number: "Số lô",
  manufacturing_date: "Ngày sản xuất",
  expiry_date: "Hạn sử dụng",
  net_weight: "Khối lượng",
  barcode: "Mã vạch",
  ingredients: "Thành phần",
  usage: "Công dụng / cách dùng",
  storage_conditions: "Bảo quản",
  warning: "Cảnh báo",
};

const fieldOrder = [
  "product_name",
  "brand",
  "manufacturer",
  "category",
  "model",
  "barcode",
  "batch_number",
  "manufacturing_date",
  "expiry_date",
  "net_weight",
  "origin",
  "ingredients",
  "usage",
  "storage_conditions",
  "warning",
];

const fieldGroups = [
  {
    title: "Thông tin sản phẩm",
    keys: ["product_name", "brand", "category", "model", "net_weight"],
  },
  {
    title: "Mã và hạn dùng",
    keys: ["barcode", "batch_number", "manufacturing_date", "expiry_date"],
  },
  {
    title: "Nội dung trên nhãn",
    keys: ["usage", "ingredients", "storage_conditions", "warning"],
  },
  {
    title: "Đơn vị liên quan",
    keys: ["manufacturer", "distributor", "origin"],
  },
];

export default function HomePage() {
  const [loading, setLoading] = useState(false);
  const [geminiAnalyzing, setGeminiAnalyzing] = useState(false);
  const [chatLoading, setChatLoading] = useState(false);
  const [result, setResult] = useState<OCRResult | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [chatInput, setChatInput] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [searchResults, setSearchResults] = useState<SearchItem[]>([]);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [selectedSearchId, setSelectedSearchId] = useState<string | null>(null);
  const [selectedSearchGroup, setSelectedSearchGroup] = useState<SearchGroup | null>(null);
  const [geminiApiKey, setGeminiApiKey] = useState("");
  const [showApiKeySetup, setShowApiKeySetup] = useState(false);
  const [imageViewerOpen, setImageViewerOpen] = useState(false);
  const [imageZoom, setImageZoom] = useState(1);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      text: "Xin chào! Tôi là AI Assistant của OCR Vision. Tôi có thể giúp bạn hiểu rõ hơn về sản phẩm trong ảnh, phân tích văn bản OCR, so sánh giá, hoặc kiểm tra thông tin. Bạn cần hỗ trợ gì hôm nay?",
    },
  ]);

  const displayFields = useMemo(() => {
    if (!result?.fields) return [];
    const keys = Array.from(
      new Set([
        ...fieldOrder,
        ...Object.keys(result.fields),
        ...Object.keys(result.field_details || {}),
      ]),
    );
    return keys
      .map((key) => {
        const value = result.fields[key] ?? result.field_details?.[key]?.value ?? undefined;
        const detail = result.field_details?.[key];
        return { key, value, detail, displayStatus: classifyFieldDisplayStatus(key, value, detail) };
      })
      .filter((item) => hasDisplayValue(item.value));
  }, [result]);

  const usableFields = useMemo(() => {
    return displayFields.filter((item) => item.displayStatus !== "failed");
  }, [displayFields]);

  const failedFields = useMemo(() => {
    return displayFields.filter((item) => item.displayStatus === "failed");
  }, [displayFields]);

  const fieldsByKey = useMemo(() => {
    return Object.fromEntries(usableFields.map((item) => [item.key, item]));
  }, [usableFields]);

  const groupedFields = useMemo(() => {
    const usedKeys = new Set<string>();
    const groups = fieldGroups
      .map((group) => {
        const items = group.keys
          .map((key) => fieldsByKey[key])
          .filter(Boolean);
        items.forEach((item) => usedKeys.add(item.key));
        return { ...group, items };
      })
      .filter((group) => group.items.length > 0);

    const otherItems = usableFields.filter((item) => !usedKeys.has(item.key));
    if (otherItems.length) {
      groups.push({ title: "Thông tin khác", keys: otherItems.map((item) => item.key), items: otherItems });
    }

    return groups;
  }, [usableFields, fieldsByKey]);

  const groupedSearchResults = useMemo(() => {
    return groupSearchResults(searchResults);
  }, [searchResults]);

  const transcriptText = useMemo(() => {
    if (!result) return "";
    if (result.label_text && result.label_text !== result.raw_text) return result.label_text;
    return result.raw_text || "";
  }, [result]);

  const transcriptTitle = useMemo(() => {
    if (!result) return "Văn bản OCR thô";
    if (result.ocr_quality?.gemini_vision && result.label_text) return "Văn bản Gemini Vision đọc từ ảnh";
    if (result.label_text && result.label_text !== result.raw_text) return "Văn bản OCR đã làm sạch";
    return "Văn bản OCR thô";
  }, [result]);

  useEffect(() => {
    setGeminiApiKey(localStorage.getItem("gemini_api_key") || "");
  }, []);

  const saveGeminiApiKey = () => {
    localStorage.setItem("gemini_api_key", geminiApiKey.trim());
    setShowApiKeySetup(false);
  };

  const handleUpload = useCallback(async (file: File) => {
    setLoading(true);
    setError(null);
    setFileName(file.name);
    setPreview(URL.createObjectURL(file));

    try {
      const res = await uploadLabel(file, geminiApiKey);
      if (res.success && res.data) {
        setResult(res.data);
      } else {
        setError(res.error ?? "Lỗi không xác định");
      }
    } catch (e: any) {
      setError(e?.message ?? "Lỗi kết nối server");
    } finally {
      setLoading(false);
    }
  }, [geminiApiKey]);

  const onDrop = useCallback((accepted: File[]) => {
    const file = accepted[0];
    if (!file) return;

    setError(null);
    setResult(null);
    setSelectedFile(file);
    setFileName(file.name);
    setPreview(URL.createObjectURL(file));
  }, []);

  const handleExtractClick = useCallback(() => {
    if (!selectedFile || loading) return;
    void handleUpload(selectedFile);
  }, [handleUpload, loading, selectedFile]);

  const handleSearch = useCallback(async () => {
    const query = searchInput.trim();
    if (!query || searchLoading) return;

    setSearchLoading(true);
    setSearchError(null);

    try {
      const res = await searchProducts(query, 50);
      setSearchResults(res.items || []);
      setSelectedSearchGroup(null);
      if (!res.items?.length) {
        setSearchError("Không tìm thấy ảnh phù hợp trong kho dữ liệu.");
      }
    } catch (e: any) {
      setSearchError(e?.message ?? "Lỗi tìm kiếm dữ liệu");
    } finally {
      setSearchLoading(false);
    }
  }, [searchInput, searchLoading]);

  const handleSelectSearchItem = useCallback(async (item: SearchItem) => {
    setSelectedSearchId(item.file_id);
    setSearchError(null);

    try {
      const res = await getSearchRecord(item.file_id);
      if (!res.success || !res.data) {
        setSearchError("Không đọc được chi tiết ảnh này.");
        return;
      }

      setResult(searchRecordToOCRResult(res.data));
      setPreview(toAbsoluteImageUrl(res.data.image_url));
      setFileName(res.data.original_filename || item.original_filename || item.file_id);
      setSelectedFile(null);
      setError(null);
    } catch (e: any) {
      setSearchError(e?.message ?? "Lỗi mở chi tiết ảnh");
    }
  }, []);

  const handleSelectSearchGroup = useCallback((group: SearchGroup) => {
    setSelectedSearchGroup(group);
    void handleSelectSearchItem(group.representative);
  }, [handleSelectSearchItem]);

  const handleAnalyzeWithGemini = useCallback(async () => {
    if (!result?.file_id || geminiAnalyzing) return;

    if (!geminiApiKey.trim()) {
      setShowApiKeySetup(true);
      setError("Bạn cần nhập Gemini API Key trước khi phân tích sâu ảnh này.");
      return;
    }

    setGeminiAnalyzing(true);
    setError(null);

    try {
      const res = await analyzeIndexedImage(result.file_id, geminiApiKey);
      if (res.success && res.data) {
        setResult(res.data);
      } else {
        setError(res.error ?? "Gemini chưa phân tích được ảnh này.");
      }
    } catch (e: any) {
      setError(e?.message ?? "Lỗi khi gọi Gemini phân tích ảnh.");
    } finally {
      setGeminiAnalyzing(false);
    }
  }, [geminiApiKey, geminiAnalyzing, result?.file_id]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "image/*": [".jpg", ".jpeg", ".png", ".webp", ".tiff"] },
    maxFiles: 1,
    disabled: loading,
  });

  const sendMessage = async (text = chatInput) => {
    const question = text.trim();
    if (!question || chatLoading) return;

    setChatInput("");
    setMessages((prev) => [...prev, { id: crypto.randomUUID(), role: "user", text: question }]);
    setChatLoading(true);

    try {
      const res = await askGemini(question, result?.file_id, geminiApiKey, true);
      setMessages((prev) => [...prev, { id: crypto.randomUUID(), role: "assistant", text: res.answer }]);
    } catch (e: any) {
      setMessages((prev) => [
        ...prev,
        { id: crypto.randomUUID(), role: "assistant", text: e?.message ?? "Gemini chưa phản hồi được lúc này." },
      ]);
    } finally {
      setChatLoading(false);
    }
  };

  return (
    <main className="min-h-screen overflow-hidden bg-[#080b14] text-slate-100">
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-[282px] border-r border-[#202638] bg-[#0b0f1a] lg:flex lg:flex-col">
        <div className="flex h-[86px] items-center gap-3 border-b border-[#202638] px-8">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-violet-400/30 bg-violet-500/10 text-violet-200 shadow-[0_0_24px_rgba(139,92,246,0.18)]">
            <BrandMarkIcon />
          </div>
          <div className="flex items-center gap-2">
            <span className="text-xl font-black text-white">OCR Vision</span>
            <span className="rounded-md bg-violet-500/15 px-2 py-1 text-xs font-semibold text-violet-300">Studio</span>
          </div>
        </div>

        <nav className="space-y-3 p-5">
          <button className="flex h-14 w-full items-center gap-3 rounded-md bg-violet-600 px-5 text-left text-sm font-semibold text-white shadow-[0_0_28px_rgba(124,58,237,0.28)]">
            <ScanLabelIcon className="h-5 w-5 shrink-0" />
            OCR Nhãn sản phẩm
          </button>
          <button
            onClick={() => document.getElementById("product-search-input")?.focus()}
            className="flex h-14 w-full items-center gap-3 rounded-md px-5 text-left text-sm font-semibold text-slate-300 transition hover:bg-white/5 hover:text-white"
          >
            <SearchIcon className="h-5 w-5 shrink-0" />
            Tìm kiếm sản phẩm
          </button>
        </nav>
      </aside>

      {showApiKeySetup && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-md rounded-lg border border-[#302f45] bg-[#11111a] p-5">
            <h2 className="text-sm font-semibold text-white">Thiết lập Gemini API Key</h2>
            <p className="mt-2 text-xs leading-5 text-slate-500">
              Key chỉ lưu trong trình duyệt của bạn và được gửi kèm khi upload ảnh để Gemini Vision trích xuất nhãn sản phẩm.
            </p>
            <input
              value={geminiApiKey}
              onChange={(event) => setGeminiApiKey(event.target.value)}
              placeholder="Nhập Gemini API Key"
              className="mt-4 h-10 w-full rounded-lg border border-violet-400/25 bg-[#0b0b14] px-3 text-sm text-white outline-none"
              type="password"
            />
            <div className="mt-4 flex justify-end gap-2">
              <button
                onClick={() => setShowApiKeySetup(false)}
                className="rounded-lg border border-[#302f45] px-3 py-2 text-xs text-slate-300"
              >
                Hủy
              </button>
              <button onClick={saveGeminiApiKey} className="rounded-lg bg-violet-500 px-3 py-2 text-xs font-semibold text-white">
                Lưu
              </button>
            </div>
          </div>
        </div>
      )}

      {imageViewerOpen && preview && (
        <div className="fixed inset-0 z-50 flex flex-col bg-black/90 p-4">
          <div className="mb-3 flex items-center justify-between gap-3">
            <div>
              <p className="text-sm font-semibold text-white">{fileName || selectedSearchGroup?.display.title || "Ảnh sản phẩm"}</p>
              <p className="text-xs text-slate-500">Dùng nút +/- để phóng to, thu nhỏ ảnh.</p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setImageZoom((value) => Math.max(0.5, Number((value - 0.25).toFixed(2))))}
                className="h-9 w-9 rounded-md border border-[#302f45] bg-[#11111a] text-lg text-white"
              >
                −
              </button>
              <button
                type="button"
                onClick={() => setImageZoom(1)}
                className="h-9 rounded-md border border-[#302f45] bg-[#11111a] px-3 text-xs font-semibold text-slate-300"
              >
                {Math.round(imageZoom * 100)}%
              </button>
              <button
                type="button"
                onClick={() => setImageZoom((value) => Math.min(3, Number((value + 0.25).toFixed(2))))}
                className="h-9 w-9 rounded-md border border-[#302f45] bg-[#11111a] text-lg text-white"
              >
                +
              </button>
              <button
                type="button"
                onClick={() => setImageViewerOpen(false)}
                className="h-9 rounded-md bg-violet-600 px-4 text-xs font-semibold text-white"
              >
                Đóng
              </button>
            </div>
          </div>
          <div className="min-h-0 flex-1 overflow-auto rounded-lg border border-[#25243a] bg-black">
            <div className="flex min-h-full items-center justify-center p-6">
              <Image
                src={preview}
                alt={fileName || "Ảnh phóng to"}
                width={1600}
                height={1200}
                unoptimized
                style={{ transform: `scale(${imageZoom})` }}
                className="max-h-[78vh] w-auto max-w-none origin-center object-contain transition-transform"
              />
            </div>
          </div>
        </div>
      )}

      <div className="min-h-screen lg:pl-[282px]">
      <div className="grid min-h-screen gap-5 p-4 lg:grid-cols-[minmax(0,1fr)_365px] xl:grid-cols-[minmax(0,1fr)_390px]">
        <section className="min-w-0 space-y-4">
          <div className="flex min-h-[64px] items-start justify-between gap-4">
            <div>
              <h1 className="text-2xl font-black text-white">OCR Nhãn sản phẩm</h1>
              <p className="mt-2 text-sm text-slate-400">
                Trích xuất thông tin từ nhãn sản phẩm nhanh chóng và chính xác.
              </p>
            </div>
            <div className="flex shrink-0 gap-3">
              <button
                onClick={() => setShowApiKeySetup(true)}
                className="flex h-12 w-12 items-center justify-center rounded-md border border-[#273149] bg-[#0d1220] text-slate-300 transition hover:border-violet-400/50 hover:text-violet-100"
                title="Thiết lập Gemini API Key"
              >
                <SettingsIcon className="h-5 w-5" />
              </button>
              <button
                {...getRootProps()}
                className="flex h-12 items-center gap-2 rounded-md bg-violet-600 px-6 text-sm font-semibold text-white shadow-[0_0_28px_rgba(124,58,237,0.3)]"
              >
                <input {...getInputProps()} />
                <UploadIcon className="h-4 w-4" />
                Tải ảnh lên
              </button>
            </div>
          </div>

          <div className="overflow-hidden rounded-lg border border-[#252b3d] bg-[#0f1422] shadow-[0_18px_70px_rgba(0,0,0,0.32)]">
            <div className="grid min-h-[208px] md:grid-cols-[1.38fr_0.95fr_0.95fr]">
              <div className="p-7">
                <div className="mb-4 text-base font-bold text-white">1. Tải ảnh lên</div>
                <div
                  {...getRootProps()}
                  className={`flex h-[116px] cursor-pointer flex-col justify-between rounded-md border border-dashed px-4 py-4 transition ${
                    isDragActive ? "border-violet-300 bg-violet-500/10" : "border-violet-400/35 bg-[#0b0f1c]"
                  } ${loading ? "cursor-wait opacity-70" : ""}`}
                >
                  <input {...getInputProps()} />
                  <p className="text-[12px] text-slate-400">Kéo thả ảnh vào đây hoặc</p>
                  <div className="flex items-center justify-center gap-7">
                    <UploadCloudIcon />
                    <div className="flex items-center gap-2 rounded-md bg-violet-600 px-7 py-2.5 text-sm font-semibold text-white shadow-[0_0_24px_rgba(124,58,237,0.32)]">
                      <UploadIcon className="h-4 w-4" />
                      Chọn ảnh
                    </div>
                  </div>
                  <p className="text-center text-[12px] text-slate-500">Hỗ trợ: JPG, PNG, WEBP (tối đa 20MB)</p>
                </div>
              </div>

              <div className="relative border-t border-[#252b3d] p-7 md:border-l md:border-t-0">
                <StepArrow />
                <div className="mb-3 text-base font-bold text-white">2. Trích xuất thông tin</div>
                <p className="max-w-xs text-sm leading-6 text-slate-400">
                  Hệ thống sẽ tự động trích xuất thông tin từ ảnh.
                </p>
                <div className="mt-5 flex justify-center md:mt-4">
                  <OcrDocumentIcon />
                </div>
              </div>

              <div className="relative border-t border-[#252b3d] p-7 md:border-l md:border-t-0">
                <StepArrow />
                <div className="mb-3 text-base font-bold text-white">3. Kết quả trích xuất</div>
                <p className="max-w-xs text-sm leading-6 text-slate-400">
                  Xem thông tin chi tiết được trích xuất từ ảnh.
                </p>
                <div className="mx-auto mt-6 flex h-[70px] w-[70px] items-center justify-center rounded-full border border-emerald-400/35 bg-emerald-400/10 text-emerald-200 shadow-[0_0_24px_rgba(52,211,153,0.16)]">
                  <ResultCheckIcon className="h-9 w-9" />
                </div>
              </div>
            </div>
          </div>

          {error && (
            <p className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
              {error}
            </p>
          )}

          <div className="grid gap-4 xl:grid-cols-[minmax(360px,0.9fr)_minmax(420px,1.1fr)]">
            <section className="rounded-lg border border-[#25243a] bg-[#10101a] p-4">
              <div className="mb-3 flex items-center justify-between gap-3">
                <h2 className="text-sm font-bold text-white">
                  {selectedSearchGroup ? "Ảnh sản phẩm" : "Ảnh đã tải lên"}
                </h2>
                {selectedSearchGroup && (
                  <span className="rounded-full bg-violet-500/10 px-2 py-1 text-[11px] text-violet-200">
                    {selectedSearchGroup.items.length} ảnh
                  </span>
                )}
              </div>

              {preview ? (
                <button
                  type="button"
                  onClick={() => {
                    setImageZoom(1);
                    setImageViewerOpen(true);
                  }}
                  className="block w-full overflow-hidden rounded-lg border border-[#25243a] bg-black text-left transition hover:border-violet-400/60"
                  title="Bấm để phóng to ảnh"
                >
                  <Image
                    src={preview}
                    alt={fileName || selectedSearchGroup?.display.title || "Ảnh OCR"}
                    width={1200}
                    height={900}
                    unoptimized
                    className="h-auto max-h-[430px] w-full object-contain"
                  />
                </button>
              ) : (
                <div className="flex min-h-[320px] flex-col items-center justify-center rounded-lg border border-[#25243a] bg-[#0b0b14] text-center">
                  <EmptyImageIcon />
                  <p className="text-sm font-semibold text-slate-500">Chưa có ảnh được chọn</p>
                  <p className="mt-2 text-xs text-slate-600">Tải ảnh lên hoặc chọn sản phẩm từ kết quả tìm kiếm.</p>
                </div>
              )}

              {preview && selectedFile && (
                <button
                  onClick={handleExtractClick}
                  disabled={loading}
                  className="mt-3 h-10 w-full rounded-lg bg-violet-600 px-4 text-sm font-semibold text-white shadow-[0_0_24px_rgba(124,58,237,0.22)] transition hover:bg-violet-500 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {loading ? "Đang trích xuất..." : "Trích xuất văn bản"}
                </button>
              )}

              {selectedSearchGroup && (
                <div className="mt-4">
                  <div className="mb-3">
                    <h3 className="truncate text-lg font-bold text-white">{selectedSearchGroup.display.title}</h3>
                    {selectedSearchGroup.display.subtitle && (
                      <p className="mt-1 truncate text-sm text-slate-400">{selectedSearchGroup.display.subtitle}</p>
                    )}
                    <p className="mt-1 text-xs text-slate-600">
                      {[selectedSearchGroup.display.category, `${selectedSearchGroup.items.length} ảnh trong kho`].filter(Boolean).join(" · ")}
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => void handleAnalyzeWithGemini()}
                    disabled={geminiAnalyzing || !result?.file_id}
                    className="mb-3 h-10 w-full rounded-lg border border-emerald-400/30 bg-emerald-400/10 px-4 text-xs font-semibold text-emerald-200 transition hover:border-emerald-300 hover:bg-emerald-400/15 disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {geminiAnalyzing ? "Đang trích xuất..." : "Trích xuất thông tin chi tiết"}
                  </button>

                  {selectedSearchGroup.items.length > 1 && (
                    <div className="flex gap-2 overflow-x-auto pb-1">
                      {selectedSearchGroup.items.map((item, index) => (
                        <button
                          key={item.file_id}
                          type="button"
                          onClick={() => void handleSelectSearchItem(item)}
                          className={`relative h-16 w-16 shrink-0 overflow-hidden rounded-md border bg-black transition ${
                            item.file_id === selectedSearchId
                              ? "border-violet-300"
                              : "border-[#302f45] hover:border-violet-400/60"
                          }`}
                        >
                          {item.image_url && (
                            <Image
                              src={toAbsoluteImageUrl(item.image_url)}
                              alt={`${selectedSearchGroup.display.title} ${index + 1}`}
                              width={96}
                              height={96}
                              unoptimized
                              className="h-full w-full object-cover"
                            />
                          )}
                          <span className="absolute bottom-0 right-0 bg-black/70 px-1 text-[10px] text-slate-300">
                            {index + 1}
                          </span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </section>

            <section className="rounded-lg border border-[#25243a] bg-[#10101a] p-4">
              <div className="mb-4 flex items-center justify-between gap-3">
                <h2 className="text-sm font-bold text-white">Thông tin trích xuất</h2>
                {result && (
                  <span className="rounded-full bg-emerald-400/10 px-2 py-1 text-[11px] font-semibold text-emerald-300">
                    Đã chọn ảnh
                  </span>
                )}
              </div>

              {result ? (
                <div className="overflow-hidden rounded-lg border border-[#25243a]">
                  <table className="w-full border-collapse text-sm">
                    <tbody>
                      {buildExtractionRows(result).map((row) => (
                        <tr key={row.label} className="border-b border-[#25243a] last:border-b-0">
                          <td className="w-40 bg-[#0b0b14] px-3 py-3 text-xs font-medium text-slate-500">
                            {row.label}
                          </td>
                          <td className="px-3 py-3 text-sm leading-5 text-slate-200">
                            {row.value || "Chưa có dữ liệu"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="flex min-h-[320px] flex-col items-center justify-center rounded-lg border border-[#25243a] bg-[#0b0b14] text-center">
                  <EmptyTableIcon />
                  <p className="text-sm font-semibold text-slate-500">Chưa có thông tin trích xuất</p>
                  <p className="mt-2 max-w-sm text-xs leading-5 text-slate-600">
                    Chọn sản phẩm hoặc tải ảnh lên để xem bảng thông tin.
                  </p>
                </div>
              )}
            </section>
          </div>

          <section className="rounded-lg border border-[#25243a] bg-[#10101a] p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-bold text-white">Tìm kiếm sản phẩm</h2>
              {groupedSearchResults.length > 0 && (
                <span className="text-xs text-slate-600">{groupedSearchResults.length} nhóm</span>
              )}
            </div>
            <div className="flex gap-2">
              <input
                id="product-search-input"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                onKeyDown={(event) => event.key === "Enter" && void handleSearch()}
                placeholder="Nhập tên sản phẩm, thương hiệu, thành phần..."
                className="h-10 min-w-0 flex-1 rounded-lg border border-[#302f45] bg-[#0b0b14] px-3 text-sm text-white outline-none placeholder:text-slate-600 focus:border-violet-300"
              />
              <button
                type="button"
                onClick={() => void handleSearch()}
                disabled={!searchInput.trim() || searchLoading}
                className="h-10 shrink-0 rounded-lg bg-violet-500 px-5 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-60"
              >
                {searchLoading ? "..." : "Tìm kiếm"}
              </button>
            </div>

            {searchError && (
              <p className="mt-3 rounded-lg border border-amber-400/25 bg-amber-400/10 p-3 text-xs text-amber-100">
                {searchError}
              </p>
            )}

            {groupedSearchResults.length > 0 && (
              <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
                {groupedSearchResults.map((group) => (
                  <button
                    key={group.key}
                    type="button"
                    onClick={() => handleSelectSearchGroup(group)}
                    className={`rounded-lg border bg-[#0b0b14] p-3 text-left transition ${
                      group.items.some((item) => item.file_id === selectedSearchId)
                        ? "border-violet-300 bg-violet-500/15"
                        : "border-[#25243a] hover:border-violet-400/50"
                    }`}
                  >
                    <div className="mb-3 aspect-[4/3] overflow-hidden rounded-md border border-[#25243a] bg-black">
                      {group.representative.image_url && (
                        <Image
                          src={toAbsoluteImageUrl(group.representative.image_url)}
                          alt={group.display.title}
                          width={320}
                          height={240}
                          unoptimized
                          className="h-full w-full object-cover"
                        />
                      )}
                    </div>
                    <p className="truncate text-sm font-semibold text-slate-100">{group.display.title}</p>
                    {group.display.subtitle && (
                      <p className="mt-1 truncate text-[11px] text-slate-500">{group.display.subtitle}</p>
                    )}
                    <p className="mt-2 text-[11px] text-slate-600">
                      {[group.display.category, `${group.items.length} ảnh`].filter(Boolean).join(" · ")}
                    </p>
                  </button>
                ))}
              </div>
            )}
          </section>
        </section>

        <aside className="sticky top-4 flex h-[750px] max-h-[calc(100vh-2rem)] min-w-0 flex-col overflow-hidden rounded-lg border border-[#202842] bg-[#0b1020] shadow-[0_20px_80px_rgba(0,0,0,0.35)]">
          <div className="flex items-center justify-between border-b border-[#202842] p-4">
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-violet-500 to-violet-700 text-white shadow-[0_0_26px_rgba(139,92,246,0.35)]">
                <AssistantIcon className="h-6 w-6" />
              </div>
              <div>
                <h2 className="text-sm font-bold text-white">AI Assistant</h2>
                <p className="mt-1 flex items-center gap-1 text-[11px] text-emerald-400">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  Online
                </p>
              </div>
            </div>
            <button
              onClick={() => setShowApiKeySetup(true)}
              className="flex h-9 w-9 items-center justify-center rounded-lg border border-[#273149] bg-[#0f1729] text-sm text-slate-400 transition hover:border-violet-400/50 hover:text-violet-100"
              title="Thiết lập Gemini API Key"
            >
              <SettingsIcon className="h-4 w-4" />
            </button>
          </div>

          <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4">
            {messages.map((message) => (
              <div
                key={message.id}
                className={`group flex gap-3 ${
                  message.role === "user"
                    ? "justify-end"
                    : "justify-start"
                }`}
              >
                {message.role === "assistant" && (
                  <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-violet-400/25 bg-violet-500/15 text-xs text-violet-200">
                    ✦
                  </div>
                )}
                <div
                  className={`max-w-[82%] rounded-lg border px-4 py-3 text-xs leading-6 shadow-[0_10px_30px_rgba(0,0,0,0.16)] ${
                    message.role === "user"
                      ? "border-violet-400/40 bg-violet-600 text-white"
                      : "border-[#202842] bg-[#151b2d] text-slate-200"
                  }`}
                >
                  <p>{message.text}</p>
                  {message.role === "assistant" && (
                    <p className="mt-4 text-[10px] text-slate-500">10:30 AM</p>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div className="shrink-0 border-t border-[#202842] p-4">
            <div className="flex items-center gap-2 rounded-lg border border-[#202842] bg-[#111827] p-2">
              <input
                value={chatInput}
                onChange={(event) => setChatInput(event.target.value)}
                onKeyDown={(event) => event.key === "Enter" && void sendMessage()}
                placeholder="Nhập câu hỏi của bạn..."
                className="h-9 min-w-0 flex-1 bg-transparent px-2 text-xs text-white outline-none placeholder:text-slate-500"
              />
              <button
                onClick={() => void sendMessage()}
                disabled={!chatInput.trim() || chatLoading}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-slate-600 text-sm font-bold text-white shadow-[0_0_18px_rgba(148,163,184,0.24)] transition hover:bg-violet-500 disabled:cursor-not-allowed disabled:opacity-50"
                title="Gửi câu hỏi"
              >
                ↟
              </button>
            </div>
            <p className="mt-3 text-center text-[10px] text-slate-600">AI có thể mắc lỗi. Hãy kiểm tra thông tin quan trọng.</p>
          </div>
        </aside>
      </div>
      </div>

      <div className="hidden">
        <section className="border-r border-[#25243a]">
          <div className="border-b border-[#25243a] p-4">
            <PanelTitle>Tải ảnh lên</PanelTitle>
            <div
              {...getRootProps()}
              className={`mt-4 flex h-40 cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed transition ${
                isDragActive ? "border-violet-400 bg-violet-500/10" : "border-violet-400/35 bg-[#0b0b14]"
              } ${loading ? "cursor-wait opacity-70" : ""}`}
            >
              <input {...getInputProps()} />
              <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl border border-violet-400/30 bg-violet-300/10 text-violet-300">
                +
              </div>
              <p className="text-sm font-medium text-violet-100">Kéo thả ảnh hoặc chọn file</p>
              <p className="mt-3 text-[11px] text-slate-500">PNG, JPG, WEBP, TIFF tối đa 50MB</p>
            </div>
          </div>

          <div className="border-b border-[#25243a] p-4">
            <button
              onClick={handleExtractClick}
              disabled={!preview || loading}
              className="h-10 w-full rounded-lg bg-violet-500 font-semibold text-white shadow-[0_0_30px_rgba(139,92,246,0.22)] transition hover:bg-violet-400 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading ? "Đang trích xuất..." : "Trích xuất văn bản"}
            </button>
            {error && <p className="mt-3 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">{error}</p>}
          </div>

          <div className="border-b border-[#25243a] p-4">
            <PanelTitle>Tìm trong kho dữ liệu</PanelTitle>
            <div className="mt-3 flex gap-2">
              <input
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                onKeyDown={(event) => event.key === "Enter" && void handleSearch()}
                placeholder="Nhập dầu gội, hạt điều, sữa..."
                className="h-10 min-w-0 flex-1 rounded-lg border border-violet-400/25 bg-[#0b0b14] px-3 text-sm text-white outline-none placeholder:text-slate-600 focus:border-violet-300"
              />
              <button
                type="button"
                onClick={() => void handleSearch()}
                disabled={!searchInput.trim() || searchLoading}
                className="h-10 shrink-0 rounded-lg bg-violet-500 px-4 text-xs font-semibold text-white disabled:cursor-not-allowed disabled:opacity-60"
              >
                {searchLoading ? "..." : "Tìm"}
              </button>
            </div>

            {searchError && (
              <p className="mt-3 rounded-lg border border-amber-400/25 bg-amber-400/10 p-3 text-xs text-amber-100">
                {searchError}
              </p>
            )}

            {groupedSearchResults.length > 0 && (
              <div className="mt-4 max-h-[360px] space-y-2 overflow-y-auto pr-1">
                {groupedSearchResults.map((group) => {
                  return (
                    <button
                      key={group.key}
                      type="button"
                      onClick={() => handleSelectSearchGroup(group)}
                      className={`flex w-full gap-3 rounded-lg border p-2 text-left transition ${
                        group.items.some((item) => item.file_id === selectedSearchId)
                          ? "border-violet-300 bg-violet-500/15"
                          : "border-[#25243a] bg-[#0b0b14] hover:border-violet-400/50"
                      }`}
                    >
                      <div className="h-16 w-16 shrink-0 overflow-hidden rounded-md border border-[#25243a] bg-black">
                        {group.representative.image_url ? (
                          <Image
                            src={toAbsoluteImageUrl(group.representative.image_url)}
                            alt={group.display.title}
                            width={96}
                            height={96}
                            unoptimized
                            className="h-full w-full object-cover"
                          />
                        ) : (
                          <div className="flex h-full w-full items-center justify-center text-[10px] text-slate-700">
                            OCR
                          </div>
                        )}
                      </div>
                      <div className="min-w-0 flex-1 py-1">
                        <p className="truncate text-sm font-semibold text-slate-100">
                          {group.display.title}
                        </p>
                        {group.display.subtitle && (
                          <p className="mt-1 truncate text-[11px] leading-4 text-slate-500">
                            {group.display.subtitle}
                          </p>
                        )}
                        <div className="mt-1 flex min-w-0 items-center gap-2 text-[11px] leading-4 text-slate-600">
                          {group.display.category && (
                            <span className="truncate">{group.display.category}</span>
                          )}
                          <span className="shrink-0">{group.items.length} ảnh</span>
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          <div className="flex min-h-[420px] flex-col items-center justify-center p-5 text-center">
            {preview ? (
              <div className="w-full overflow-hidden rounded-xl border border-[#25243a] bg-black">
                <Image
                  src={preview}
                  alt={fileName || "Ảnh OCR"}
                  width={1200}
                  height={900}
                  unoptimized
                  className="h-auto max-h-[430px] w-full object-contain"
                />
              </div>
            ) : (
              <>
                <div className="mb-5 h-6 w-6 border border-[#25243a]" />
                <p className="text-xs text-slate-600">Tải ảnh lên và nhấn</p>
                <p className="text-sm font-semibold text-slate-700">Trích xuất văn bản để bắt đầu</p>
              </>
            )}
          </div>
        </section>

        <section className="grid min-h-[calc(100vh-51px)] grid-cols-1 lg:grid-cols-[minmax(420px,1fr)_360px] xl:grid-cols-[minmax(520px,1fr)_390px]">
          <div className="flex min-h-[calc(100vh-51px)] min-w-0 flex-col border-r border-[#25243a]">
            <div className="border-b border-[#25243a] p-4">
              <PanelTitle>Thông tin trích xuất</PanelTitle>
              <p className="mt-2 text-xs text-slate-500">
                Các trường OCR được tách riêng để kiểm tra nhanh sau khi upload ảnh.
              </p>
            </div>

            <div className="flex-1 overflow-y-auto p-4">
              {result ? (
                <div className="space-y-4">
                {selectedSearchGroup && (
                  <ProductGalleryPanel
                    group={selectedSearchGroup}
                    selectedFileId={selectedSearchId}
                    onSelectImage={handleSelectSearchItem}
                    onAnalyzeDetail={handleAnalyzeWithGemini}
                    analyzing={geminiAnalyzing}
                    canAnalyze={Boolean(result?.file_id)}
                  />
                )}
                <div className="rounded-lg border border-[#25243a] bg-[#11111a] p-4">
                <div className="mb-4 flex items-start justify-between gap-3">
                  <div>
                    <PanelTitle>Thông tin trích xuất</PanelTitle>
                    <p className="mt-2 text-xs text-slate-500">
                      Chỉ đưa dữ liệu đủ tin cậy vào trường chính; đoạn OCR lỗi được gom riêng để kiểm tra.
                    </p>
                  </div>
                  <div className="flex shrink-0 flex-col items-end gap-2">
                    <span className="rounded-full border border-violet-400/30 px-2 py-1 text-xs text-slate-400">
                      {(result.confidence_score * 100).toFixed(1)}%
                    </span>
                    <button
                      type="button"
                      onClick={() => void handleAnalyzeWithGemini()}
                      disabled={geminiAnalyzing || !result.file_id}
                      className="rounded-lg border border-emerald-400/30 bg-emerald-400/10 px-3 py-2 text-xs font-semibold text-emerald-200 hover:border-emerald-300 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {geminiAnalyzing ? "Đang phân tích..." : "Phân tích bằng Gemini"}
                    </button>
                  </div>
                </div>

                {result.ocr_quality?.status && result.ocr_quality.status !== "good" && (
                  <div className="mb-3 rounded-md border border-amber-400/20 bg-amber-400/10 p-3 text-xs leading-5 text-amber-100">
                    OCR đang đọc ảnh chưa ổn định. Các đoạn chữ nhỏ có thể bị sai dấu hoặc méo ký tự; hãy thử ảnh gần hơn hoặc bật Gemini Vision để đọc trực tiếp từ ảnh.
                  </div>
                )}

                {result.ocr_quality && (
                  <div className="mb-3 grid grid-cols-3 gap-2 text-center text-[11px]">
                    <div className="rounded-md bg-[#0b0b14] p-2 text-slate-500">
                      OCR: <span className="text-slate-300">{result.ocr_quality.status}</span>
                    </div>
                    <div className="rounded-md bg-[#0b0b14] p-2 text-slate-500">
                      Conf: <span className="text-slate-300">{result.ocr_quality.avg_confidence ?? 0}%</span>
                    </div>
                    <div className="rounded-md bg-[#0b0b14] p-2 text-slate-500">
                      Token: <span className="text-slate-300">{result.ocr_quality.useful_tokens ?? 0}</span>
                    </div>
                    {result.ocr_quality.source && (
                      <div className="col-span-3 rounded-md bg-[#0b0b14] p-2 text-slate-500">
                        Nguồn OCR tốt nhất: <span className="text-slate-300">{result.ocr_quality.source}</span>
                      </div>
                    )}
                  </div>
                )}

                {groupedFields.length ? (
                  <div className="space-y-4">
                    {groupedFields.map((group) => (
                      <section key={group.title} className="rounded-md border border-[#202033] bg-[#0b0b14] p-3">
                        <h3 className="mb-3 text-xs font-semibold uppercase tracking-[0.22em] text-violet-200">
                          {group.title}
                        </h3>
                        <div className="grid gap-2">
                          {group.items.map(({ key, value, detail }) => (
                            <FieldCard
                              key={key}
                              fieldKey={key}
                              value={value}
                              detail={detail}
                              displayStatus={classifyFieldDisplayStatus(key, value, detail)}
                            />
                          ))}
                        </div>
                      </section>
                    ))}
                  </div>
                ) : (
                  <div className="rounded-md border border-amber-400/20 bg-amber-400/10 p-3 text-sm text-amber-100">
                    Không tìm thấy trường thông tin sản phẩm trong ảnh này. Ứng dụng vẫn đã đọc OCR; xem phần văn bản bên dưới để kiểm tra nội dung nhận diện.
                  </div>
                )}

                {failedFields.length > 0 && (
                  <section className="mt-4 rounded-md border border-rose-400/20 bg-rose-400/5 p-3">
                    <h3 className="mb-3 text-xs font-semibold uppercase tracking-[0.22em] text-rose-200">
                      Không đủ tin cậy
                    </h3>
                    <div className="grid gap-2">
                      {failedFields.map(({ key, value, detail }) => (
                        <FailedFieldCard key={key} fieldKey={key} value={value} detail={detail} />
                      ))}
                    </div>
                  </section>
                )}

                <details open={!groupedFields.length} className="mt-3 rounded-md border border-[#25243a] bg-[#0b0b14]">
                  <summary className="cursor-pointer px-3 py-2 text-xs font-medium text-slate-300">
                    {transcriptTitle}
                  </summary>
                  <pre className="max-h-80 overflow-auto whitespace-pre-wrap border-t border-[#25243a] p-3 text-xs leading-5 text-slate-300">
                    {transcriptText || "Không có dữ liệu OCR"}
                  </pre>
                </details>
              </div>
              </div>
              ) : (
                <div className="flex min-h-[360px] flex-col items-center justify-center rounded-lg border border-[#25243a] bg-[#0b0b14] p-6 text-center">
                  <div className="mb-4 h-8 w-8 rounded-lg border border-violet-400/30" />
                  <p className="text-sm font-semibold text-slate-500">Chưa có thông tin trích xuất</p>
                  <p className="mt-2 max-w-sm text-xs leading-5 text-slate-600">
                    Tải ảnh lên để OCR nhận diện văn bản và hiển thị các trường sản phẩm tại đây.
                  </p>
                </div>
              )}
            </div>
          </div>

          <aside className="flex h-[520px] min-h-0 flex-col border-t border-[#25243a] lg:sticky lg:top-[51px] lg:h-[calc(100vh-51px)] lg:border-t-0">
            <div className="flex items-center justify-between border-b border-[#25243a] p-4">
              <div className="flex items-center gap-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-violet-500 to-pink-500 font-black">G</div>
                <div>
                  <h2 className="font-bold text-white">Gemini AI Assistant</h2>
                  <p className="text-xs text-emerald-400">Sẵn sàng hỗ trợ</p>
                </div>
              </div>
              <button className="rounded-lg border border-violet-400/30 px-3 py-2 text-xs text-slate-400">↗</button>
            </div>

            <div className={`border-b px-4 py-3 text-xs font-semibold ${geminiApiKey ? "border-emerald-500/25 bg-emerald-500/10 text-emerald-300" : "border-rose-500/25 bg-rose-500/10 text-rose-300"}`}>
              {geminiApiKey ? "Gemini Vision đã sẵn sàng - upload lại ảnh để trích xuất đầy đủ hơn" : "Chưa có API Key - nhập để thiết lập Gemini Vision"}
            </div>

            <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-4">
              {messages.map((message) => (
                <div
                  key={message.id}
                  className={`max-w-[86%] rounded-lg border px-4 py-3 text-sm leading-relaxed ${
                    message.role === "user"
                      ? "ml-auto border-violet-400/40 bg-violet-500/20 text-violet-50"
                      : "border-[#302f45] bg-[#1d1c2b] text-white"
                  }`}
                >
                  {message.text}
                </div>
              ))}
            </div>

            <div className="shrink-0 border-t border-[#25243a] p-3">
              <div className="mb-3 flex flex-wrap gap-2">
                {["Phân tích OCR", "Đánh giá giá", "Tìm thay thế", "So sánh"].map((action) => (
                  <button
                    key={action}
                    onClick={() => void sendMessage(action)}
                    className="rounded-full border border-violet-400/30 px-3 py-1 text-[11px] text-slate-400 hover:text-violet-100"
                  >
                    {action}
                  </button>
                ))}
              </div>
              <div className="flex gap-2">
                <input
                  value={chatInput}
                  onChange={(event) => setChatInput(event.target.value)}
                  onKeyDown={(event) => event.key === "Enter" && void sendMessage()}
                  placeholder="Hỏi Gemini về sản phẩm, OCR, giá cả..."
                  className="h-10 min-w-0 flex-1 rounded-lg border border-violet-400/25 bg-[#1a1a29] px-3 text-sm outline-none placeholder:text-slate-500 focus:border-violet-300"
                />
                <button
                  onClick={() => void sendMessage()}
                  disabled={!chatInput.trim() || chatLoading}
                  className="h-10 w-11 rounded-lg bg-violet-500 font-bold text-white disabled:opacity-60"
                >
                  ↑
                </button>
              </div>
            </div>
          </aside>
        </section>
      </div>
    </main>
  );
}

function FieldCard({
  fieldKey,
  value,
  detail,
  displayStatus,
}: {
  fieldKey: string;
  value?: string | null;
  detail?: FieldDetail;
  displayStatus: DisplayStatus;
}) {
  const confidence =
    typeof detail?.confidence === "number" ? `${(detail.confidence * 100).toFixed(0)}%` : "cần kiểm tra";
  const status = displayStatus === "confirmed" ? "Đã nhận diện" : "Cần kiểm tra";
  const isReview = displayStatus !== "confirmed";

  return (
    <div className="rounded-md border border-[#25243a] bg-[#11111a] p-3">
      <div className="mb-2 flex items-center justify-between gap-3">
        <span className="text-xs font-medium text-slate-400">{fieldLabels[fieldKey] || fieldKey}</span>
        <span
          className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] ${
            isReview ? "bg-amber-400/10 text-amber-300" : "bg-emerald-400/10 text-emerald-300"
          }`}
        >
          {status}
        </span>
      </div>
      <p className="max-h-32 overflow-auto whitespace-pre-wrap break-words text-sm font-medium leading-6 text-slate-100">
        {value}
      </p>
      <div className="mt-2 flex flex-wrap gap-2 text-[11px] text-slate-600">
        <span>{detail?.source || "ocr"}</span>
        <span>·</span>
        <span>{confidence}</span>
        {detail?.warning && (
          <>
            <span>·</span>
            <span>{detail.warning}</span>
          </>
        )}
      </div>
      {detail?.source_text && detail.source_text !== value && (
        <details className="mt-2 rounded border border-[#25243a] bg-[#0b0b14]">
          <summary className="cursor-pointer px-2 py-1 text-[11px] text-slate-500">Bằng chứng OCR</summary>
          <p className="max-h-24 overflow-auto whitespace-pre-wrap break-words border-t border-[#25243a] p-2 text-xs leading-5 text-slate-400">
            {detail.source_text}
          </p>
        </details>
      )}
    </div>
  );
}

function ProductGalleryPanel({
  group,
  selectedFileId,
  onSelectImage,
  onAnalyzeDetail,
  analyzing,
  canAnalyze,
}: {
  group: SearchGroup;
  selectedFileId: string | null;
  onSelectImage: (item: SearchItem) => void;
  onAnalyzeDetail: () => void;
  analyzing: boolean;
  canAnalyze: boolean;
}) {
  const selectedItem = group.items.find((item) => item.file_id === selectedFileId) || group.representative;

  return (
    <section className="rounded-lg border border-[#25243a] bg-[#11111a] p-4">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div className="min-w-0">
          <PanelTitle>Sản phẩm trong kho</PanelTitle>
          <h3 className="mt-2 truncate text-lg font-bold text-white">{group.display.title}</h3>
          {group.display.subtitle && (
            <p className="mt-1 truncate text-sm text-slate-400">{group.display.subtitle}</p>
          )}
          <p className="mt-1 text-xs text-slate-600">
            {[group.display.category, `${group.items.length} ảnh trong kho`].filter(Boolean).join(" · ")}
          </p>
        </div>
      </div>

      <div className="overflow-hidden rounded-lg border border-[#25243a] bg-black">
        {selectedItem.image_url ? (
          <Image
            src={toAbsoluteImageUrl(selectedItem.image_url)}
            alt={group.display.title}
            width={1200}
            height={760}
            unoptimized
            className="h-auto max-h-[360px] w-full object-contain"
          />
        ) : (
          <div className="flex h-56 items-center justify-center text-sm text-slate-700">Không có ảnh</div>
        )}
      </div>

      <div className="mt-3 flex justify-end">
        <button
          type="button"
          onClick={onAnalyzeDetail}
          disabled={analyzing || !canAnalyze}
          className="rounded-lg border border-emerald-400/30 bg-emerald-400/10 px-4 py-2 text-xs font-semibold text-emerald-200 transition hover:border-emerald-300 hover:bg-emerald-400/15 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {analyzing ? "Đang trích xuất..." : "Trích xuất thông tin chi tiết"}
        </button>
      </div>

      {group.items.length > 1 && (
        <div className="mt-3">
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-[0.22em] text-slate-600">
            Các ảnh của sản phẩm
          </p>
          <div className="flex gap-2 overflow-x-auto pb-1">
            {group.items.map((item, index) => (
              <button
                key={item.file_id}
                type="button"
                onClick={() => onSelectImage(item)}
                className={`group relative h-16 w-16 shrink-0 overflow-hidden rounded-md border bg-black transition ${
                  item.file_id === selectedItem.file_id
                    ? "border-violet-300"
                    : "border-[#302f45] hover:border-violet-400/60"
                }`}
                aria-label={`Ảnh ${index + 1}`}
              >
                {item.image_url && (
                  <Image
                    src={toAbsoluteImageUrl(item.image_url)}
                    alt={`${group.display.title} ${index + 1}`}
                    width={96}
                    height={96}
                    unoptimized
                    className="h-full w-full object-cover"
                  />
                )}
                <span className="absolute bottom-0 right-0 bg-black/70 px-1 text-[10px] text-slate-300">
                  {index + 1}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}

function IconBase({
  children,
  className = "h-5 w-5",
  viewBox = "0 0 24 24",
}: {
  children: React.ReactNode;
  className?: string;
  viewBox?: string;
}) {
  return (
    <svg
      viewBox={viewBox}
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

function BrandMarkIcon({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <IconBase className={className}>
      <path d="M6.5 7.5V6.2C6.5 5.5 7 5 7.7 5H9" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M15 5H16.3C17 5 17.5 5.5 17.5 6.2V7.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M17.5 16.5V17.8C17.5 18.5 17 19 16.3 19H15" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M9 19H7.7C7 19 6.5 18.5 6.5 17.8V16.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M8.5 12C9.4 10.2 10.6 9.3 12 9.3C13.4 9.3 14.6 10.2 15.5 12C14.6 13.8 13.4 14.7 12 14.7C10.6 14.7 9.4 13.8 8.5 12Z" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
      <path d="M12 12.05V12" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </IconBase>
  );
}

function ScanLabelIcon({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <IconBase className={className}>
      <path d="M5 8V6.5C5 5.7 5.7 5 6.5 5H8" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
      <path d="M16 5H17.5C18.3 5 19 5.7 19 6.5V8" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
      <path d="M19 16V17.5C19 18.3 18.3 19 17.5 19H16" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
      <path d="M8 19H6.5C5.7 19 5 18.3 5 17.5V16" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
      <path d="M8 10H16" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
      <path d="M8 14H13.5" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
    </IconBase>
  );
}

function SearchIcon({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <IconBase className={className}>
      <path d="M10.8 17.1C14.3 17.1 17.1 14.3 17.1 10.8C17.1 7.3 14.3 4.5 10.8 4.5C7.3 4.5 4.5 7.3 4.5 10.8C4.5 14.3 7.3 17.1 10.8 17.1Z" stroke="currentColor" strokeWidth="1.9" />
      <path d="M15.4 15.4L19.5 19.5" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
    </IconBase>
  );
}

function SettingsIcon({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <IconBase className={className}>
      <path d="M12 14.9C13.6 14.9 14.9 13.6 14.9 12C14.9 10.4 13.6 9.1 12 9.1C10.4 9.1 9.1 10.4 9.1 12C9.1 13.6 10.4 14.9 12 14.9Z" stroke="currentColor" strokeWidth="1.8" />
      <path d="M12 4.5V6.2" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M12 17.8V19.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M4.5 12H6.2" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M17.8 12H19.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M6.7 6.7L7.9 7.9" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M16.1 16.1L17.3 17.3" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M17.3 6.7L16.1 7.9" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M7.9 16.1L6.7 17.3" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
    </IconBase>
  );
}

function UploadIcon({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <IconBase className={className}>
      <path d="M12 16V5.5" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
      <path d="M8.2 9.2L12 5.4L15.8 9.2" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M5 14.2V17.5C5 18.3 5.7 19 6.5 19H17.5C18.3 19 19 18.3 19 17.5V14.2" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
    </IconBase>
  );
}

function ResultCheckIcon({ className = "h-9 w-9" }: { className?: string }) {
  return (
    <IconBase className={className}>
      <path d="M20 11.3V12C20 16.4 16.4 20 12 20C7.6 20 4 16.4 4 12C4 7.6 7.6 4 12 4C13.3 4 14.6 4.3 15.7 4.9" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M8.8 11.8L11.1 14.1L19.2 6" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" />
    </IconBase>
  );
}

function AssistantIcon({ className = "h-6 w-6" }: { className?: string }) {
  return (
    <IconBase className={className}>
      <path d="M7.5 10.4C7.5 8.1 9.5 6.2 12 6.2C14.5 6.2 16.5 8.1 16.5 10.4V13.3C16.5 15.6 14.5 17.5 12 17.5C9.5 17.5 7.5 15.6 7.5 13.3V10.4Z" stroke="currentColor" strokeWidth="1.8" />
      <path d="M9.9 11.2H10" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" />
      <path d="M14 11.2H14.1" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" />
      <path d="M10.1 14C10.6 14.4 11.2 14.6 12 14.6C12.8 14.6 13.4 14.4 13.9 14" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
      <path d="M12 4V6.2" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M5.7 12.4H7.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M16.5 12.4H18.3" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
    </IconBase>
  );
}

function StepArrow() {
  return (
    <svg
      width="28"
      height="28"
      viewBox="0 0 28 28"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="absolute -left-4 top-1/2 hidden -translate-y-1/2 md:block"
      aria-hidden="true"
    >
      <path d="M4 14H23" stroke="#8B95AA" strokeWidth="2" strokeLinecap="round" />
      <path d="M16 7L23 14L16 21" stroke="#8B95AA" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function UploadCloudIcon() {
  return (
    <svg
      width="48"
      height="48"
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="drop-shadow-[0_0_16px_rgba(139,92,246,0.36)]"
      aria-hidden="true"
    >
      <path
        d="M15.5 33.5H14C9.6 33.5 6 29.9 6 25.5C6 21.4 9.1 18 13.1 17.6C14.7 12.9 19.1 9.5 24.4 9.5C30.1 9.5 34.9 13.5 36.1 18.8C39.5 19.6 42 22.6 42 26.2C42 30.2 38.7 33.5 34.7 33.5H32.5"
        stroke="#A855F7"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path d="M24 36V22" stroke="#A855F7" strokeWidth="3" strokeLinecap="round" />
      <path d="M17.5 28.5L24 22L30.5 28.5" stroke="#A855F7" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function EmptyImageIcon() {
  return (
    <svg
      width="74"
      height="74"
      viewBox="0 0 74 74"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="mb-4 drop-shadow-[0_0_18px_rgba(139,92,246,0.18)]"
      aria-hidden="true"
    >
      <rect x="15" y="17" width="44" height="36" rx="7" fill="#111827" stroke="#6D28D9" strokeOpacity="0.55" strokeWidth="2" />
      <circle cx="29" cy="29" r="4" fill="#8B5CF6" fillOpacity="0.7" />
      <path d="M20 47L31 37L39 44L45 38L55 47" stroke="#8B5CF6" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M25 60H49" stroke="#6D28D9" strokeOpacity="0.35" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

function EmptyTableIcon() {
  return (
    <svg
      width="74"
      height="74"
      viewBox="0 0 74 74"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="mb-4 drop-shadow-[0_0_18px_rgba(52,211,153,0.14)]"
      aria-hidden="true"
    >
      <rect x="18" y="13" width="38" height="48" rx="7" fill="#0F172A" stroke="#34D399" strokeOpacity="0.45" strokeWidth="2" />
      <path d="M28 27H47" stroke="#34D399" strokeOpacity="0.65" strokeWidth="3" strokeLinecap="round" />
      <path d="M28 38H47" stroke="#34D399" strokeOpacity="0.45" strokeWidth="3" strokeLinecap="round" />
      <path d="M28 49H40" stroke="#34D399" strokeOpacity="0.35" strokeWidth="3" strokeLinecap="round" />
      <path d="M17 27L20 30L26 23" stroke="#34D399" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function OcrDocumentIcon() {
  return (
    <Image
      src="/ocr-icon.svg"
      alt="OCR"
      width={118}
      height={118}
      unoptimized
      className="h-[118px] w-[118px] object-contain"
    />
  );
}

function buildExtractionRows(result: OCRResult) {
  const fields = result.fields || {};
  const details = result.field_details || {};
  const readValue = (key: string) => fields[key] || details[key]?.value || "";

  return [
    { label: "Tên sản phẩm", value: readValue("product_name") },
    { label: "Thương hiệu", value: readValue("brand") || "Không rõ" },
    { label: "Loại sản phẩm", value: readValue("product_type") || readValue("category") },
    { label: "Mô tả", value: readValue("description") || readValue("usage") },
    { label: "Thành phần", value: readValue("ingredients") },
    { label: "Công dụng", value: readValue("usage") },
    { label: "Hướng dẫn sử dụng", value: readValue("instructions") || readValue("usage") },
    { label: "Lưu ý", value: readValue("warning") || readValue("storage_conditions") },
    { label: "Mã vạch", value: readValue("barcode") },
  ];
}

function searchRecordToOCRResult(record: SearchRecord): OCRResult {
  const fieldDetails: Record<string, FieldDetail> = {};
  const simpleFields: Record<string, string | undefined> = {};

  Object.entries(record.fields || {}).forEach(([key, value]) => {
    if (value && typeof value === "object" && "value" in value) {
      const detail = value as FieldDetail;
      fieldDetails[key] = detail;
      simpleFields[key] = detail.value || undefined;
      return;
    }

    if (typeof value === "string") {
      simpleFields[key] = value;
      fieldDetails[key] = {
        value,
        source: "indexed",
        confidence: 0.5,
        need_review: true,
      };
    }
  });

  return {
    file_id: record.file_id,
    raw_text: record.raw_text || record.searchable_text || "",
    label_text: record.raw_text || record.searchable_text || "",
    bounding_boxes: record.bounding_boxes || [],
    fields: simpleFields,
    field_details: fieldDetails,
    confidence_score: record.confidence_score || 0,
    status: record.status || "indexed",
    ocr_quality: {
      status: "fair",
      source: "local-index",
    },
  };
}

function groupSearchResults(items: SearchItem[]): SearchGroup[] {
  const groups = new Map<string, SearchGroup>();

  items.forEach((item) => {
    const display = buildSearchDisplay(item);
    const key = [
      normalizeGroupKey(display.title),
      normalizeGroupKey(getSearchFieldValue(item, "brand") || item.brand || ""),
      normalizeGroupKey(getSearchFieldValue(item, "product_type")),
      normalizeGroupKey(getSearchFieldValue(item, "category")),
    ].join("|");

    const existing = groups.get(key);
    if (existing) {
      existing.items.push(item);
      if ((item.score || 0) > (existing.representative.score || 0)) {
        existing.representative = item;
      }
      return;
    }

    groups.set(key, {
      key,
      display,
      representative: item,
      items: [item],
    });
  });

  return Array.from(groups.values()).sort((a, b) => {
    const scoreDiff = (b.representative.score || 0) - (a.representative.score || 0);
    if (scoreDiff !== 0) return scoreDiff;
    return b.items.length - a.items.length;
  });
}

function normalizeGroupKey(value: string) {
  return value
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

function buildSearchDisplay(item: SearchItem) {
  const metadataTitle = getSearchFieldValue(item, "product_name") || item.product_name;
  const metadataBrand = getSearchFieldValue(item, "brand") || item.brand;
  const metadataType = getSearchFieldValue(item, "product_type");
  const metadataCategory = getSearchFieldValue(item, "category");

  if (metadataTitle || metadataBrand || metadataType || metadataCategory) {
    const brand = metadataBrand && metadataBrand !== "Không rõ" ? metadataBrand : "";
    const subtitle = [brand, metadataType].filter(Boolean).join(" · ");
    return {
      title: metadataTitle || item.product_name || "Sản phẩm",
      subtitle,
      category: metadataCategory || "",
    };
  }

  const tokens = getFilenameTokens(item.original_filename || item.product_name || item.file_id);
  const sampleNumber = tokens.find((token) => /^\d+$/.test(token));
  const nameTokens = tokens.filter((token) => !/^\d+$/.test(token));
  const title = prettifyProductTokens(nameTokens) || item.product_name || "Sản phẩm";
  const category = inferProductCategory(nameTokens);
  const subtitleParts = [
    category,
    sampleNumber ? `Mẫu ${sampleNumber}` : "",
  ].filter(Boolean);

  return {
    title,
    subtitle: subtitleParts.join(" · "),
    category: "",
  };
}

function getSearchFieldValue(item: SearchItem, key: string) {
  const value = item.fields?.[key];
  if (!value) return "";
  if (typeof value === "string") return value;
  if (typeof value === "object" && "value" in value) {
    return String(value.value || "");
  }
  return "";
}

function getFilenameTokens(value: string) {
  const stem = value.replace(/\.[^.]+$/, "");
  return stem
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d")
    .replace(/(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])/g, " ")
    .replace(/[^a-z0-9]+/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
}

function prettifyProductTokens(tokens: string[]) {
  const phrase = tokens.join(" ");
  const phraseLabels: Record<string, string> = {
    "ca phe": "Cà phê",
    "ca phe trung nguyen": "Cà phê Trung Nguyên",
    "tra atiso": "Trà atiso",
    "tra bac thai": "Trà Bắc Thái",
    "tra dai gia": "Trà Đại Gia",
    "tra gung": "Trà gừng",
    "tra gung sa": "Trà gừng sả",
    "tra linh chi": "Trà linh chi",
    "tra lipton": "Trà Lipton",
    "nuoc tra cosy": "Nước trà Cosy",
    "nuoc tra nesta": "Nước trà Nestea",
    "dau goi dau": "Dầu gội đầu",
    "sua tam": "Sữa tắm",
    "sua dac": "Sữa đặc",
    "sua dac ngoi sao": "Sữa đặc Ngôi Sao",
    "sua ong tho": "Sữa Ông Thọ",
    "kem danh rang": "Kem đánh răng",
    "nuoc suc mieng": "Nước súc miệng",
    "nuoc suc mieng ngoc chau": "Nước súc miệng Ngọc Châu",
    "nuoc hoa": "Nước hoa",
    "binh giu nhiet": "Bình giữ nhiệt",
    "coc giu nhiet": "Cốc giữ nhiệt",
    "do make up": "Đồ make up",
    "do choi": "Đồ chơi",
    "mi tom hao hao": "Mì tôm Hảo Hảo",
    "hat dieu": "Hạt điều",
    "dau an": "Dầu ăn",
  };

  if (phraseLabels[phrase]) return phraseLabels[phrase];

  const wordLabels: Record<string, string> = {
    bang: "băng",
    ve: "vệ",
    sinh: "sinh",
    bim: "bim",
    binh: "bình",
    giu: "giữ",
    nhiet: "nhiệt",
    bong: "bông",
    tay: "tẩy",
    trang: "trang",
    bot: "bột",
    khu: "khử",
    mui: "mùi",
    tu: "tủ",
    lanh: "lạnh",
    pha: "pha",
    nuoc: "nước",
    ngot: "ngọt",
    thong: "thông",
    cong: "cống",
    ca: "cà",
    phe: "phê",
    tra: "trà",
    dau: "dầu",
    goi: "gội",
    an: "ăn",
    do: "đồ",
    choi: "chơi",
    make: "make",
    up: "up",
    uong: "uống",
    dung: "dung",
    dich: "dịch",
    hat: "hạt",
    dieu: "điều",
    kem: "kem",
    danh: "đánh",
    rang: "răng",
    keo: "kẹo",
    gum: "gum",
    khan: "khăn",
    tam: "tắm",
    khay: "khay",
    mi: "mì",
    tom: "tôm",
    hao: "Hảo",
    hoa: "hoa",
    sot: "sốt",
    suc: "súc",
    mieng: "miệng",
    ngoc: "Ngọc",
    chau: "Châu",
    yen: "yến",
    phan: "phấn",
    son: "son",
    moi: "môi",
    sua: "sữa",
    dac: "đặc",
    ngoi: "Ngôi",
    sao: "Sao",
    ong: "Ông",
    tho: "Thọ",
    thuoc: "thuốc",
    diet: "diệt",
    muoi: "muỗi",
    thuc: "thực",
    pham: "phẩm",
    atiso: "atiso",
    bac: "Bắc",
    thai: "Thái",
    dai: "Đại",
    gia: "Gia",
    gung: "gừng",
    sa: "sả",
    linh: "linh",
    chi: "chi",
    cosy: "Cosy",
    lipton: "Lipton",
    nesta: "Nestea",
    trung: "Trung",
    nguyen: "Nguyên",
    xa: "xà",
    phong: "phòng",
    lifeboy: "Lifebuoy",
    xit: "xịt",
    thom: "thơm",
    co: "cơ",
    the: "thể",
    mat: "mặt",
  };

  return tokens
    .map((token) => wordLabels[token] || token)
    .join(" ")
    .replace(/^\S/, (char) => char.toUpperCase());
}

function inferProductCategory(tokens: string[]) {
  const phrase = tokens.join(" ");

  if (
    phrase.startsWith("ca phe")
    || phrase.startsWith("tra")
    || phrase.startsWith("nuoc tra")
    || phrase.startsWith("nuoc yen")
    || phrase === "do uong"
  ) {
    return "Đồ uống";
  }

  if (
    phrase.startsWith("dau goi")
    || phrase.startsWith("sua tam")
    || phrase.startsWith("kem danh rang")
    || phrase.startsWith("nuoc suc mieng")
    || phrase.startsWith("khan ve sinh")
    || phrase.startsWith("dung dich ve sinh")
    || phrase.startsWith("xa phong")
  ) {
    return "Chăm sóc cá nhân";
  }

  if (
    phrase.startsWith("son")
    || phrase.startsWith("do make up")
    || phrase.startsWith("bong tay trang")
    || phrase.startsWith("co mat")
    || phrase.startsWith("nuoc hoa")
    || phrase.startsWith("phan")
  ) {
    return "Làm đẹp";
  }

  if (
    phrase.startsWith("binh giu nhiet")
    || phrase.startsWith("coc")
    || phrase.startsWith("to dung")
    || phrase.startsWith("bang ve sinh")
  ) {
    return "Đồ gia dụng";
  }

  if (
    phrase.startsWith("bot")
    || phrase.startsWith("thuoc diet")
  ) {
    return "Nhà cửa";
  }

  if (
    phrase.startsWith("sua")
    || phrase.startsWith("mi tom")
    || phrase.startsWith("hat dieu")
    || phrase.startsWith("dau an")
    || phrase.startsWith("nuoc sot")
    || phrase.startsWith("bim")
    || phrase.startsWith("keo")
    || phrase.startsWith("do an")
  ) {
    return "Thực phẩm";
  }

  if (phrase.startsWith("do choi")) {
    return "Đồ chơi";
  }

  return "Sản phẩm";
}

function FailedFieldCard({
  fieldKey,
  value,
  detail,
}: {
  fieldKey: string;
  value?: string | null;
  detail?: FieldDetail;
}) {
  const confidence =
    typeof detail?.confidence === "number" ? `${(detail.confidence * 100).toFixed(0)}%` : "không rõ";

  return (
    <div className="rounded-md border border-rose-400/15 bg-[#11111a] p-3">
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="text-xs font-medium text-slate-400">{fieldLabels[fieldKey] || fieldKey}</p>
          <p className="mt-1 text-sm font-semibold text-rose-100">OCR đọc chưa đủ rõ</p>
        </div>
        <span className="shrink-0 rounded-full bg-rose-400/10 px-2 py-0.5 text-[10px] text-rose-200">
          OCR lỗi
        </span>
      </div>
      <div className="mt-2 flex flex-wrap gap-2 text-[11px] text-slate-600">
        <span>{detail?.source || "ocr"}</span>
        <span>·</span>
        <span>{confidence}</span>
        {detail?.warning && (
          <>
            <span>·</span>
            <span>{detail.warning}</span>
          </>
        )}
      </div>
      {value && (
        <details className="mt-2 rounded border border-[#25243a] bg-[#0b0b14]">
          <summary className="cursor-pointer px-2 py-1 text-[11px] text-slate-400">Xem OCR nghi ngờ</summary>
          <p className="max-h-28 overflow-auto whitespace-pre-wrap break-words border-t border-[#25243a] p-2 text-xs leading-5 text-slate-400">
            {value}
          </p>
        </details>
      )}
    </div>
  );
}

function PanelTitle({ children }: { children: React.ReactNode }) {
  return <h2 className="text-[11px] font-bold uppercase tracking-[0.38em] text-slate-500">{children}</h2>;
}

function hasDisplayValue(value?: string | null) {
  if (!value) return false;

  const text = String(value).trim();
  return Boolean(text);
}

function classifyFieldDisplayStatus(
  key: string,
  value?: string | null,
  detail?: FieldDetail,
): DisplayStatus {
  if (!value?.trim()) return "failed";

  const confidence = typeof detail?.confidence === "number" ? detail.confidence : 0.5;
  const longFields = new Set(["usage", "ingredients", "warning", "storage_conditions"]);
  const corrupted = looksCorruptedText(value);

  if (longFields.has(key) && (corrupted || confidence < 0.55 || detail?.warning === "ocr_text_corrupted")) {
    return "failed";
  }

  if (confidence >= 0.85 && !detail?.need_review && !corrupted) {
    return "confirmed";
  }

  return "review";
}

function looksCorruptedText(value: string) {
  const tokens = value.split(/\s+/).map((token) => token.replace(/[.,:;()]/g, "")).filter(Boolean);
  if (tokens.length < 4) return false;

  const weirdTokens = tokens.filter((token) => (
    /[{}\[\]$¢|~_=]/.test(token)
    || /[bcdfghjklmnpqrstvwxyz]{5,}/i.test(token)
    || token.length === 1
  )).length;
  const mixedTokens = tokens.filter((token) => /\d/.test(token) && /[A-Za-z]/.test(token)).length;

  return weirdTokens / tokens.length > 0.24 || mixedTokens / tokens.length > 0.18;
}
