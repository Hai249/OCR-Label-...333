"use client";

import React, { useEffect, useRef, useState } from "react";
import type { BoundingBox } from "../services/ocrApi";

interface Props {
  imageSrc: string;
  boxes: BoundingBox[];
}

export default function ImageBoundingBoxViewer({ imageSrc, boxes }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [selected, setSelected] = useState<BoundingBox | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const img = new Image();
    img.src = imageSrc;
    img.onload = () => {
      canvas.width = img.width;
      canvas.height = img.height;
      ctx.drawImage(img, 0, 0);
      boxes.forEach((box) => {
        ctx.strokeStyle = `rgba(59,130,246,${box.conf / 100})`;
        ctx.lineWidth = 2;
        ctx.strokeRect(box.x, box.y, box.w, box.h);
      });
    };
  }, [imageSrc, boxes]);

  const handleClick = (event: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const rect = canvas.getBoundingClientRect();
    const mx = (event.clientX - rect.left) * (canvas.width / rect.width);
    const my = (event.clientY - rect.top) * (canvas.height / rect.height);
    setSelected(boxes.find((box) => mx >= box.x && mx <= box.x + box.w && my >= box.y && my <= box.y + box.h) ?? null);
  };

  return (
    <div className="space-y-2">
      <canvas
        ref={canvasRef}
        onClick={handleClick}
        className="max-w-full cursor-crosshair rounded-lg shadow"
        style={{ maxHeight: 480, width: "100%", objectFit: "contain" }}
      />
      {selected && (
        <div className="rounded bg-gray-100 p-2 text-sm">
          <b>&quot;{selected.text}&quot;</b> - conf: {selected.conf.toFixed(1)}%
        </div>
      )}
    </div>
  );
}
