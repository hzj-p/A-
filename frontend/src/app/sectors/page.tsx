"use client";

import { ArrowDownUp, Factory, Layers, TrendingUp } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import { apiGet } from "@/lib/api";
import { formatMoney, formatPct, pctColor } from "@/lib/format";
import type {
  IndustryFundFlowResponse,
  IndustryResponse,
  SectorItem,
  SectorResponse,
} from "@/lib/types";

type GroupItem = Omit<SectorItem, "board"> & {
  board?: string;
  industry?: string;
};

function GroupCard({
  item,
  label,
}: {
  item: GroupItem;
  label: string;
}) {
  const total = Math.max(1, item.count);
  const up = (item.advances / total) * 100;
  const down = (item.declines / total) * 100;

  return (
    <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">{label}</h2>
          <p className="mt-1 text-xs text-slate-400">
            {item.count} 只 · 成交额 {formatMoney(item.amount)}
          </p>
        </div>
        <div className="text-right">
          <div
            className={`text-2xl font-semibold tabular-nums ${pctColor(
              item.avg_pct_chg,
            )}`}
          >
            {formatPct(item.avg_pct_chg)}
          </div>
          <div className="mt-0.5 text-[10px] text-slate-400">平均涨跌幅</div>
        </div>
      </div>

      <div className="mt-4 flex items-center gap-3 text-xs">
        <span className="text-red-600">涨 {item.advances}</span>
        <span className="text-emerald-600">跌 {item.declines}</span>
        <span className="text-slate-400">平 {item.flats}</span>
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
        {item.top.map((stock, index) => (
          <Link
            key={stock.symbol}
            href={`/stocks/${stock.symbol}`}
            className="flex items-center justify-between rounded-xl px-2 py-1.5 text-sm transition hover:bg-blue-50/50"
          >
            <div className="flex min-w-0 items-center gap-2">
              <span className="w-4 text-xs text-slate-300">{index + 1}</span>
              <span className="truncate font-medium text-slate-800">
                {stock.name}
              </span>
              <span className="font-mono text-[10px] text-slate-400">
                {stock.symbol}
              </span>
            </div>
            <span
              className={`shrink-0 text-sm tabular-nums ${pctColor(
                stock.pct_chg,
              )}`}
            >
              {formatPct(stock.pct_chg)}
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
}

export default function SectorsPage() {
  const [tab, setTab] = useState<"board" | "industry" | "flow">("industry");
  const [sectors, setSectors] = useState<SectorResponse | null>(null);
  const [industries, setIndustries] = useState<IndustryResponse | null>(null);
  const [flow, setFlow] = useState<IndustryFundFlowResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiGet<SectorResponse>("/api/market/sectors")
      .then(setSectors)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "板块数据加载失败"),
      );
    apiGet<IndustryResponse>("/api/market/industries")
      .then(setIndustries)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "行业数据加载失败"),
      );
    apiGet<IndustryFundFlowResponse>(
      "/api/market/industry-fund-flow?flow_type=broad&limit=60",
    )
      .then(setFlow)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "行业资金流加载失败"),
      );
  }, []);

  const current =
    tab === "industry" ? industries : tab === "board" ? sectors : null;
  const items: GroupItem[] = current?.items ?? [];
  const currentDate =
    tab === "flow" ? flow?.trade_date : current?.trade_date;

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
                市场结构
              </h1>
              <p className="mt-1 text-sm text-slate-500">
                按行业、上市板块或资金流查看涨跌分布、成交额与领涨股。
              </p>
            </div>
          </div>
          {currentDate ? (
            <span className="rounded-full border border-slate-200 bg-white/80 px-3 py-1.5 text-xs text-slate-500 shadow-sm">
              数据日 {currentDate}
            </span>
          ) : null}
        </header>

        <div className="flex w-fit rounded-xl bg-slate-100 p-1 text-sm">
          {(
            [
              { key: "industry", label: "行业", icon: Factory },
              { key: "board", label: "上市板块", icon: Layers },
              { key: "flow", label: "资金流", icon: ArrowDownUp },
            ] as const
          ).map((item) => {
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

        {error ? (
          <div className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">
            {error}
          </div>
        ) : null}

        {tab === "flow" ? (
          <section className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-2xl border border-slate-200/80 bg-white/90 px-4 py-3 shadow-sm">
                <div className="text-xs text-slate-400">净流入行业合计</div>
                <div className="mt-1 text-xl font-semibold tabular-nums text-red-600">
                  {formatMoney(flow?.net_inflow_total)}
                </div>
              </div>
              <div className="rounded-2xl border border-slate-200/80 bg-white/90 px-4 py-3 shadow-sm">
                <div className="text-xs text-slate-400">净流出行业合计</div>
                <div className="mt-1 text-xl font-semibold tabular-nums text-emerald-600">
                  {formatMoney(flow?.net_outflow_total)}
                </div>
              </div>
              <div className="rounded-2xl border border-slate-200/80 bg-white/90 px-4 py-3 shadow-sm">
                <div className="text-xs text-slate-400">统计口径</div>
                <div className="mt-1 text-sm font-medium text-slate-800">
                  新浪传统行业板块 · 当日
                </div>
              </div>
            </div>
            <div className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/90 shadow-sm">
              <table className="min-w-full text-sm">
                <thead className="bg-slate-50/80 text-left text-[11px] text-slate-500">
                  <tr>
                    <th className="px-4 py-3 font-medium">行业</th>
                    <th className="px-4 py-3 text-right font-medium">平均涨跌</th>
                    <th className="px-4 py-3 text-right font-medium">净流入</th>
                    <th className="px-4 py-3 text-right font-medium">净占比</th>
                    <th className="px-4 py-3 text-right font-medium">流入 / 流出</th>
                    <th className="px-4 py-3 font-medium">领涨股</th>
                    <th className="px-4 py-3 text-right font-medium">领涨涨幅</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(flow?.rows ?? []).map((row) => (
                    <tr key={row.category} className="hover:bg-blue-50/40">
                      <td className="whitespace-nowrap px-4 py-3 font-medium text-slate-800">
                        {row.name}
                      </td>
                      <td
                        className={`whitespace-nowrap px-4 py-3 text-right tabular-nums ${pctColor(
                          row.avg_pct_chg,
                        )}`}
                      >
                        {formatPct(row.avg_pct_chg)}
                      </td>
                      <td
                        className={`whitespace-nowrap px-4 py-3 text-right tabular-nums ${pctColor(
                          row.net_amount,
                        )}`}
                      >
                        {formatMoney(row.net_amount)}
                      </td>
                      <td
                        className={`whitespace-nowrap px-4 py-3 text-right tabular-nums ${pctColor(
                          row.net_ratio,
                        )}`}
                      >
                        {formatPct(row.net_ratio)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right text-xs tabular-nums text-slate-500">
                        {formatMoney(row.in_amount)} /{" "}
                        {formatMoney(row.out_amount)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs">
                        {row.leader_symbol ? (
                          <Link
                            href={`/stocks/${row.leader_symbol}`}
                            className="text-blue-600 hover:underline"
                          >
                            {row.leader_name ?? row.leader_symbol}
                          </Link>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td
                        className={`whitespace-nowrap px-4 py-3 text-right tabular-nums ${pctColor(
                          row.leader_pct_chg,
                        )}`}
                      >
                        {formatPct(row.leader_pct_chg)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!flow ? (
                <p className="p-8 text-center text-sm text-slate-400">
                  行业资金流同步中…
                </p>
              ) : null}
            </div>
          </section>
        ) : null}

        {tab !== "flow" ? (
          <div className="grid gap-4 lg:grid-cols-2">
            {items.map((item) => (
              <GroupCard
                key={item.industry ?? item.board}
                item={item}
                label={(item.industry ?? item.board ?? "其他")}
              />
            ))}
          </div>
        ) : null}

        {!current && tab !== "flow" && !error ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white/80 p-10 text-center text-sm text-slate-400">
            市场结构加载中…
          </div>
        ) : null}
      </div>
    </AppShell>
  );
}
