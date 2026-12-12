"use client";

import { Boxes, Building2, Landmark, LineChart } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";

import AppShell from "@/components/AppShell";
import { apiGet } from "@/lib/api";
import {
  formatMoney,
  formatPct,
  formatPrice,
  pctColor,
} from "@/lib/format";
import type {
  ConvertibleBondsResponse,
  EtfsResponse,
  ReitsResponse,
} from "@/lib/types";

type Tab = "etf" | "reit" | "bond";

const TABS = [
  { key: "etf", label: "ETF", icon: LineChart },
  { key: "reit", label: "REITs", icon: Building2 },
  { key: "bond", label: "可转债", icon: Landmark },
] as const;

export default function InstrumentsPage() {
  const [tab, setTab] = useState<Tab>("etf");
  const [etfs, setEtfs] = useState<EtfsResponse | null>(null);
  const [reits, setReits] = useState<ReitsResponse | null>(null);
  const [bonds, setBonds] = useState<ConvertibleBondsResponse | null>(null);

  useEffect(() => {
    let active = true;
    apiGet<EtfsResponse>("/api/market/etfs?limit=100")
      .then((data) => active && setEtfs(data))
      .catch(() => active && setEtfs(null));
    apiGet<ReitsResponse>("/api/market/reits?limit=100")
      .then((data) => active && setReits(data))
      .catch(() => active && setReits(null));
    apiGet<ConvertibleBondsResponse>("/api/market/convertible-bonds?limit=100")
      .then((data) => active && setBonds(data))
      .catch(() => active && setBonds(null));
    return () => {
      active = false;
    };
  }, []);

  const date =
    tab === "etf"
      ? etfs?.rows[0]?.trade_date
      : tab === "reit"
        ? reits?.rows[0]?.trade_date
        : bonds?.rows[0]?.trade_date;

  return (
    <AppShell>
      <div className="mx-auto max-w-6xl space-y-6">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div className="flex items-start gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-sky-500 to-blue-700 text-white shadow-lg shadow-blue-600/20">
              <Boxes size={20} />
            </span>
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
                交易品种
              </h1>
              <p className="mt-1 text-sm text-slate-500">
                ETF、公募 REITs、可转债的最新行情与关键要素。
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

        {tab === "etf" ? (
          <section className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <Stat label="ETF 数量" value={etfs ? `${etfs.count} 只` : "—"} />
              <Stat label="成交额" value={formatMoney(etfs?.total_amount)} />
              <Stat label="总规模" value={formatMoney(etfs?.total_mv)} />
            </div>
            <Table
              headers={["代码", "名称", "类型", "最新价", "涨跌幅", "成交额", "换手率", "规模"]}
            >
              {(etfs?.rows ?? []).map((row) => (
                <tr key={row.symbol} className="hover:bg-sky-50/40">
                  <Td mono>
                    <Link
                      href={`/instruments/${row.symbol}`}
                      className="hover:text-blue-600"
                    >
                      {row.symbol}
                    </Link>
                  </Td>
                  <Td strong>
                    <Link
                      href={`/instruments/${row.symbol}`}
                      className="hover:text-blue-600"
                    >
                      {row.name}
                    </Link>
                  </Td>
                  <Td>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] text-slate-500">
                      {row.fund_type ?? "—"}
                    </span>
                  </Td>
                  <Td right>{formatPrice(row.price)}</Td>
                  <Td right className={pctColor(row.pct_chg)}>
                    {formatPct(row.pct_chg)}
                  </Td>
                  <Td right>{formatMoney(row.amount)}</Td>
                  <Td right>
                    {row.turnover_rate == null
                      ? "—"
                      : `${row.turnover_rate.toFixed(2)}%`}
                  </Td>
                  <Td right>{formatMoney(row.total_mv)}</Td>
                </tr>
              ))}
            </Table>
            {!etfs ? <Loading text="ETF 数据同步中…" /> : null}
          </section>
        ) : null}

        {tab === "reit" ? (
          <section className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <Stat label="REITs 数量" value={reits ? `${reits.count} 只` : "—"} />
              <Stat label="样本成交额" value={formatMoney(sumAmount(reits?.rows))} />
              <Stat label="资产类型" value="产业园 / 物流 / 高速 / 能源等" />
            </div>
            <Table
              headers={["代码", "名称", "资产类型", "最新价", "涨跌幅", "成交额", "基金规模"]}
            >
              {(reits?.rows ?? []).map((row) => (
                <tr key={row.symbol} className="hover:bg-emerald-50/40">
                  <Td mono>
                    <Link
                      href={`/instruments/${row.symbol}`}
                      className="hover:text-blue-600"
                    >
                      {row.symbol}
                    </Link>
                  </Td>
                  <Td strong>
                    <Link
                      href={`/instruments/${row.symbol}`}
                      className="hover:text-blue-600"
                    >
                      {row.name}
                    </Link>
                  </Td>
                  <Td>
                    <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] text-emerald-600">
                      {row.asset_type ?? "—"}
                    </span>
                  </Td>
                  <Td right>{formatPrice(row.price)}</Td>
                  <Td right className={pctColor(row.pct_chg)}>
                    {formatPct(row.pct_chg)}
                  </Td>
                  <Td right>{formatMoney(row.amount)}</Td>
                  <Td right>
                    {row.fund_scale == null
                      ? "—"
                      : `${(row.fund_scale / 100000000).toFixed(2)}亿份`}
                  </Td>
                </tr>
              ))}
            </Table>
            {!reits ? <Loading text="REITs 数据同步中…" /> : null}
          </section>
        ) : null}

        {tab === "bond" ? (
          <section className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <Stat label="可转债数量" value={bonds ? `${bonds.count} 只` : "—"} />
              <Stat label="样本成交额" value={formatMoney(sumAmount(bonds?.rows))} />
              <Stat label="口径" value="按成交额排序" />
            </div>
            <Table
              headers={[
                "代码",
                "名称",
                "最新价",
                "涨跌幅",
                "转股溢价",
                "正股",
                "评级",
                "发行规模",
                "到期日",
              ]}
            >
              {(bonds?.rows ?? []).map((row) => (
                <tr key={row.symbol} className="hover:bg-amber-50/40">
                  <Td mono>
                    <Link
                      href={`/instruments/${row.symbol}`}
                      className="hover:text-blue-600"
                    >
                      {row.symbol}
                    </Link>
                  </Td>
                  <Td strong>
                    <Link
                      href={`/instruments/${row.symbol}`}
                      className="hover:text-blue-600"
                    >
                      {row.name}
                    </Link>
                  </Td>
                  <Td right>{formatPrice(row.price)}</Td>
                  <Td right className={pctColor(row.pct_chg)}>
                    {formatPct(row.pct_chg)}
                  </Td>
                  <Td right>
                    {row.conversion_premium_ratio == null
                      ? "—"
                      : `${row.conversion_premium_ratio.toFixed(2)}%`}
                  </Td>
                  <Td>
                    {row.underlying_symbol ? (
                      <Link
                        href={`/stocks/${row.underlying_symbol}`}
                        className="text-blue-600 hover:underline"
                      >
                        {row.underlying_name ?? row.underlying_symbol}
                      </Link>
                    ) : (
                      "—"
                    )}
                  </Td>
                  <Td>{row.rating ?? "—"}</Td>
                  <Td right>{formatMoney(row.issue_scale)}</Td>
                  <Td>{row.expire_date ?? "—"}</Td>
                </tr>
              ))}
            </Table>
            {!bonds ? <Loading text="可转债数据同步中…" /> : null}
          </section>
        ) : null}

        <p className="text-right text-[11px] text-slate-400">
          ETF 来自新浪基金节点；REITs 代码来自沪深交易所；可转债要素来自东方财富。
        </p>
      </div>
    </AppShell>
  );
}

