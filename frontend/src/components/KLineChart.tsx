"use client";

import {
  CandlestickSeries,
  ColorType,
  createChart,
  CrosshairMode,
  HistogramSeries,
  type MouseEventParams,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef, useState } from "react";

import { formatPrice } from "@/lib/format";
import type { KlineBar } from "@/lib/types";

interface KLineChartProps {
  bars: KlineBar[];
  height?: number;
  period?: "1d" | "1m";
}

interface Legend {
  time: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

function toChartTime(value: string): Time {
  if (value.includes(" ")) {
    const iso = value.replace(" ", "T") + "+08:00";
    const ms = Date.parse(iso);
    if (!Number.isNaN(ms)) {
      return Math.floor(ms / 1000) as UTCTimestamp;
    }
  }
  return value as Time;
}

export default function KLineChart({
  bars,
  height = 360,
  period = "1d",
}: KLineChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [legend, setLegend] = useState<Legend | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    const validBars = bars.filter((bar) =>
      [bar.open, bar.high, bar.low, bar.close].every(
        (value) => typeof value === "number" && Number.isFinite(value),
      ),
    );
    if (!container || validBars.length === 0) return;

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
      crosshair: { mode: CrosshairMode.Normal },
      timeScale: {
        borderColor: "#e2e8f0",
        timeVisible: period === "1m",
      },
    });

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: "#ef4444",
      downColor: "#22c55e",
      borderVisible: false,
      wickUpColor: "#ef4444",
      wickDownColor: "#22c55e",
    });

    candleSeries.setData(
      validBars.map((bar) => ({
        time: toChartTime(bar.date),
        open: bar.open,
        high: bar.high,
        low: bar.low,
        close: bar.close,
      })),
    );

    const volumeSeries = chart.addSeries(HistogramSeries, {
      priceFormat: { type: "volume" },
      priceScaleId: "",
    });
    volumeSeries.priceScale().applyOptions({
      scaleMargins: { top: 0.8, bottom: 0 },
    });
    volumeSeries.setData(
      validBars.map((bar) => ({
        time: toChartTime(bar.date),
        value: bar.volume ?? 0,
        color: bar.close >= bar.open ? "#ef444466" : "#22c55e66",
      })),
    );

    chart.timeScale().fitContent();

    const handleCrosshair = (param: MouseEventParams) => {
      const candle = param.seriesData.get(candleSeries) as
        | { open?: number; high?: number; low?: number; close?: number }
        | undefined;
      const volumeData = param.seriesData.get(volumeSeries) as
        | { value?: number }
        | undefined;

      if (
        !param.time ||
        !candle ||
        candle.open == null ||
        candle.high == null ||
        candle.low == null ||
        candle.close == null
      ) {
        setLegend(null);
        return;
      }

      const timeText =
        period === "1m"
          ? new Date(Number(param.time) * 1000).toLocaleString("zh-CN", {
              hour12: false,
            })
          : String(param.time);

      setLegend({
        time: timeText,
        open: candle.open,
        high: candle.high,
        low: candle.low,
        close: candle.close,
        volume: volumeData?.value ?? 0,
      });
    };

    chart.subscribeCrosshairMove(handleCrosshair);

    const observer = new ResizeObserver(() => {
      chart.applyOptions({ width: container.clientWidth });
    });
    observer.observe(container);

    return () => {
      chart.unsubscribeCrosshairMove(handleCrosshair);
      observer.disconnect();
      chart.remove();
    };
  }, [bars, height, period]);

  return (
    <div className="relative w-full" style={{ height }}>
      <div ref={containerRef} className="h-full w-full" />
      {legend ? (
        <div className="pointer-events-none absolute left-3 top-3 rounded-md border border-slate-200 bg-white/90 px-3 py-2 text-[11px] leading-5 text-slate-600 shadow-sm">
          <div className="font-medium text-slate-800">{legend.time}</div>
          <div className="mt-0.5 flex gap-2">
            <span>开 {formatPrice(legend.open)}</span>
            <span>高 {formatPrice(legend.high)}</span>
            <span>低 {formatPrice(legend.low)}</span>
            <span>收 {formatPrice(legend.close)}</span>
          </div>
          <div className="text-slate-400">
            量 {legend.volume.toLocaleString("zh-CN")}
          </div>
        </div>
      ) : null}
    </div>
  );
}
