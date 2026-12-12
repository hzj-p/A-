"use client";

import {
  ArrowUpRight,
  FileText,
  LayoutDashboard,
  Star,
  TrendingUp,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import StockTable from "@/components/StockTable";
import { apiGet, ApiError } from "@/lib/api";
import { formatMoney, formatPct, formatTime, pctColor } from "@/lib/format";
import type {
  CapitalOverview,
  IndustryResponse,
  MarketOverview,
  RankingResponse,
} from "@/lib/types";

interface DashboardAnnouncement {
  id: string;
  symbol: string;
  name: string;
  title: string;
  announce_time: string;
  source_url: string;
}

interface WatchItem {
  symbol: string;
  name: string;
  latest_price: number | null;
  pct_chg: number | null;
}

export default function DashboardPage() {
  const [overview, setOverview] = useState<MarketOverview | null>(null);
  const [ranking, setRanking] = useState<RankingResponse | null>(null);
  const [industries, setIndustries] = useState<IndustryResponse | null>(null);
  const [capital, setCapital] = useState<CapitalOverview | null>(null);
  const [announcements, setAnnouncements] = useState<DashboardAnnouncement[]>(
    [],
  );
  const [watchItems, setWatchItems] = useState<WatchItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null);

  useEffect(() => {
    let active = true;
    let inFlight = false;

    async function load() {
      if (inFlight) return;
      inFlight = true;
      try {
        const [market, rank, anns, industryData] = await Promise.all([
          apiGet<MarketOverview>("/api/market/overview"),
          apiGet<RankingResponse>("/api/market/rankings?limit=8"),
          apiGet<{ items: DashboardAnnouncement[] }>(
            "/api/announcements/search?page_size=5",
          ),
          apiGet<IndustryResponse>("/api/market/industries"),
        ]);
        if (!active) return;
        setOverview(market);
        setRanking(rank);
        setAnnouncements(anns.items);
        setIndustries(industryData);
        setError(null);
        setUpdatedAt(new Date());
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "看板数据加载失败");
        }
      } finally {
        inFlight = false;
      }
    }

    async function loadAuxiliary() {
      const [capitalData, watchData] = await Promise.allSettled([
        apiGet<CapitalOverview>("/api/market/capital"),
        apiGet<{ items: Array<{ items: WatchItem[] }> }>(
          "/api/watchlists",
        ),
      ]);
      if (!active) return;
      if (capitalData.status === "fulfilled") {
        setCapital(capitalData.value);
      } else {
        setCapital(null);
      }
      if (watchData.status === "fulfilled") {
        setWatchItems(watchData.value.items[0]?.items ?? []);
      } else if (
        !(
          watchData.reason instanceof ApiError &&
          watchData.reason.status === 401
        )
      ) {
        setWatchItems([]);
      }
    }

    void load();
    void loadAuxiliary();
    const timer = window.setInterval(() => {
      void load();
      void loadAuxiliary();
    }, 60_000);

    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const breadth = overview?.breadth;
  const total = breadth?.total ?? 0;
  const up = total ? ((breadth!.advances / total) * 100) : 0;
  const down = total ? ((breadth!.declines / total) * 100) : 0;

  return (
    <AppShell>
      <div className="mx-auto max-w-6xl space-y-6">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div className="flex items-start gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-slate-800 to-slate-950 text-white shadow-lg shadow-slate-900/20">
              <LayoutDashboard size={20} />
            </span>
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
                看板
              </h1>
              <p className="mt-1 text-sm text-slate-500">
                指数、涨跌分布、今日领涨和最新公告集中查看。
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] text-slate-400">
              每 60 秒自动刷新
              {updatedAt
                ? ` · 更新于 ${updatedAt.toLocaleTimeString("zh-CN", {
                    hour12: false,
                  })}`
                : ""}
            </span>
            {overview ? (
              <span className="rounded-full border border-slate-200 bg-white/80 px-3 py-1.5 text-xs text-slate-500 shadow-sm">
                数据日 {overview.trade_date}
              </span>
            ) : null}
          </div>
        </header>

        {error ? (
          <div className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">
            {error}
          </div>
        ) : null}

        <section className="grid gap-4 sm:grid-cols-3">
          {overview?.indices.map((index) => (
            <div
              key={index.code}
              className="relative overflow-hidden rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur"
            >
              <div
                className={`absolute inset-x-0 top-0 h-1 ${
                  index.pct_chg >= 0
                    ? "bg-gradient-to-r from-red-400 to-rose-500"
                    : "bg-gradient-to-r from-emerald-400 to-green-500"
                }`}
              />
              <div className="text-sm text-slate-500">{index.name}</div>
              <div className="mt-2 text-2xl font-semibold tabular-nums text-slate-900">
                {index.price.toFixed(2)}
              </div>
              <div className="mt-1 flex items-center justify-between">
                <span className={`text-sm tabular-nums ${pctColor(index.pct_chg)}`}>
                  {formatPct(index.pct_chg)}
                </span>
                <span className="text-xs text-slate-400">
                  成交 {formatMoney(index.amount)}
                </span>
              </div>
            </div>
          ))}
        </section>

        {breadth ? (
          <section className="rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <span className="font-medium text-slate-800">全市场涨跌</span>
              <span className="text-xs text-slate-400">共 {breadth.total} 只</span>
            </div>
            <div className="mt-3 flex flex-wrap gap-4 text-sm">
              <span className="text-red-600">上涨 {breadth.advances}</span>
              <span className="text-emerald-600">下跌 {breadth.declines}</span>
              <span className="text-slate-500">平盘 {breadth.flats}</span>
            </div>
            <div className="mt-3 flex h-2 overflow-hidden rounded-full bg-slate-100">
              <div
                className="bg-gradient-to-r from-red-400 to-rose-500"
                style={{ width: `${up}%` }}
              />
              <div
                className="bg-gradient-to-r from-emerald-400 to-green-500"
                style={{ width: `${down}%` }}
              />
            </div>
          </section>
        ) : null}

        {capital ? (
          <section className="rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-slate-900">资金面</h2>
              <span className="text-[11px] text-slate-400">
                北向每日净买入自 2024 年起不再披露，展示成交额与两融数据
              </span>
            </div>
            <div className="mt-3 grid gap-3 sm:grid-cols-3">
              <div className="rounded-xl bg-slate-50/70 px-4 py-3">
                <div className="text-xs text-slate-400">北向成交额</div>
                <div className="mt-1 text-xl font-semibold tabular-nums text-slate-900">
                  {capital.northbound
                    ? formatMoney(capital.northbound.turnover)
                    : "—"}
                </div>
                <div className="mt-1 text-[10px] text-slate-400">
                  沪股通 {formatMoney(capital.northbound?.sh_turnover)} · 深股通{" "}
                  {formatMoney(capital.northbound?.sz_turnover)}
                </div>
              </div>
              <div className="rounded-xl bg-slate-50/70 px-4 py-3">
                <div className="text-xs text-slate-400">融资余额</div>
                <div className="mt-1 text-xl font-semibold tabular-nums text-slate-900">
                  {formatMoney(capital.margin?.financing_balance)}
                </div>
                <div className="mt-1 flex items-center gap-2 text-[10px] text-slate-400">
                  <span>净买入</span>
                  <span
                    className={`tabular-nums ${pctColor(
                      capital.margin?.financing_net_buy,
                    )}`}
                  >
                    {capital.margin?.financing_net_buy == null
                      ? "—"
                      : `${capital.margin.financing_net_buy > 0 ? "+" : ""}${formatMoney(
                          capital.margin.financing_net_buy,
                        )}`}
                  </span>
                </div>
              </div>
              <div className="rounded-xl bg-slate-50/70 px-4 py-3">
                <div className="text-xs text-slate-400">两融余额</div>
                <div className="mt-1 text-xl font-semibold tabular-nums text-slate-900">
                  {formatMoney(capital.margin?.total_balance)}
                </div>
                <div className="mt-1 text-[10px] text-slate-400">
                  融券 {formatMoney(capital.margin?.securities_balance)} ·{" "}
                  {capital.margin?.date ?? "—"}
                </div>
              </div>
            </div>
          </section>
        ) : null}

        {industries ? (
          <section className="rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-900">行业热度</h2>
              <Link
                href="/sectors"
                className="inline-flex items-center gap-1 text-xs text-blue-600 hover:underline"
              >
                全部行业
                <ArrowUpRight size={12} />
              </Link>
            </div>
            <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-6">
              {[...industries.items]
                .sort(
                  (a, b) => (b.avg_pct_chg ?? -999) - (a.avg_pct_chg ?? -999),
                )
                .slice(0, 6)
                .map((item) => (
                  <div
                    key={item.industry}
                    className="rounded-xl border border-slate-100 bg-slate-50/70 px-3 py-2"
                  >
                    <div className="truncate text-xs font-medium text-slate-700">
                      {item.industry}
                    </div>
                    <div
                      className={`mt-1 text-lg font-semibold tabular-nums ${pctColor(
                        item.avg_pct_chg,
                      )}`}
                    >
                      {formatPct(item.avg_pct_chg)}
                    </div>
                    <div className="mt-0.5 text-[10px] text-slate-400">
                      {item.count} 只 · 涨 {item.advances}
                    </div>
                  </div>
                ))}
            </div>
          </section>
        ) : null}

        <div className="grid gap-5 lg:grid-cols-[1.6fr_1fr]">
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                <TrendingUp size={17} className="text-red-500" />
                今日领涨
              </h2>
              <Link
                href="/market"
                className="inline-flex items-center gap-1 text-xs text-blue-600 hover:underline"
              >
                查看榜单
                <ArrowUpRight size={12} />
              </Link>
            </div>
            {ranking ? (
              <StockTable rows={ranking.rows} />
            ) : (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-white/80 p-8 text-center text-sm text-slate-400">
                加载中…
              </div>
            )}
          </section>

          <div className="space-y-5">
            <section className="rounded-2xl border border-slate-200/80 bg-white/90 p-4 shadow-sm backdrop-blur">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <Star size={15} className="text-amber-500" />
                  我的自选
                </h2>
                <Link
                  href="/watchlist"
                  className="text-xs text-blue-600 hover:underline"
                >
                  管理
                </Link>
              </div>
              <div className="mt-3 space-y-1.5">
                {watchItems === null ? (
                  <p className="text-xs text-slate-400">登录后查看自选</p>
                ) : watchItems.length === 0 ? (
                  <p className="text-xs text-slate-400">还没有自选股</p>
                ) : (
                  watchItems.slice(0, 5).map((item) => (
                    <Link
                      key={item.symbol}
                      href={`/stocks/${item.symbol}`}
                      className="flex items-center justify-between rounded-lg px-2 py-1.5 text-sm transition hover:bg-blue-50/50"
                    >
                      <span className="truncate text-slate-700">{item.name}</span>
                      <span
                        className={`tabular-nums ${pctColor(item.pct_chg)}`}
                      >
                        {formatPct(item.pct_chg)}
                      </span>
                    </Link>
                  ))
                )}
              </div>
            </section>

            <section className="rounded-2xl border border-slate-200/80 bg-white/90 p-4 shadow-sm backdrop-blur">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <FileText size={15} className="text-cyan-600" />
                  最新公告
                </h2>
                <Link
                  href="/announcements"
                  className="text-xs text-blue-600 hover:underline"
                >
                  搜索
                </Link>
              </div>
              <div className="mt-2 divide-y divide-slate-100">
                {announcements.length === 0 ? (
                  <p className="py-4 text-xs text-slate-400">暂无公告</p>
                ) : (
                  announcements.map((item) => (
                    <a
                      key={item.id}
                      href={item.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="block rounded-lg px-1 py-2.5 transition hover:bg-blue-50/40"
                    >
                      <div className="line-clamp-2 text-xs leading-5 text-slate-700">
                        {item.title}
                      </div>
                      <div className="mt-0.5 text-[10px] text-slate-400">
                        {item.symbol} · {formatTime(item.announce_time)}
                      </div>
                    </a>
                  ))
                )}
              </div>
            </section>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