function sumAmount(rows: Array<{ amount: number | null }> | undefined) {
  if (!rows) return null;
  return rows.reduce((sum, row) => sum + (row.amount ?? 0), 0);
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white/90 px-4 py-3 shadow-sm">
      <div className="text-xs text-slate-400">{label}</div>
      <div className="mt-1 text-xl font-semibold tabular-nums text-slate-900">
        {value}
      </div>
    </div>
  );
}

function Table({
  headers,
  children,
}: {
  headers: string[];
  children: ReactNode;
}) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/90 shadow-sm">
      <table className="min-w-full text-sm">
        <thead className="bg-slate-50/80 text-left text-[11px] text-slate-500">
          <tr>
            {headers.map((header) => (
              <th key={header} className="whitespace-nowrap px-4 py-3 font-medium">
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">{children}</tbody>
      </table>
    </div>
  );
}

function Td({
  children,
  mono,
  strong,
  right,
  className = "",
}: {
  children: ReactNode;
  mono?: boolean;
  strong?: boolean;
  right?: boolean;
  className?: string;
}) {
  return (
    <td
      className={`whitespace-nowrap px-4 py-3 ${
        mono ? "font-mono text-xs text-slate-500" : ""
      } ${strong ? "font-medium text-slate-800" : "text-slate-600"} ${
        right ? "text-right tabular-nums" : ""
      } ${className}`}
    >
      {children}
    </td>
  );
}

function Loading({ text }: { text: string }) {
  return (
    <div className="rounded-2xl border border-dashed border-slate-300 bg-white/80 p-8 text-center text-sm text-slate-400">
      {text}
    </div>
  );
}
