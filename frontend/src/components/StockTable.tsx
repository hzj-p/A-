import Link from "next/link";

import type { StockRow } from "@/lib/types";
import { formatMoney, formatPct, formatPrice, pctColor } from "@/lib/format";

interface StockTableProps {
  rows: StockRow[];
}

export default function StockTable({ rows }: StockTableProps) {
  if (rows.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-slate-300 bg-white/80 p-10 text-center text-sm text-slate-500">
        没有符合条件的证券
      </div>
    );
  }

  return (
    <div className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/90 shadow-sm backdrop-blur">
      <table className="min-w-full text-sm">
        <thead className="bg-slate-50/80 text-left text-[11px] tracking-wide text-slate-500">
          <tr>
            <th className="px-4 py-3 font-medium">代码</th>
            <th className="px-4 py-3 font-medium">名称</th>
            <th className="px-4 py-3 font-medium">行业</th>
            <th className="px-4 py-3 text-right font-medium">最新价</th>
            <th className="px-4 py-3 text-right font-medium">涨跌幅</th>
            <th className="px-4 py-3 text-right font-medium">成交额</th>
            <th className="px-4 py-3 text-right font-medium">换手率</th>
            <th className="px-4 py-3 text-right font-medium">PE TTM</th>
            <th className="px-4 py-3 text-right font-medium">总市值</th>
            <th className="px-4 py-3 font-medium">数据</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((row) => (
            <tr
              key={row.symbol}
              className="border-t border-slate-100 transition-colors hover:bg-blue-50/40"
            >
              <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-500">
                <Link
                  href={`/stocks/${row.symbol}`}
                  className="hover:text-blue-600"
                  title="查看 K 线图"
                >
                  {row.code}
                </Link>
              </td>
              <td className="whitespace-nowrap px-4 py-3 font-medium text-slate-900">
                <Link
                  href={`/stocks/${row.symbol}`}
                  className="hover:text-blue-600"
                  title="查看 K 线图"
                >
                  {row.name}
                </Link>
                {row.is_st ? (
                  <span className="ml-1 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] text-amber-700">
                    ST
                  </span>
                ) : null}
              </td>
              <td className="max-w-[120px] truncate whitespace-nowrap px-4 py-3 text-xs text-slate-500">
                {row.industry ?? "—"}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">
                {formatPrice(row.latest_price)}
              </td>
              <td className={`whitespace-nowrap px-4 py-3 text-right tabular-nums ${pctColor(row.pct_chg)}`}>
                {formatPct(row.pct_chg)}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">
                {formatMoney(row.amount)}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">
                {row.turnover_rate == null ? "—" : `${row.turnover_rate.toFixed(2)}%`}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">
                {row.pe_ttm == null ? "—" : row.pe_ttm.toFixed(2)}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">
                {formatMoney(row.total_mv)}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-500">
                {row.quote_level === "minute" ? "分钟" : "日终"}
                {row.price_time ? <span className="ml-1 text-slate-400">{row.price_time.slice(11, 16)}</span> : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
