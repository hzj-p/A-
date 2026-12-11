"use client";

import { Layers, TrendingUp } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import { apiGet } from "@/lib/api";
import { formatMoney, formatPct, pctColor } from "@/lib/format";
import type { SectorResponse } from "@/lib/types";

export default function SectorsPage() {
  const [data, setData] = useState<SectorResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiGet<SectorResponse>("/api/market/sectors")
      .then(setData)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "板块数据加载失败"),
      );
  }, []);

  return (
    <AppShell>
      <div className="mx-auto max-w-6xl space-y-6">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div className="flex items-start gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-500 to-teal-600 text-white shadow-lg shadow-emerald-600/20">
              <Layers size={20} />
            </span>
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
                市场板块
              </h1>
              <p className="mt-1 text-sm text-slate-500">
                主板、创业板、科创板等板块的涨跌分布与领涨股。
              </p>
            </div>
          </div>
          {data ? (
            <span className="rounded-full border border-slate-200 bg-white/80 px-3 py-1.5 text-xs text-slate-500 shadow-sm">
              数据日 {data.trade_date}
            </span>
          ) : null}
        </header>

        {error ? (
          <div className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">
            {error}
          </div>
        ) : null}

        <div className="grid gap-4 lg:grid-cols-2">
          {data?.items.map((sector) => {
            const total = Math.max(1, sector.count);
            const up = (sector.advances / total) * 100;
            const down = (sector.declines / total) * 100;
            return (
              <section
                key={sector.board}
                className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-semibold text-slate-900">
                      {sector.board}
                    </h2>
                    <p className="mt-1 text-xs text-slate-400">
                      {sector.count} 只 · 成交额 {formatMoney(sector.amount)}
                    </p>
                  </div>
                  <div className="text-right">
                    <div
                      className={`text-2xl font-semibold tabular-nums ${pctColor(
                        sector.avg_pct_chg,
                      )}`}
                    >
                      {formatPct(sector.avg_pct_chg)}
                    </div>
                    <div className="mt-0.5 text-[10px] text-slate-400">
                      平均涨跌幅
                    </div>
                  </div>
                </div>

                <div className="mt-4 flex items-center gap-3 text-xs">
                  <span className="text-red-600">涨 {sector.advances}</span>
                  <span className="text-emerald-600">
                    跌 {sector.declines}
                  </span>
                  <span className="text-slate-400">平 {sector.flats}</span>
                </div>
                <div className="mt-2 flex h-2 overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="bg-gradient-to-r from-red-400 to-rose-500"
                    style={{ width: `${up}%` }}
                  />
                  <div
                    className="bg-gradient-to-r from-emerald-400 to-green-500"
                    style={{ width: `${down}%` }}
                  />
                </div>

                <div className="mt-4 space-y-1.5">
                  {sector.top.map((item, index) => (
                    <Link
                      key={item.symbol}
                      href={`/stocks/${item.symbol}`}
                      className="flex items-center justify-between rounded-xl px-2 py-1.5 text-sm transition hover:bg-blue-50/50"
                    >
                      <div className="flex min-w-0 items-center gap-2">
                        <span className="w-4 text-xs text-slate-300">
                          {index + 1}
                        </span>
                        <span className="truncate font-medium text-slate-800">
                          {item.name}
                        </span>
                        <span className="font-mono text-[10px] text-slate-400">
                          {item.symbol}
                        </span>
                      </div>
                      <span
                        className={`shrink-0 text-sm tabular-nums ${pctColor(
                          item.pct_chg,
                        )}`}
                      >
                        {formatPct(item.pct_chg)}
                      </span>
                    </Link>
                  ))}
                </div>

                <div className="mt-3 flex items-center justify-end text-[10px] text-slate-400">
                  <TrendingUp size={12} className="mr-1" />
                  按涨跌幅取前 5
                </div>
              </section>
            );
          })}
        </div>

        {!data && !error ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white/80 p-10 text-center text-sm text-slate-400">
            板块数据加载中…
          </div>
        ) : null}
      </div>
    </AppShell>
  );
}
