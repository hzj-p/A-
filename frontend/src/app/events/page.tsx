"use client";

import {
  ArrowUpRight,
  Banknote,
  CalendarClock,
  Flame,
  HandCoins,
  ShieldAlert,
  Users,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import { apiGet } from "@/lib/api";
import {
  formatMoney,
  formatPct,
  formatPrice,
  pctColor,
} from "@/lib/format";
import type {
  BlockTradesResponse,
  DividendsResponse,
  DragonTigerResponse,
  PledgesResponse,
  ShareholdersResponse,
  UnlocksResponse,
} from "@/lib/types";

type Tab = "dragon" | "block" | "holder" | "dividend" | "unlock" | "pledge";

const TABS = [
  { key: "dragon", label: "龙虎榜", icon: Flame },
  { key: "block", label: "大宗交易", icon: HandCoins },
  { key: "holder", label: "股东户数", icon: Users },
  { key: "dividend", label: "分红", icon: Banknote },
  { key: "unlock", label: "限售解禁", icon: CalendarClock },
  { key: "pledge", label: "股权质押", icon: ShieldAlert },
] as const;

export default function EventsPage() {
  const [tab, setTab] = useState<Tab>("dragon");
  const [dragon, setDragon] = useState<DragonTigerResponse | null>(null);
  const [block, setBlock] = useState<BlockTradesResponse | null>(null);
  const [holder, setHolder] = useState<ShareholdersResponse | null>(null);
  const [dividend, setDividend] = useState<DividendsResponse | null>(null);
  const [unlock, setUnlock] = useState<UnlocksResponse | null>(null);
  const [pledge, setPledge] = useState<PledgesResponse | null>(null);

  useEffect(() => {
    let active = true;
    apiGet<DragonTigerResponse>("/api/market/dragon-tiger?limit=30")
      .then((data) => active && setDragon(data))
      .catch(() => active && setDragon(null));
    apiGet<BlockTradesResponse>("/api/market/block-trades?limit=30")
      .then((data) => active && setBlock(data))
      .catch(() => active && setBlock(null));
    apiGet<ShareholdersResponse>("/api/market/shareholders?limit=50")
      .then((data) => active && setHolder(data))
      .catch(() => active && setHolder(null));
    apiGet<DividendsResponse>("/api/market/dividends?limit=40")
      .then((data) => active && setDividend(data))
      .catch(() => active && setDividend(null));
    apiGet<UnlocksResponse>("/api/market/unlocks?days=90&limit=60")
      .then((data) => active && setUnlock(data))
      .catch(() => active && setUnlock(null));
    apiGet<PledgesResponse>("/api/market/pledges?limit=40")
      .then((data) => active && setPledge(data))
      .catch(() => active && setPledge(null));
    return () => {
      active = false;
    };
  }, []);

  const date =
    tab === "dragon"
      ? dragon?.trade_date
      : tab === "block"
        ? block?.trade_date
        : tab === "holder"
          ? holder?.end_date
          : tab === "dividend"
            ? dividend?.plan_date
            : tab === "unlock"
              ? unlock
                ? `${unlock.start} ~ ${unlock.end}`
                : undefined
              : pledge?.trade_date;

  return (
    <AppShell>
      <div className="mx-auto max-w-6xl space-y-6">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div className="flex items-start gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-orange-500 to-rose-600 text-white shadow-lg shadow-orange-600/20">
              <Flame size={20} />
            </span>
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
                市场事件
              </h1>
              <p className="mt-1 text-sm text-slate-500">
                龙虎榜资金、大宗交易折溢价、股东户数变化集中查看。
              </p>
            </div>
          </div>
          {date ? (
            <span className="rounded-full border border-slate-200 bg-white/80 px-3 py-1.5 text-xs text-slate-500 shadow-sm">
              数据日 {date}
            </span>
          ) : null}
        </header>

        <div className="flex w-fit rounded-xl bg-slate-100 p-1 text-sm">
          {TABS.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => setTab(item.key)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 transition ${
                  tab === item.key
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-500 hover:text-slate-800"
                }`}
              >
                <Icon size={14} />
                {item.label}
              </button>
            );
          })}
        </div>

        {tab === "dragon" ? (
          <section className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <StatCard
                label="上榜个股"
                value={dragon ? `${dragon.total} 只` : "—"}
              />
              <StatCard
                label="龙虎榜净买入合计"
                value={formatMoney(dragon?.net_buy_total)}
              />
              <StatCard label="统计口径" value="最新披露日" />
            </div>
            <div className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/90 shadow-sm">
              <table className="min-w-full text-sm">
                <thead className="bg-slate-50/80 text-left text-[11px] text-slate-500">
                  <tr>
                    <th className="px-4 py-3 font-medium">代码</th>
                    <th className="px-4 py-3 font-medium">名称</th>
                    <th className="px-4 py-3 text-right font-medium">涨跌幅</th>
                    <th className="px-4 py-3 text-right font-medium">净买入</th>
                    <th className="px-4 py-3 text-right font-medium">买入额</th>
                    <th className="px-4 py-3 text-right font-medium">卖出额</th>
                    <th className="px-4 py-3 font-medium">上榜原因</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(dragon?.rows ?? []).map((row) => (
                    <tr
                      key={row.symbol}
                      className="transition hover:bg-orange-50/40"
                    >
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-500">
                        <Link
                          href={`/stocks/${row.symbol}`}
                          className="hover:text-blue-600"
                        >
                          {row.symbol.split(".")[0]}
                        </Link>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-medium text-slate-800">
                        {row.name}
                      </td>
                      <td
                        className={`whitespace-nowrap px-4 py-3 text-right tabular-nums ${pctColor(
                          row.pct_chg,
                        )}`}
                      >
                        {formatPct(row.pct_chg)}
                      </td>
                      <td
                        className={`whitespace-nowrap px-4 py-3 text-right tabular-nums ${pctColor(
                          row.net_amount,
                        )}`}
                      >
                        {formatMoney(row.net_amount)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-slate-600">
                        {formatMoney(row.buy_amount)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-slate-600">
                        {formatMoney(row.sell_amount)}
                      </td>
                      <td className="max-w-[280px] truncate px-4 py-3 text-xs text-slate-500">
                        {row.explanation ?? "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!dragon ? (
                <p className="p-8 text-center text-sm text-slate-400">
                  龙虎榜数据同步中…
                </p>
              ) : null}
            </div>
          </section>
        ) : null}

        {tab === "block" ? (
          <section className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <StatCard
                label="成交笔数"
                value={block ? `${block.total} 笔` : "—"}
              />
              <StatCard
                label="成交总额"
                value={formatMoney(block?.deal_amount_total)}
              />
              <StatCard label="统计口径" value="最新披露日" />
            </div>
            <div className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/90 shadow-sm">
              <table className="min-w-full text-sm">
                <thead className="bg-slate-50/80 text-left text-[11px] text-slate-500">
                  <tr>
                    <th className="px-4 py-3 font-medium">代码</th>
                    <th className="px-4 py-3 font-medium">名称</th>
                    <th className="px-4 py-3 text-right font-medium">成交价</th>
                    <th className="px-4 py-3 text-right font-medium">折溢价</th>
                    <th className="px-4 py-3 text-right font-medium">成交量</th>
                    <th className="px-4 py-3 text-right font-medium">成交额</th>
                    <th className="px-4 py-3 font-medium">买方</th>
                    <th className="px-4 py-3 font-medium">卖方</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(block?.rows ?? []).map((row, index) => (
                    <tr
                      key={`${row.symbol}-${index}`}
                      className="transition hover:bg-cyan-50/40"
                    >
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-500">
                        <Link
                          href={`/stocks/${row.symbol}`}
                          className="hover:text-blue-600"
                        >
                          {row.symbol.split(".")[0]}
                        </Link>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-medium text-slate-800">
                        {row.name}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">
                        {formatPrice(row.deal_price)}
                      </td>
                      <td
                        className={`whitespace-nowrap px-4 py-3 text-right tabular-nums ${pctColor(
                          row.premium_ratio,
                        )}`}
                      >
                        {formatPct(row.premium_ratio)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-slate-600">
                        {row.deal_volume == null
                          ? "—"
                          : `${(row.deal_volume / 10000).toFixed(2)}万`
                        }
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-slate-700">
                        {formatMoney(row.deal_amount)}
                      </td>
                      <td className="max-w-[220px] truncate px-4 py-3 text-xs text-slate-500">
                        {row.buyer_name ?? "—"}
                      </td>
                      <td className="max-w-[220px] truncate px-4 py-3 text-xs text-slate-500">
                        {row.seller_name ?? "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!block ? (
                <p className="p-8 text-center text-sm text-slate-400">
                  大宗交易数据同步中…
                </p>
              ) : null}
            </div>
          </section>
        ) : null}

        {tab === "holder" ? (
          <section className="space-y-3">
            <div className="rounded-2xl border border-slate-200/80 bg-white/90 p-4 text-xs leading-6 text-slate-500 shadow-sm">
              股东户数减少通常意味着筹码集中；增加则意味着筹码分散。
              按最新披露日和户数变化排序，展示最近披露的样本。
            </div>
            <div className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/90 shadow-sm">
              <table className="min-w-full text-sm">
                <thead className="bg-slate-50/80 text-left text-[11px] text-slate-500">
                  <tr>
                    <th className="px-4 py-3 font-medium">代码</th>
                    <th className="px-4 py-3 font-medium">名称</th>
                    <th className="px-4 py-3 text-right font-medium">股东户数</th>
                    <th className="px-4 py-3 text-right font-medium">较上期</th>
                    <th className="px-4 py-3 text-right font-medium">户数变化</th>
                    <th className="px-4 py-3 text-right font-medium">户均市值</th>
                    <th className="px-4 py-3 font-medium">截止日</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(holder?.items ?? []).map((row) => (
                    <tr
                      key={row.symbol}
                      className="transition hover:bg-violet-50/40"
                    >
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-500">
                        <Link
                          href={`/stocks/${row.symbol}`}
                          className="hover:text-blue-600"
                        >
                          {row.symbol.split(".")[0]}
                        </Link>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-medium text-slate-800">
                        {row.name}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-slate-700">
                        {row.holder_num == null
                          ? "—"
                          : row.holder_num.toLocaleString("zh-CN")}
                      </td>
                      <td
                        className={`whitespace-nowrap px-4 py-3 text-right tabular-nums ${pctColor(
                          row.holder_num_ratio,
                        )}`}
                      >
                        {formatPct(row.holder_num_ratio)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-slate-500">
                        {row.holder_num_change == null
                          ? "—"
                          : row.holder_num_change.toLocaleString("zh-CN")}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-slate-500">
                        {formatMoney(row.avg_market_cap)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-400">
                        {row.end_date}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!holder ? (
                <p className="p-8 text-center text-sm text-slate-400">
                  股东户数同步中…
                </p>
              ) : null}
            </div>
          </section>
        ) : null}

        {tab === "dividend" ? (
          <section className="space-y-3">
            <div className="rounded-2xl border border-slate-200/80 bg-white/90 p-4 text-xs leading-6 text-slate-500 shadow-sm">
              展示最近两年的分红送转方案。股息率按方案公告时点的股价估算，
              送转比例按每 10 股填写；实施进度以公司公告为准。
            </div>
            <div className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/90 shadow-sm">
              <table className="min-w-full text-sm">
                <thead className="bg-slate-50/80 text-left text-[11px] text-slate-500">
                  <tr>
                    <th className="px-4 py-3 font-medium">代码</th>
                    <th className="px-4 py-3 font-medium">名称</th>
                    <th className="px-4 py-3 font-medium">报告期</th>
                    <th className="px-4 py-3 font-medium">方案</th>
                    <th className="px-4 py-3 text-right font-medium">股息率</th>
                    <th className="px-4 py-3 font-medium">进度</th>
                    <th className="px-4 py-3 font-medium">除权日</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(dividend?.rows ?? []).map((row) => (
                    <tr
                      key={`${row.symbol}-${row.report_period}-${row.plan_notice_date}`}
                      className="transition hover:bg-amber-50/40"
                    >
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-500">
                        <Link
                          href={`/stocks/${row.symbol}`}
                          className="hover:text-blue-600"
                        >
                          {row.symbol.split(".")[0]}
                        </Link>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-medium text-slate-800">
                        {row.name}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-500">
                        {row.report_period}
                      </td>
                      <td className="max-w-[260px] truncate px-4 py-3 text-xs text-slate-600">
                        {row.plan_profile ?? "—"}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-amber-600">
                        {row.dividend_yield == null
                          ? "—"
                          : `${row.dividend_yield.toFixed(2)}%`}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-500">
                        {row.progress ?? "—"}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-400">
                        {row.ex_dividend_date ?? "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!dividend ? (
                <p className="p-8 text-center text-sm text-slate-400">
                  分红数据同步中…
                </p>
              ) : null}
            </div>
          </section>
        ) : null}

        {tab === "unlock" ? (
          <section className="space-y-3">
            <div className="rounded-2xl border border-slate-200/80 bg-white/90 p-4 text-xs leading-6 text-slate-500 shadow-sm">
              未来 90 天限售解禁批次。解禁市值按公告时点估算；
              “占总股本”越高，潜在抛压越大，需结合股东类型判断。
            </div>
            <div className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/90 shadow-sm">
              <table className="min-w-full text-sm">
                <thead className="bg-slate-50/80 text-left text-[11px] text-slate-500">
                  <tr>
                    <th className="px-4 py-3 font-medium">代码</th>
                    <th className="px-4 py-3 font-medium">名称</th>
                    <th className="px-4 py-3 font-medium">解禁日</th>
                    <th className="px-4 py-3 text-right font-medium">解禁股数</th>
                    <th className="px-4 py-3 text-right font-medium">解禁市值</th>
                    <th className="px-4 py-3 text-right font-medium">占总股本</th>
                    <th className="px-4 py-3 font-medium">股份类型</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(unlock?.rows ?? []).map((row, index) => (
                    <tr
                      key={`${row.symbol}-${row.free_date}-${index}`}
                      className="transition hover:bg-rose-50/40"
                    >
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-500">
                        <Link
                          href={`/stocks/${row.symbol}`}
                          className="hover:text-blue-600"
                        >
                          {row.symbol.split(".")[0]}
                        </Link>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-medium text-slate-800">
                        {row.name}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-600">
                        {row.free_date}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-slate-600">
                        {row.free_shares == null
                          ? "—"
                          : `${(row.free_shares / 10000).toFixed(2)}万`}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-slate-600">
                        {formatMoney(row.lift_market_cap)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-rose-600">
                        {row.total_shares_ratio == null
                          ? "—"
                          : `${row.total_shares_ratio.toFixed(2)}%`}
                      </td>
                      <td className="max-w-[240px] truncate px-4 py-3 text-xs text-slate-500">
                        {row.free_shares_type ?? "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!unlock ? (
                <p className="p-8 text-center text-sm text-slate-400">
                  解禁数据同步中…
                </p>
              ) : null}
            </div>
          </section>
        ) : null}

        {tab === "pledge" ? (
          <section className="space-y-3">
            <div className="rounded-2xl border border-slate-200/80 bg-white/90 p-4 text-xs leading-6 text-slate-500 shadow-sm">
              按最新披露日的质押比例倒序。质押比例越高，股价下跌时平仓风险越大，
              需结合质押市值、股东结构和公告判断。
            </div>
            <div className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/90 shadow-sm">
              <table className="min-w-full text-sm">
                <thead className="bg-slate-50/80 text-left text-[11px] text-slate-500">
                  <tr>
                    <th className="px-4 py-3 font-medium">代码</th>
                    <th className="px-4 py-3 font-medium">名称</th>
                    <th className="px-4 py-3 text-right font-medium">质押比例</th>
                    <th className="px-4 py-3 text-right font-medium">质押市值</th>
                    <th className="px-4 py-3 text-right font-medium">质押笔数</th>
                    <th className="px-4 py-3 font-medium">行业</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(pledge?.rows ?? []).map((row) => (
                    <tr
                      key={row.symbol}
                      className="transition hover:bg-slate-50"
                    >
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-500">
                        <Link
                          href={`/stocks/${row.symbol}`}
                          className="hover:text-blue-600"
                        >
                          {row.symbol.split(".")[0]}
                        </Link>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-medium text-slate-800">
                        {row.name}
                      </td>
                      <td
                        className={`whitespace-nowrap px-4 py-3 text-right font-medium tabular-nums ${
                          (row.pledge_ratio ?? 0) >= 50
                            ? "text-red-600"
                            : (row.pledge_ratio ?? 0) >= 30
                              ? "text-amber-600"
                              : "text-slate-700"
                        }`}
                      >
                        {row.pledge_ratio == null
                          ? "—"
                          : `${row.pledge_ratio.toFixed(2)}%`}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-slate-600">
                        {formatMoney(row.pledge_market_cap)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-slate-500">
                        {row.pledge_deal_num ?? "—"}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-500">
                        {row.industry ?? "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!pledge ? (
                <p className="p-8 text-center text-sm text-slate-400">
                  质押数据同步中…
                </p>
              ) : null}
            </div>
          </section>
        ) : null}

        <p className="text-right text-[11px] text-slate-400">
          数据来源：东方财富数据中心 ·{" "}
          <Link href="/data" className="text-blue-600 hover:underline">
            查看数据概况
            <ArrowUpRight size={10} className="inline" />
          </Link>
        </p>
      </div>
    </AppShell>
  );
}

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white/90 px-4 py-3 shadow-sm">
      <div className="text-xs text-slate-400">{label}</div>
      <div className="mt-1 text-xl font-semibold tabular-nums text-slate-900">
        {value}
      </div>
    </div>
  );
}
