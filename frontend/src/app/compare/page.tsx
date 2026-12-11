"use client";

import { ArrowLeftRight, TrendingUp } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import ComparisonChart, {
  COMPARE_COLORS,
} from "@/components/ComparisonChart";
import { apiGet } from "@/lib/api";
import { formatMoney, formatPct, pctColor } from "@/lib/format";
import type { CompareResponse } from "@/lib/types";

const DEFAULT_SYMBOLS = "600519.SH,000001.SZ,300750.SZ";

export default function ComparePage() {
  const [symbols, setSymbols] = useState(DEFAULT_SYMBOLS);
  const [adjust, setAdjust] = useState<"none" | "qfq" | "hfq">("qfq");
  const [data, setData] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  function load() {
    setLoading(true);
    setError(null);
    const query = new URLSearchParams({
      symbols,
      days: "120",
      adjust,
    });
    apiGet<CompareResponse>(`/api/stocks/compare?${query.toString()}`)
      .then((result) => setData(result))
      .catch((err) =>
        setError(err instanceof Error ? err.message : "对比加载失败"),
      )
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    let active = true;
    const query = new URLSearchParams({
      symbols: DEFAULT_SYMBOLS,
      days: "120",
      adjust: "qfq",
    });
    apiGet<CompareResponse>(`/api/stocks/compare?${query.toString()}`)
      .then((result) => {
        if (active) setData(result);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "对比加载失败");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <AppShell>
      <div className="mx-auto max-w-6xl space-y-6">
        <header className="flex items-start gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-lg shadow-indigo-600/20">
            <ArrowLeftRight size={20} />
          </span>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              跨股比较
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              2–6 只股票，按同一基准日归一化为 100，比较区间走势和关键指标。
            </p>
          </div>
        </header>

        <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
          <form
            onSubmit={(event) => {
              event.preventDefault();
              load();
            }}
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[2fr_1fr_auto] lg:items-end"
          >
            <label className="block">
              <span className="text-xs font-medium text-slate-500">
                证券代码（逗号分隔，2–6 只）
              </span>
              <input
                value={symbols}
                onChange={(event) => setSymbols(event.target.value)}
                placeholder="600519.SH,000001.SZ,300750.SZ"
                className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-500">复权</span>
              <select
                value={adjust}
                onChange={(event) =>
                  setAdjust(event.target.value as "none" | "qfq" | "hfq")
                }
                className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400"
              >
                <option value="qfq">前复权</option>
                <option value="hfq">后复权</option>
                <option value="none">不复权</option>
              </select>
            </label>

            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-5 py-2.5 text-sm font-medium text-white shadow-lg shadow-blue-600/20 transition hover:brightness-105 disabled:opacity-50"
            >
              <TrendingUp size={15} />
              {loading ? "加载中…" : "开始对比"}
            </button>
          </form>
        </section>

        {error ? (
          <div className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">
            {error}
          </div>
        ) : null}

        {data ? (
          <>
            <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-sm font-semibold text-slate-800">
                  区间走势（基准 100）
                </h2>
                <span className="text-xs text-slate-400">
                  {data.trade_date} · {data.days} 个交易日 ·{" "}
                  {data.adjust === "none"
                    ? "不复权"
                    : data.adjust === "qfq"
                      ? "前复权"
                      : "后复权"}
                </span>
              </div>
              <div className="mt-3">
                <ComparisonChart stocks={data.stocks} height={400} />
              </div>
              {data.missing.length > 0 ? (
                <p className="mt-2 text-xs text-amber-600">
                  以下证券历史不足，未纳入对比：{data.missing.join("、")}
                </p>
              ) : null}
            </section>

            <section className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/90 shadow-sm backdrop-blur">
              <table className="min-w-full text-sm">
                <thead className="bg-slate-50/80 text-left text-[11px] tracking-wide text-slate-500">
                  <tr>
                    <th className="px-4 py-3 font-medium">股票</th>
                    <th className="px-4 py-3 text-right font-medium">最新价</th>
                    <th className="px-4 py-3 text-right font-medium">涨跌幅</th>
                    <th className="px-4 py-3 text-right font-medium">PE TTM</th>
                    <th className="px-4 py-3 text-right font-medium">PB</th>
                    <th className="px-4 py-3 text-right font-medium">ROE</th>
                    <th className="px-4 py-3 text-right font-medium">营收同比</th>
                    <th className="px-4 py-3 text-right font-medium">净利同比</th>
                    <th className="px-4 py-3 text-right font-medium">总市值</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.stocks.map((stock, index) => (
                    <tr key={stock.symbol} className="hover:bg-blue-50/40">
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <span
                            className="h-2 w-2 rounded-full"
                            style={{
                              backgroundColor:
                                COMPARE_COLORS[
                                  index % COMPARE_COLORS.length
                                ],
                            }}
                          />
                          <Link
                            href={`/stocks/${stock.symbol}`}
                            className="font-medium text-slate-900 hover:text-blue-600"
                          >
                            {stock.name}
                          </Link>
                          <span className="font-mono text-[10px] text-slate-400">
                            {stock.symbol}
                          </span>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">
                        {stock.latest_price == null
                          ? "—"
                          : stock.latest_price.toFixed(2)}
                      </td>
                      <td
                        className={`px-4 py-3 text-right tabular-nums ${pctColor(stock.pct_chg)}`}
                      >
                        {formatPct(stock.pct_chg)}
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">
                        {stock.pe_ttm == null ? "—" : stock.pe_ttm.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">
                        {stock.pb == null ? "—" : stock.pb.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">
                        {stock.roe == null ? "—" : `${stock.roe.toFixed(2)}%`}
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">
                        {stock.revenue_yoy == null
                          ? "—"
                          : `${stock.revenue_yoy.toFixed(2)}%`}
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">
                        {stock.net_profit_yoy == null
                          ? "—"
                          : `${stock.net_profit_yoy.toFixed(2)}%`}
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">
                        {formatMoney(stock.total_mv)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </>
        ) : loading ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white/80 p-10 text-center text-sm text-slate-400">
            对比数据加载中…
          </div>
        ) : null}
      </div>
    </AppShell>
  );
}
