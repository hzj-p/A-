"use client";

import { Activity, BarChart3, TrendingUp } from "lucide-react";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import StockTable from "@/components/StockTable";
import { apiGet } from "@/lib/api";
import { formatMoney, formatPct, pctColor } from "@/lib/format";
import type { MarketOverview, RankingResponse } from "@/lib/types";

const METRICS = [
  { key: "pct_chg", label: "涨幅" },
  { key: "amount", label: "成交额" },
  { key: "turnover_rate", label: "换手率" },
  { key: "total_mv", label: "总市值" },
];

export default function MarketPage() {
  const [overview, setOverview] = useState<MarketOverview | null>(null);
  const [ranking, setRanking] = useState<RankingResponse | null>(null);
  const [metric, setMetric] = useState("pct_chg");
  const [mode, setMode] = useState<"eod" | "intraday">("eod");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiGet<MarketOverview>("/api/market/overview")
      .then(setOverview)
      .catch((err) => setError(err instanceof Error ? err.message : "市场概览加载失败"));
  }, []);

  useEffect(() => {
    apiGet<RankingResponse>(
      `/api/market/rankings?metric=${metric}&mode=${mode}&limit=20`,
    )
      .then((data) => {
        setRanking(data);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "榜单加载失败"));
  }, [metric, mode]);

  const breadth = overview?.breadth;
  const total = breadth?.total ?? 0;
  const advancePercent = total ? (breadth!.advances / total) * 100 : 0;
  const declinePercent = total ? (breadth!.declines / total) * 100 : 0;

  return (
    <AppShell>
      <div className="mx-auto max-w-6xl space-y-6">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div className="flex items-start gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-500 to-indigo-600 text-white shadow-lg shadow-indigo-600/20">
              <BarChart3 size={20} />
            </span>
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
                市场概览
              </h1>
              <p className="mt-1 text-sm text-slate-500">
                指数、涨跌家数与榜单，可切换日终 / 盘中口径。
              </p>
            </div>
          </div>
          {overview ? (
            <span className="rounded-full border border-slate-200 bg-white/80 px-3 py-1.5 text-xs text-slate-500 shadow-sm">
              数据日 {overview.trade_date}
            </span>
          ) : null}
        </header>

        {error ? (
          <div className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">
            {error}
          </div>
        ) : null}

        <section className="grid gap-4 sm:grid-cols-3">
          {overview?.indices.map((index, idx) => {
            const positive = index.pct_chg >= 0;
            const Icon = idx === 0 ? BarChart3 : idx === 1 ? Activity : TrendingUp;
            return (
              <div
                key={index.code}
                className="group relative overflow-hidden rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur transition hover:shadow-lg hover:shadow-slate-900/5"
              >
                <div
                  className={`absolute inset-x-0 top-0 h-1 ${
                    positive
                      ? "bg-gradient-to-r from-red-400 to-rose-500"
                      : "bg-gradient-to-r from-emerald-400 to-green-500"
                  }`}
                />
                <div className="flex items-center justify-between">
                  <span className="text-sm text-slate-500">{index.name}</span>
                  <span
                    className={`flex h-8 w-8 items-center justify-center rounded-xl ${
                      positive
                        ? "bg-red-50 text-red-500"
                        : "bg-emerald-50 text-emerald-600"
                    }`}
                  >
                    <Icon size={15} />
                  </span>
                </div>
                <div className="mt-3 text-3xl font-semibold tabular-nums tracking-tight text-slate-900">
                  {index.price.toFixed(2)}
                </div>
                <div className="mt-1 flex items-center justify-between">
                  <span className={`text-sm font-medium tabular-nums ${pctColor(index.pct_chg)}`}>
                    {formatPct(index.pct_chg)}
                  </span>
                  <span className="text-xs text-slate-400">
                    成交 {formatMoney(index.amount)}
                  </span>
                </div>
              </div>
            );
          })}
        </section>

        {breadth ? (
          <section className="rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-medium text-slate-800">
                <Activity size={15} className="text-slate-400" />
                涨跌家数
              </div>
              <span className="text-xs text-slate-400">共 {breadth.total} 只</span>
            </div>
            <div className="mt-4 flex items-center gap-4 text-sm">
              <span className="font-medium text-red-600">上涨 {breadth.advances}</span>
              <span className="font-medium text-emerald-600">下跌 {breadth.declines}</span>
              <span className="text-slate-500">平盘 {breadth.flats}</span>
            </div>
            <div className="mt-3 flex h-2 overflow-hidden rounded-full bg-slate-100">
              <div
                className="bg-gradient-to-r from-red-400 to-rose-500"
                style={{ width: `${advancePercent}%` }}
              />
              <div
                className="bg-gradient-to-r from-emerald-400 to-green-500"
                style={{ width: `${declinePercent}%` }}
              />
            </div>
          </section>
        ) : null}

        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-1 rounded-2xl border border-slate-200/80 bg-white/80 p-1 shadow-sm backdrop-blur">
              {METRICS.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => setMetric(item.key)}
                  className={`rounded-xl px-3.5 py-1.5 text-sm transition ${
                    metric === item.key
                      ? "bg-gradient-to-r from-slate-900 to-slate-800 text-white shadow-sm"
                      : "text-slate-500 hover:bg-slate-50 hover:text-slate-800"
                  }`}
                >
                  {item.label}榜
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2 text-xs">
              <div className="flex rounded-full border border-slate-200 bg-white/80 p-0.5 shadow-sm">
                <button
                  type="button"
                  onClick={() => setMode("eod")}
                  className={`rounded-full px-3 py-1 transition ${
                    mode === "eod"
                      ? "bg-slate-900 text-white"
                      : "text-slate-500 hover:text-slate-800"
                  }`}
                >
                  日终
                </button>
                <button
                  type="button"
                  onClick={() => setMode("intraday")}
                  className={`rounded-full px-3 py-1 transition ${
                    mode === "intraday"
                      ? "bg-slate-900 text-white"
                      : "text-slate-500 hover:text-slate-800"
                  }`}
                >
                  盘中
                </button>
              </div>
              {ranking ? (
                <span className="rounded-full border border-emerald-200/70 bg-emerald-50 px-2.5 py-1 text-emerald-700">
                  {ranking.quote_level === "minute" ? "分钟" : "日终"} · {ranking.source}
                </span>
              ) : null}
            </div>
          </div>

          {ranking ? (
            <>
              <div className="text-xs text-slate-400">
                数据时间 {ranking.price_time} · 共 {ranking.total} 只
                {ranking.warnings.length > 0 ? ` · ${ranking.warnings.join("；")}` : ""}
              </div>
              <StockTable rows={ranking.rows} />
            </>
          ) : (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white/80 p-10 text-center text-sm text-slate-400">
              榜单加载中…
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
}
