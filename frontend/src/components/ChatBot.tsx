"use client";

import React, { useState } from "react";

interface Message {
  id: string;
  sender: "user" | "bot";
  text: string;
  timestamp: Date;
}

interface Props {
  isLoading?: boolean;
  ocrResult?: any;
}

export default function ChatBot({ isLoading }: Props) {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "1",
      sender: "bot",
      text: "Xin chào! Tôi là Gemini AI. Bạn có thể hỏi tôi về sản phẩm trong ảnh, phân tích văn bản OCR, so sánh giá hoặc hỏi bất kỳ điều gì khác.",
      timestamp: new Date(),
    },
  ]);
  const [inputMessage, setInputMessage] = useState("");

  const handleSendMessage = () => {
    if (!inputMessage.trim()) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      sender: "user",
      text: inputMessage,
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInputMessage("");

    setTimeout(() => {
      const botMessage: Message = {
        id: (Date.now() + 1).toString(),
        sender: "bot",
        text: "Cảm ơn bạn đã hỏi. Đây là phản hồi từ Gemini AI...",
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, botMessage]);
    }, 500);
  };

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-2xl border border-slate-800 bg-slate-900">
      <div className="border-b border-slate-800 bg-gradient-to-r from-blue-600 to-purple-600 p-4">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/20">
            <span className="text-lg">🤖</span>
          </div>
          <div>
            <p className="text-sm font-semibold text-white">Gemini AI Assistant</p>
            <p className="text-xs text-white/70">Sẵn sàng hỗ trợ</p>
          </div>
        </div>
      </div>

      <div className="border-b border-red-900/50 bg-red-900/20 px-4 py-3">
        <p className="text-xs text-red-300">
          <span className="font-semibold">Chưa có API Key</span> - nhập để thiết lập Gemini
        </p>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {messages.map((msg) => (
          <div key={msg.id} className={`flex ${msg.sender === "user" ? "justify-end" : "justify-start"}`}>
            <div
              className={`max-w-xs rounded-lg px-4 py-2 ${
                msg.sender === "user"
                  ? "bg-blue-600 text-white"
                  : "border border-slate-700 bg-slate-800 text-slate-300"
              }`}
            >
              <p className="text-sm">{msg.text}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="space-y-3 border-t border-slate-800 p-4">
        <div className="flex gap-2">
          {["Phân tích OCR", "Đánh giá giá", "Tìm thay thế", "So sánh"].map((btn) => (
            <button
              key={btn}
              className="rounded-full border border-slate-700 bg-slate-800/50 px-2 py-1 text-xs text-slate-400 transition hover:border-blue-500 hover:text-blue-400"
            >
              {btn}
            </button>
          ))}
        </div>

        <div className="flex gap-2">
          <input
            type="text"
            placeholder="Hỏi Gemini về sản phẩm, OCR, giá cả..."
            value={inputMessage}
            onChange={(event) => setInputMessage(event.target.value)}
            onKeyDown={(event) => event.key === "Enter" && handleSendMessage()}
            disabled={isLoading}
            className="flex-1 rounded-lg border border-slate-700 bg-slate-800/50 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-blue-500 focus:outline-none disabled:opacity-50"
          />
          <button
            onClick={handleSendMessage}
            disabled={!inputMessage.trim() || isLoading}
            className="rounded-lg bg-blue-600 px-4 py-2 text-white transition hover:bg-blue-700 disabled:opacity-50"
          >
            ↑
          </button>
        </div>
      </div>
    </div>
  );
}
