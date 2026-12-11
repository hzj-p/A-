"use client";

import {
  Activity,
  ArrowLeft,
  BarChart3,
  FileText,
  Percent,
  TrendingUp,
  Wallet,
} from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import KLineChart from "@/components/KLineChart";
import { apiGet } from "@/lib/api";
import { formatPct, formatPrice, pctColor } from "@/lib/format";
import type {
  Announcement,
  FinancialSummary,
  KlineResponse,
  StockRow,
} from "@/lib/types";

interface StockDetail extends StockRow {
  trade_date: string;
}

export default function StockDetailClient() {
  const params = useParams<{ symbol: string }>();
  const symbol = decodeURIComponent(String(params.symbol));
  const [stock, setStock] = useState<StockDetail | null>(null);
  const [kline, setKline] = useState<KlineResponse | null>(null);
  const [financials, setFinancials] = useState<FinancialSummary | null>(null);
  const [announcements, setAnnouncements] = useState<Announcement[]>([]);
  const [adjust, setAdjust] = useState<"none" | "qfq" | "hfq">("none");
  const [period, setPeriod] = useState<"1d" | "1m">("1d");
  const [tick, setTick] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const [detail, finances, news] = await Promise.all([
          apiGet<StockDetail>(`/api/stocks/${encodeURIComponent(symbol)}`),
          apiGet<FinancialSummary>(`/api/stocks/${encodeURIComponent(symbol)}/financials`),
          apiGet<{ items: Announcement[] }>(
            `/api/stocks/${encodeURIComponent(symbol)}/announcements`,
          ),
        ]);
        if (cancelled) return;
        setStock(detail);
        setFinancials(finances);
        setAnnouncements(news.items);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "个股加载失败");
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [symbol]);

  useEffect(() => {
    let cancelled = false;
    const query =
      period === "1m"
        ? `period=1m&limit=600&refresh=1`
        : `adjust=${adjust}&limit=120`;
    apiGet<KlineResponse>(
      `/api/stocks/${encodeURIComponent(symbol)}/kline?${query}`,
    )
      .then((data) => {
        if (!cancelled) {
          setKline(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setKline(null);
          setError(err instanceof Error ? err.message : "K 线加载失败");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [symbol, adjust, period, tick]);

  useEffect(() => {
    if (period !== "1m") return;
    const timer = window.setInterval(() => {
      setTick((value) => value + 1);
    }, 60_000);
    return () => window.clearInterval(timer);
  }, [period]);

  return (
    <AppShell>
      <div className="mx-auto max-w-5xl space-y-5">
        <div className="flex items-center justify-between">
          <Link
            href="/screener"
            className="inline-flex items-center gap-1.5 text-sm text-slate-400 transition hover:text-slate-700"
          >
            <ArrowLeft size={14} />
            返回选股
          </Link>
          <span className="rounded-full border border-slate-200 bg-white/70 px-3 py-1 text-xs text-slate-500">
            数据以页面来源为准
          </span>
        </div>

        {error ? (
          <div className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">
            {error}
          </div>
        ) : null}

        {stock ? (
          <>
            <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-slate-900 via-slate-900 to-blue-950 p-6 text-white shadow-xl shadow-slate-900/15">
              <div className="pointer-events-none absolute -right-16 -top-24 h-64 w-64 rounded-full bg-blue-500/20 blur-3xl" />
              <div className="pointer-events-none absolute -bottom-24 -left-10 h-56 w-56 rounded-full bg-indigo-500/20 blur-3xl" />
              <div className="relative flex flex-wrap items-end justify-between gap-5">
                <div>
                  <div className="font-mono text-xs text-slate-400">{stock.symbol}</div>
                  <h1 className="mt-1 text-3xl font-semibold tracking-tight">
                    {stock.name}
                  </h1>
                  <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-400">
                    <span className="rounded-full bg-white/10 px-2.5 py-1">
                      {stock.market} · {stock.board}
                    </span>
                    {stock.is_st ? (
                      <span className="rounded-full bg-amber-400/15 px-2.5 py-1 text-amber-300">
                        ST
                      </span>
                    ) : null}
                    <span>数据日 {stock.trade_date}</span>
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-4xl font-semibold tabular-nums tracking-tight">
                    {formatPrice(stock.latest_price)}
                  </div>
                  <div className={`mt-1 text-sm font-medium tabular-nums ${pctColor(stock.pct_chg)}`}>
                    {formatPct(stock.pct_chg)}
                  </div>
                  <div className="mt-2 text-xs text-slate-400">
                    {stock.quote_level === "minute" ? "分钟" : "日终"} ·{" "}
                    {stock.price_time ?? "—"}
                  </div>
                </div>
              </div>
            </section>

            <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                  <BarChart3 size={17} className="text-blue-600" />
                  K 线
                </h2>
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <div className="flex rounded-xl bg-slate-100 p-1">
                    {(["1d", "1m"] as const).map((item) => (
                      <button
                        key={item}
                        type="button"
                        onClick={() => setPeriod(item)}
                        className={`rounded-lg px-3 py-1.5 ${
                          period === item
                            ? "bg-white text-slate-900 shadow-sm"
                            : "text-slate-500"
                        }`}
                      >
                        {item === "1d" ? "日 K" : "分钟 K"}
                      </button>
                    ))}
                  </div>

                  {period === "1d" ? (
                    <div className="flex rounded-xl bg-slate-100 p-1">
                      {(["none", "qfq", "hfq"] as const).map((item) => (
                        <button
                          key={item}
                          type="button"
                          onClick={() => setAdjust(item)}
                          className={`rounded-lg px-3 py-1.5 ${
                            adjust === item
                              ? "bg-white text-slate-900 shadow-sm"
                              : "text-slate-500"
                          }`}
                        >
                          {item === "none" ? "不复权" : item === "qfq" ? "前复权" : "后复权"}
                        </button>
                      ))}
                    </div>
                  ) : null}

                  <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-slate-500">
                    {period === "1m" ? "分钟 K" : "日 K"} · {kline?.bars.length ?? 0} 根 ·{" "}
                    {kline?.source ?? "—"}
                  </span>
                </div>
              </div>
              <div className="mt-3">
                {kline?.bars.length ? (
                  <KLineChart bars={kline.bars} height={360} period={period} />
                ) : (
                  <div className="flex h-80 items-center justify-center text-sm text-slate-400">
                    K 线加载中…
                  </div>
                )}
              </div>
            </section>

            <section className="grid gap-3 sm:grid-cols-4">
              {[
                { label: "ROE", value: financials?.roe, unit: "%", icon: Percent, tone: "text-blue-600 bg-blue-50" },
                { label: "营收同比", value: financials?.revenue_yoy, unit: "%", icon: TrendingUp, tone: "text-emerald-600 bg-emerald-50" },
                { label: "归母净利润同比", value: financials?.net_profit_yoy, unit: "%", icon: Activity, tone: "text-violet-600 bg-violet-50" },
                { label: "PE TTM", value: financials?.pe_ttm, unit: "倍", icon: Wallet, tone: "text-amber-600 bg-amber-50" },
              ].map((item) => {
                const Icon = item.icon;
                return (
                  <div
                    key={item.label}
                    className="rounded-2xl border border-slate-200/80 bg-white/90 p-4 shadow-sm backdrop-blur"
                  >
                    <div className="flex items-center justify-between">
                      <div className="text-xs text-slate-400">{item.label}</div>
                      <span className={`flex h-8 w-8 items-center justify-center rounded-xl ${item.tone}`}>
                        <Icon size={15} />
                      </span>
                    </div>
                    <div className="mt-2 text-xl font-semibold tabular-nums text-slate-900">
                      {item.value === null || item.value === undefined
                        ? "—"
                        : `${item.value.toFixed(2)}${item.unit}`}
                    </div>
                  </div>
                );
              })}
            </section>

            <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                  <FileText size={16} className="text-slate-400" />
                  近期公告
                </h2>
                <span className="text-xs text-slate-400">
                  报告期 {financials?.report_period ?? "—"}
                </span>
              </div>
              <div className="mt-3 divide-y divide-slate-100">
                {announcements.length === 0 ? (
                  <p className="py-6 text-sm text-slate-400">暂无公告</p>
                ) : (
                  announcements.map((item) => (
                    <a
                      key={item.id}
                      href={item.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="block rounded-xl px-2 py-3 transition hover:bg-blue-50/40"
                    >
                      <div className="text-sm text-slate-800">{item.title}</div>
                      <div className="mt-1 text-xs text-slate-400">
                        {item.announce_time} · {item.source} · 原文链接
                      </div>
                    </a>
                  ))
                )}
              </div>
            </section>
          </>
        ) : null}
      </div>
    </AppShell>
  );
}
