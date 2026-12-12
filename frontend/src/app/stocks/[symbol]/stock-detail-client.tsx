"use client";

import {
  Activity,
  ArrowLeft,
  Banknote,
  BarChart3,
  Building2,
  CalendarClock,
  Compass,
  FileText,
  Flame,
  Gauge,
  HandCoins,
  Percent,
  ShieldAlert,
  TrendingUp,
  Users,
  Wallet,
} from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import FinancialTrendChart from "@/components/FinancialTrendChart";
import KLineChart from "@/components/KLineChart";
import { apiGet } from "@/lib/api";
import {
  formatMoney,
  formatPct,
  formatPrice,
  pctColor,
} from "@/lib/format";
import type {
  FinancialHistory,
  KlineResponse,
  StockProfile,
} from "@/lib/types";

export default function StockDetailClient() {
  const params = useParams<{ symbol: string }>();
  const symbol = decodeURIComponent(String(params.symbol));
  const [profile, setProfile] = useState<StockProfile | null>(null);
  const [financialHistory, setFinancialHistory] =
    useState<FinancialHistory | null>(null);
  const [kline, setKline] = useState<KlineResponse | null>(null);
  const [adjust, setAdjust] = useState<"none" | "qfq" | "hfq">("none");
  const [period, setPeriod] = useState<"1d" | "1m">("1d");
  const [tick, setTick] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    apiGet<StockProfile>(
      `/api/stocks/${encodeURIComponent(symbol)}/profile`,
    )
      .then((data) => {
        if (!cancelled) setProfile(data);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "个股加载失败");
        }
      });

    apiGet<FinancialHistory>(
      `/api/stocks/${encodeURIComponent(symbol)}/financials/history?periods=8`,
    )
      .then((data) => {
        if (!cancelled) setFinancialHistory(data);
      })
      .catch(() => {
        if (!cancelled) setFinancialHistory(null);
      });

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

  const stock = profile;
  const financials = profile?.financials ?? null;
  const announcements = profile?.announcements ?? [];
  const rangePosition =
    stock?.high_120d != null &&
    stock?.low_120d != null &&
    stock.high_120d > stock.low_120d &&
    stock.latest_price != null
      ? Math.max(
          0,
          Math.min(
            100,
            ((stock.latest_price - stock.low_120d) /
              (stock.high_120d - stock.low_120d)) *
              100,
          ),
        )
      : null;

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
                      {stock.industry ? ` · ${stock.industry}` : ""}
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
                    {stock.price_time
                      ? stock.price_time.slice(11, 16)
                      : "—"}
                  </div>
                </div>
              </div>
            </section>

            <section className="grid gap-4 lg:grid-cols-3">
              <div className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
                <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <Building2 size={16} className="text-blue-600" />
                  公司画像
                </h2>
                <div className="mt-3 space-y-2 text-sm">
                  <div className="flex justify-between gap-3">
                    <span className="shrink-0 text-slate-400">行业</span>
                    <span className="text-right font-medium text-slate-800">
                      {stock.industry_detail || stock.industry || "—"}
                    </span>
                  </div>
                  <div className="flex justify-between gap-3">
                    <span className="text-slate-400">地区</span>
                    <span className="font-medium text-slate-800">
                      {stock.province || "—"}
                    </span>
                  </div>
                  <p className="line-clamp-4 border-t border-slate-100 pt-2 text-xs leading-6 text-slate-500">
                    {stock.main_business || "暂无主营业务介绍"}
                  </p>
                </div>
              </div>

              <div className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
                <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <Compass size={16} className="text-violet-600" />
                  120 日位置
                </h2>
                <div className="mt-4 flex items-end justify-between text-sm">
                  <div>
                    <div className="text-xs text-slate-400">区间低</div>
                    <div className="mt-1 font-medium tabular-nums text-emerald-600">
                      {formatPrice(stock.low_120d)}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-xs text-slate-400">区间高</div>
                    <div className="mt-1 font-medium tabular-nums text-red-600">
                      {formatPrice(stock.high_120d)}
                    </div>
                  </div>
                </div>
                <div className="mt-4">
                  <div className="relative h-2 rounded-full bg-gradient-to-r from-emerald-200 via-amber-200 to-rose-300">
                    {rangePosition !== null ? (
                      <span
                        className="absolute top-1/2 h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-slate-900 shadow"
                        style={{ left: `${rangePosition}%` }}
                      />
                    ) : null}
                  </div>
                  <div className="mt-2 flex justify-between text-[11px] text-slate-400">
                    <span>
                      {rangePosition === null
                        ? "—"
                        : `位于区间 ${rangePosition.toFixed(0)}%`}
                    </span>
                    <span>按收盘价计算</span>
                  </div>
                </div>
              </div>

              <div className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
                <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <Gauge size={16} className="text-amber-600" />
                  动量与活跃度
                </h2>
                <div className="mt-3 grid grid-cols-2 gap-3 text-sm">
                  {[
                    { label: "5 日", value: stock.ret_5d, unit: "%" },
                    { label: "20 日", value: stock.ret_20d, unit: "%" },
                    { label: "60 日", value: stock.ret_60d, unit: "%" },
                    { label: "量比", value: stock.volume_ratio, unit: "倍" },
                  ].map((item) => (
                    <div
                      key={item.label}
                      className="rounded-xl bg-slate-50 px-3 py-2"
                    >
                      <div className="text-[11px] text-slate-400">
                        {item.label}
                      </div>
                      <div
                        className={`mt-0.5 font-medium tabular-nums ${
                          item.unit === "%"
                            ? pctColor(item.value)
                            : "text-slate-800"
                        }`}
                      >
                        {item.value == null
                          ? "—"
                          : item.unit === "%"
                            ? formatPct(item.value)
                            : `${item.value.toFixed(2)}${item.unit}`}
                      </div>
                    </div>
                  ))}
                </div>
                <div className="mt-3 flex justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs">
                  <span className="text-slate-400">振幅</span>
                  <span className="tabular-nums text-slate-700">
                    {stock.amplitude == null
                      ? "—"
                      : `${stock.amplitude.toFixed(2)}%`}
                  </span>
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

            {financialHistory && financialHistory.rows.length > 1 ? (
              <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
                <div className="flex items-center justify-between">
                  <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                    <TrendingUp size={16} className="text-blue-600" />
                    财务趋势
                  </h2>
                  <span className="text-xs text-slate-400">
                    最近 {financialHistory.rows.length} 个报告期
                  </span>
                </div>
                <div className="mt-3">
                  <FinancialTrendChart data={financialHistory} />
                </div>
                <div className="mt-3 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
                  {financialHistory.rows.slice(-4).map((row) => (
                    <div
                      key={row.report_period}
                      className="rounded-xl bg-slate-50 px-3 py-2"
                    >
                      <div className="text-slate-400">{row.report_period}</div>
                      <div className="mt-1 text-slate-700">
                        ROE {row.roe == null ? "—" : `${row.roe.toFixed(2)}%`}
                      </div>
                      <div
                        className={`mt-0.5 text-[10px] ${pctColor(
                          row.revenue_qoq,
                        )}`}
                      >
                        营收环比 {formatPct(row.revenue_qoq)}
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            ) : null}

            <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                  <Wallet size={16} className="text-amber-600" />
                  资金面
                </h2>
                <span className="text-xs text-slate-400">
                  融资 {stock.margin?.trade_date ?? "—"} · 北向{" "}
                  {stock.northbound?.trade_date ?? "—"}
                </span>
              </div>
              <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {[
                  {
                    label: "融资余额",
                    value: stock.margin?.financing_balance,
                    money: true,
                  },
                  {
                    label: "融资净买入",
                    value: stock.margin?.financing_net_buy,
                    money: true,
                    signed: true,
                  },
                  {
                    label: "融券余额",
                    value: stock.margin?.securities_balance,
                    money: true,
                  },
                  {
                    label: "北向持股市值",
                    value: stock.northbound?.hold_market_cap,
                    money: true,
                  },
                  {
                    label: "北向持股比例",
                    value: stock.northbound?.hold_shares_ratio,
                    unit: "%",
                  },
                  {
                    label: "融资余额占流通市值",
                    value: stock.margin?.financing_balance_ratio,
                    unit: "%",
                  },
                ].map(
                  (item: {
                    label: string;
                    value: number | null | undefined;
                    money?: boolean;
                    signed?: boolean;
                    unit?: string;
                  }) => (
                  <div
                    key={item.label}
                    className="rounded-2xl border border-slate-100 bg-slate-50/70 px-4 py-3"
                  >
                    <div className="text-xs text-slate-400">{item.label}</div>
                    <div
                      className={`mt-1 text-lg font-semibold tabular-nums ${
                        item.signed
                          ? pctColor(item.value)
                          : "text-slate-900"
                      }`}
                    >
                      {item.value == null
                        ? "—"
                        : item.money
                          ? `${item.signed && item.value > 0 ? "+" : ""}${formatMoney(item.value)}`
                          : `${item.value.toFixed(2)}${item.unit ?? ""}`}
                    </div>
                  </div>
                ))}
              </div>
              <p className="mt-3 text-[11px] leading-5 text-slate-400">
                融资融券为交易所每日收盘后披露；北向每日净买入自 2024 年起不再公开，
                页面展示北向持股与成交活跃度，不臆造净流入。
              </p>
            </section>

            <section className="grid gap-4 lg:grid-cols-3">
              <div className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
                <div className="flex items-center justify-between">
                  <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                    <Users size={16} className="text-violet-600" />
                    股东户数
                  </h2>
                  <span className="text-[11px] text-slate-400">
                    {stock.shareholder?.end_date ?? "—"}
                  </span>
                </div>
                <div className="mt-4 text-2xl font-semibold tabular-nums text-slate-900">
                  {stock.shareholder?.holder_num == null
                    ? "—"
                    : stock.shareholder.holder_num.toLocaleString("zh-CN")}
                </div>
                <div className="mt-1 flex items-center gap-2 text-xs">
                  <span className="text-slate-400">较上期</span>
                  <span
                    className={`tabular-nums ${pctColor(
                      stock.shareholder?.holder_num_ratio,
                    )}`}
                  >
                    {formatPct(stock.shareholder?.holder_num_ratio)}
                  </span>
                  <span className="text-slate-400">
                    {stock.shareholder?.holder_num_change == null
                      ? ""
                      : `(${stock.shareholder.holder_num_change.toLocaleString("zh-CN")})`}
                  </span>
                </div>
                <div className="mt-3 border-t border-slate-100 pt-3 text-xs text-slate-500">
                  户均市值 {formatMoney(stock.shareholder?.avg_market_cap)}
                </div>
                <p className="mt-2 text-[11px] leading-5 text-slate-400">
                  户数减少通常代表筹码集中，增加代表筹码分散。
                </p>
              </div>

              <div className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
                <div className="flex items-center justify-between">
                  <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                    <Flame size={16} className="text-orange-500" />
                    近期龙虎榜
                  </h2>
                  <Link
                    href="/events"
                    className="text-[11px] text-blue-600 hover:underline"
                  >
                    全部
                  </Link>
                </div>
                <div className="mt-2 divide-y divide-slate-100">
                  {stock.dragon_tiger.length === 0 ? (
                    <p className="py-5 text-xs text-slate-400">
                      最近没有上榜记录
                    </p>
                  ) : (
                    stock.dragon_tiger.slice(0, 5).map((item) => (
                      <div
                        key={item.trade_date}
                        className="flex items-center justify-between gap-3 py-2 text-xs"
                      >
                        <div className="min-w-0">
                          <div className="text-slate-500">{item.trade_date}</div>
                          <div className="mt-0.5 line-clamp-1 text-[10px] text-slate-400">
                            {item.explanation ?? "上榜"}
                          </div>
                        </div>
                        <span
                          className={`shrink-0 tabular-nums ${pctColor(
                            item.net_amount,
                          )}`}
                        >
                          {formatMoney(item.net_amount)}
                        </span>
                      </div>
                    ))
                  )}
                </div>
              </div>

              <div className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
                <div className="flex items-center justify-between">
                  <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                    <HandCoins size={16} className="text-cyan-600" />
                    近期大宗交易
                  </h2>
                  <Link
                    href="/events"
                    className="text-[11px] text-blue-600 hover:underline"
                  >
                    全部
                  </Link>
                </div>
                <div className="mt-2 divide-y divide-slate-100">
                  {stock.block_trades.length === 0 ? (
                    <p className="py-5 text-xs text-slate-400">
                      最近没有大宗交易
                    </p>
                  ) : (
                    stock.block_trades.slice(0, 5).map((item, index) => (
                      <div
                        key={`${item.trade_date}-${index}`}
                        className="flex items-center justify-between gap-3 py-2 text-xs"
                      >
                        <div>
                          <div className="text-slate-500">{item.trade_date}</div>
                          <div className="mt-0.5 text-[10px] text-slate-400">
                            成交价 {formatPrice(item.deal_price)}
                          </div>
                        </div>
                        <div className="text-right">
                          <div className="tabular-nums text-slate-700">
                            {formatMoney(item.deal_amount)}
                          </div>
                          <div
                            className={`text-[10px] tabular-nums ${pctColor(
                              item.premium_ratio,
                            )}`}
                          >
                            {formatPct(item.premium_ratio)}
                          </div>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </section>

            {stock.dragon_tiger_seats.length > 0 ? (
              <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
                <div className="flex items-center justify-between">
                  <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                    <Flame size={16} className="text-orange-500" />
                    龙虎榜席位
                  </h2>
                  <span className="text-xs text-slate-400">
                    {stock.dragon_tiger_seats[0].trade_date}
                  </span>
                </div>
                <div className="mt-3 grid gap-4 lg:grid-cols-2">
                  {(["buy", "sell"] as const).map((side) => (
                    <div key={side}>
                      <div className="mb-2 text-xs font-medium text-slate-500">
                        {side === "buy" ? "买入前五" : "卖出前五"}
                      </div>
                      <div className="space-y-1">
                        {stock.dragon_tiger_seats
                          .filter((item) => item.side === side)
                          .map((item) => (
                            <div
                              key={`${side}-${item.rank}`}
                              className="flex items-center justify-between gap-3 rounded-lg bg-slate-50 px-3 py-1.5 text-xs"
                            >
                              <span className="min-w-0 truncate text-slate-600">
                                {item.rank}. {item.department}
                              </span>
                              <span
                                className={`shrink-0 tabular-nums ${
                                  side === "buy"
                                    ? "text-red-600"
                                    : "text-emerald-600"
                                }`}
                              >
                                {formatMoney(
                                  side === "buy"
                                    ? item.buy_amount
                                    : item.sell_amount,
                                )}
                              </span>
                            </div>
                          ))}
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            ) : null}

            <section className="grid gap-4 lg:grid-cols-3">
              <div className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
                <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <Banknote size={16} className="text-amber-600" />
                  最新分红
                </h2>
                {stock.dividends.length === 0 ? (
                  <p className="mt-4 text-xs text-slate-400">暂无分红方案</p>
                ) : (
                  <>
                    <div className="mt-4 text-lg font-semibold text-slate-900">
                      {stock.dividends[0].plan_profile ?? "—"}
                    </div>
                    <div className="mt-2 flex items-center justify-between text-xs">
                      <span className="text-slate-400">
                        {stock.dividends[0].report_period} ·{" "}
                        {stock.dividends[0].progress ?? "—"}
                      </span>
                      <span className="font-medium text-amber-600">
                        {stock.dividends[0].dividend_yield == null
                          ? "—"
                          : `${stock.dividends[0].dividend_yield.toFixed(2)}%`}
                      </span>
                    </div>
                    <div className="mt-3 border-t border-slate-100 pt-2 text-[11px] text-slate-400">
                      除权日 {stock.dividends[0].ex_dividend_date ?? "—"}
                    </div>
                  </>
                )}
              </div>

              <div className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
                <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <CalendarClock size={16} className="text-rose-500" />
                  下次解禁
                </h2>
                {stock.unlocks.length === 0 ? (
                  <p className="mt-4 text-xs text-slate-400">
                    未来一年暂无解禁
                  </p>
                ) : (
                  <>
                    <div className="mt-4 text-lg font-semibold text-slate-900">
                      {stock.unlocks[0].free_date}
                    </div>
                    <div className="mt-2 flex items-center justify-between text-xs">
                      <span className="text-slate-400">占总股本</span>
                      <span className="font-medium text-rose-600">
                        {stock.unlocks[0].total_shares_ratio == null
                          ? "—"
                          : `${stock.unlocks[0].total_shares_ratio.toFixed(2)}%`}
                      </span>
                    </div>
                    <div className="mt-2 flex items-center justify-between text-xs">
                      <span className="text-slate-400">解禁市值</span>
                      <span className="text-slate-700">
                        {formatMoney(stock.unlocks[0].lift_market_cap)}
                      </span>
                    </div>
                    <div className="mt-3 line-clamp-2 border-t border-slate-100 pt-2 text-[11px] text-slate-400">
                      {stock.unlocks[0].free_shares_type ?? "—"}
                    </div>
                  </>
                )}
              </div>

              <div className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
                <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <ShieldAlert size={16} className="text-slate-600" />
                  股权质押
                </h2>
                {stock.pledge.pledge_ratio == null ? (
                  <p className="mt-4 text-xs text-slate-400">暂无质押数据</p>
                ) : (
                  <>
                    <div
                      className={`mt-4 text-2xl font-semibold tabular-nums ${
                        stock.pledge.pledge_ratio >= 50
                          ? "text-red-600"
                          : stock.pledge.pledge_ratio >= 30
                            ? "text-amber-600"
                            : "text-slate-900"
                      }`}
                    >
                      {stock.pledge.pledge_ratio.toFixed(2)}%
                    </div>
                    <div className="mt-2 flex items-center justify-between text-xs">
                      <span className="text-slate-400">质押市值</span>
                      <span className="text-slate-700">
                        {formatMoney(stock.pledge.pledge_market_cap)}
                      </span>
                    </div>
                    <div className="mt-2 flex items-center justify-between text-xs">
                      <span className="text-slate-400">质押笔数</span>
                      <span className="text-slate-700">
                        {stock.pledge.pledge_deal_num ?? "—"}
                      </span>
                    </div>
                  </>
                )}
              </div>
            </section>

            {stock.industry_peers.length > 0 ? (
              <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
                <div className="flex items-center justify-between">
                  <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                    <Building2 size={16} className="text-slate-400" />
                    同行业市值前列
                  </h2>
                  <span className="text-xs text-slate-400">
                    {stock.industry} · 共 {stock.industry_peers.length} 只
                  </span>
                </div>
                <div className="mt-2 divide-y divide-slate-100">
                  {stock.industry_peers.map((peer) => (
                    <Link
                      key={peer.symbol}
                      href={`/stocks/${peer.symbol}`}
                      className="flex items-center justify-between gap-3 rounded-xl px-2 py-2.5 text-sm transition hover:bg-blue-50/40"
                    >
                      <div className="flex min-w-0 items-center gap-2">
                        <span className="truncate font-medium text-slate-800">
                          {peer.name}
                        </span>
                        <span className="font-mono text-[10px] text-slate-400">
                          {peer.symbol}
                        </span>
                      </div>
                      <div className="flex shrink-0 items-center gap-4 tabular-nums">
                        <span className="text-xs text-slate-500">
                          {formatMoney(peer.total_mv)}
                        </span>
                        <span className="text-xs text-slate-500">
                          PE {peer.pe_ttm == null ? "—" : peer.pe_ttm.toFixed(1)}
                        </span>
                        <span
                          className={`w-16 text-right ${pctColor(peer.pct_chg)}`}
                        >
                          {formatPct(peer.pct_chg)}
                        </span>
                      </div>
                    </Link>
                  ))}
                </div>
              </section>
            ) : null}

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
