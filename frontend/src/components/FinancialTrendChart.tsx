"use client";

import {
  ColorType,
  createChart,
  LineSeries,
  type Time,
} from "lightweight-charts";
import { useEffect, useRef } from "react";

import type { FinancialHistory } from "@/lib/types";

export default function FinancialTrendChart({
  data,
  height = 260,
}: {
  data: FinancialHistory;
  height?: number;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    const rows = data.rows.filter(
      (row) => row.revenue != null || row.net_profit != null,
    );
    if (!container || rows.length === 0) return;

    const chart = createChart(container, {
      width: container.clientWidth,
      height,
      layout: {
        background: { type: ColorType.Solid, color: "#ffffff" },
        textColor: "#64748b",
      },
      grid: {
        vertLines: { color: "#f1f5f9" },
        horzLines: { color: "#f1f5f9" },
      },
      rightPriceScale: { borderColor: "#e2e8f0" },
      timeScale: { borderColor: "#e2e8f0" },
    });

    const revenue = chart.addSeries(LineSeries, {
      color: "#2563eb",
      lineWidth: 2,
      priceFormat: {
        type: "custom",
        formatter: (value: number) => `${value.toFixed(1)}亿`,
      },
    });
    const profit = chart.addSeries(LineSeries, {
      color: "#e11d48",
      lineWidth: 2,
      priceFormat: {
        type: "custom",
        formatter: (value: number) => `${value.toFixed(1)}亿`,
      },
    });

    revenue.setData(
      rows
        .filter((row) => row.revenue != null)
        .map((row) => ({
          time: row.report_period as Time,
          value: (row.revenue as number) / 100_000_000,
        })),
    );
    profit.setData(
      rows
        .filter((row) => row.net_profit != null)
        .map((row) => ({
          time: row.report_period as Time,
          value: (row.net_profit as number) / 100_000_000,
        })),
    );
    chart.timeScale().fitContent();

    const observer = new ResizeObserver(() => {
      chart.applyOptions({ width: container.clientWidth });
    });
    observer.observe(container);

    return () => {
      observer.disconnect();
      chart.remove();
    };
  }, [data, height]);

  return (
    <div>
      <div className="mb-2 flex gap-4 text-xs text-slate-500">
        <span className="inline-flex items-center gap-1">
          <span className="h-2 w-2 rounded-full bg-blue-600" />
          营业收入（亿元）
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2 w-2 rounded-full bg-rose-600" />
          归母净利润（亿元）
        </span>
      </div>
      <div ref={containerRef} />
    </div>
  );
}
