"use client";

import {
  ColorType,
  createChart,
  LineSeries,
  LineStyle,
  type MouseEventParams,
  type Time,
} from "lightweight-charts";
import { useEffect, useRef, useState } from "react";

import type { CompareStock } from "@/lib/types";

export const COMPARE_COLORS = [
  "#2563eb",
  "#f59e0b",
  "#10b981",
  "#8b5cf6",
  "#ef4444",
  "#06b6d4",
];

interface LegendValue {
  name: string;
  color: string;
  value: number | undefined;
}

interface ComparisonChartProps {
  stocks: CompareStock[];
  height?: number;
}

export default function ComparisonChart({
  stocks,
  height = 380,
}: ComparisonChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [legend, setLegend] = useState<{
    time: string;
    values: LegendValue[];
  } | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || stocks.length === 0) return;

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
      timeScale: { borderColor: "#e2e8f0", timeVisible: false },
    });

    const seriesList = stocks.map((stock, index) => {
      const series = chart.addSeries(LineSeries, {
        color: COMPARE_COLORS[index % COMPARE_COLORS.length],
        lineWidth: 2,
        priceLineVisible: false,
      });
      series.setData(
        stock.series.map((point) => ({
          time: point.date as Time,
          value: point.value,
        })),
      );
      return series;
    });

    seriesList[0]?.createPriceLine({
      price: 100,
      color: "#cbd5e1",
      lineWidth: 1,
      lineStyle: LineStyle.Dashed,
      axisLabelVisible: false,
      title: "基准 100",
    });

    const handleCrosshair = (param: MouseEventParams) => {
      if (!param.time) {
        setLegend(null);
        return;
      }
      const values = stocks.map((stock, index) => ({
        name: stock.name,
        color: COMPARE_COLORS[index % COMPARE_COLORS.length],
        value: (
          param.seriesData.get(seriesList[index]) as
            | { value?: number }
            | undefined
        )?.value,
      }));
      if (values.every((item) => item.value === undefined)) {
        setLegend(null);
        return;
      }
      setLegend({ time: String(param.time), values });
    };

    chart.subscribeCrosshairMove(handleCrosshair);
    chart.timeScale().fitContent();

    const observer = new ResizeObserver(() => {
      chart.applyOptions({ width: container.clientWidth });
    });
    observer.observe(container);

    return () => {
      chart.unsubscribeCrosshairMove(handleCrosshair);
      observer.disconnect();
      chart.remove();
    };
  }, [stocks, height]);

  return (
    <div className="relative w-full" style={{ height }}>
      <div ref={containerRef} className="h-full w-full" />
      {legend ? (
        <div className="pointer-events-none absolute left-3 top-3 rounded-xl border border-slate-200 bg-white/90 px-3 py-2 text-[11px] shadow-sm backdrop-blur">
          <div className="font-medium text-slate-700">{legend.time}</div>
          <div className="mt-1 space-y-0.5">
            {legend.values.map((item) => (
              <div key={item.name} className="flex items-center gap-2">
                <span
                  className="h-1.5 w-1.5 rounded-full"
                  style={{ backgroundColor: item.color }}
                />
                <span className="text-slate-500">{item.name}</span>
                <span className="tabular-nums text-slate-700">
                  {item.value === undefined ? "—" : item.value.toFixed(2)}
                </span>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}
