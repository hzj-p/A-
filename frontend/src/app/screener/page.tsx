"use client";

import {
  ChevronLeft,
  ChevronRight,
  Download,
  Plus,
  Save,
  Search,
  SlidersHorizontal,
  Trash2,
} from "lucide-react";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import StockTable from "@/components/StockTable";
import { apiGet, apiPost, csrfHeaders } from "@/lib/api";
import type { ScreenerField, StockRow } from "@/lib/types";

interface QueryResponse {
  trade_date: string;
  total: number;
  rows: StockRow[];
  warnings: string[];
}

interface ConditionRow {
  id: string;
  field: string;
  op: string;
  value1: string;
  value2: string;
}

const OPS = [
  { value: "between", label: "介于" },
  { value: "gt", label: "大于" },
  { value: "gte", label: "大于等于" },
  { value: "lt", label: "小于" },
  { value: "lte", label: "小于等于" },
  { value: "eq", label: "等于" },
  { value: "contains", label: "包含" },
];

const TEXT_FIELDS = new Set(["code", "name", "market", "board"]);

const INITIAL_CONDITION: ConditionRow = {
  id: "condition-1",
  field: "pe_ttm",
  op: "between",
  value1: "0",
  value2: "20",
};

let conditionSequence = 1;

function newCondition(field = "pe_ttm"): ConditionRow {
  conditionSequence += 1;
  const moneyField =
    field === "total_mv" || field === "amount" || field === "circ_mv";
  return {
    id: `condition-${conditionSequence}`,
    field,
    op: moneyField ? "gt" : "between",
    value1: moneyField ? "10000000000" : "0",
    value2: "20",
  };
}

export default function ScreenerPage() {
  const [fields, setFields] = useState<ScreenerField[]>([]);
  const [conditions, setConditions] = useState<ConditionRow[]>([
    INITIAL_CONDITION,
  ]);
  const [excludeSt, setExcludeSt] = useState(true);
  const [sortField, setSortField] = useState("total_mv");
  const [sortDirection, setSortDirection] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [rows, setRows] = useState<StockRow[]>([]);
  const [total, setTotal] = useState(0);
  const [tradeDate, setTradeDate] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastDsl, setLastDsl] = useState<Record<string, unknown> | null>(null);
  const [saveName, setSaveName] = useState("");
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [exportEnabled, setExportEnabled] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportNotice, setExportNotice] = useState<string | null>(null);

  useEffect(() => {
    apiGet<{ fields: ScreenerField[]; export_enabled?: boolean }>(
      "/api/screener/fields",
    )
      .then((data) => {
        setFields(data.fields);
        setExportEnabled(Boolean(data.export_enabled));
      })
      .catch((err) =>
        setError(err instanceof Error ? err.message : "字段加载失败"),
      );
  }, []);

  const sortableFields = fields.filter((item) => item.sortable);
  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  function updateCondition(
    id: string,
    patch: Partial<ConditionRow>,
  ) {
    setConditions((previous) =>
      previous.map((item) =>
        item.id === id ? { ...item, ...patch } : item,
      ),
    );
  }

  async function run(targetPage = 1, targetSize = pageSize) {
    setLoading(true);
    setError(null);
    setSaveMessage(null);
    try {
      const filters: Array<Record<string, unknown>> = [];
      if (excludeSt) {
        filters.push({ field: "is_st", op: "eq", value: false });
      }

      for (const condition of conditions) {
        if (!condition.field || !condition.op) continue;
        if (condition.op === "between") {
          if (!condition.value1.trim() || !condition.value2.trim()) continue;
          filters.push({
            field: condition.field,
            op: "between",
            value: [Number(condition.value1), Number(condition.value2)],
            bounds: "inclusive",
          });
        } else if (condition.value1.trim()) {
          const value = TEXT_FIELDS.has(condition.field)
            ? condition.value1.trim()
            : Number(condition.value1);
          filters.push({
            field: condition.field,
            op: condition.op,
            value,
          });
        }
      }

      const dsl = {
        filters,
        sort: [{ field: sortField, direction: sortDirection }],
        limit: targetSize,
      };
      setLastDsl(dsl);

      const data = await apiPost<QueryResponse>("/api/screener/query", {
        dsl,
        page: targetPage,
        page_size: targetSize,
      });
      setRows(data.rows);
      setTotal(data.total);
      setTradeDate(data.trade_date);
      setPage(targetPage);
      setPageSize(targetSize);
    } catch (err) {
      setError(err instanceof Error ? err.message : "查询失败");
    } finally {
      setLoading(false);
    }
  }

  async function exportCsv() {
    if (!lastDsl) return;
    setExporting(true);
    setExportNotice(null);
    setError(null);
    try {
      const response = await fetch("/api/screener/export", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ...csrfHeaders(),
        },
        body: JSON.stringify({ dsl: lastDsl }),
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => null);
        const detail = payload?.detail;
        const message =
          typeof detail === "string"
            ? detail
            : detail?.message ?? "导出失败";
        throw new Error(message);
      }
      const blob = await response.blob();
      const disposition = response.headers.get("Content-Disposition") ?? "";
      const match = disposition.match(/filename="?([^";]+)"?/);
      const filename = match?.[1] ?? "screener.csv";
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      const rows = response.headers.get("X-Export-Rows") ?? "";
      setExportNotice(rows ? `已导出 ${rows} 行` : "CSV 已开始下载");
    } catch (err) {
      setError(err instanceof Error ? err.message : "导出失败");
    } finally {
      setExporting(false);
    }
  }

  async function saveQuery() {
    if (!lastDsl || !saveName.trim()) return;
    setSaveMessage(null);
    try {
      await apiPost("/api/saved-queries", {
        name: saveName.trim(),
        dsl: lastDsl,
      });
      setSaveMessage("已保存，可在“自选”页重跑");
      setSaveName("");
    } catch (err) {
      setSaveMessage(err instanceof Error ? err.message : "保存失败");
    }
  }

  function presetPe() {
    setConditions([newCondition("pe_ttm")]);
  }

  return (
    <AppShell>
      <div className="mx-auto max-w-6xl space-y-5">
        <header className="flex items-start gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-500 to-blue-600 text-white shadow-lg shadow-blue-600/20">
            <SlidersHorizontal size={20} />
          </span>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              条件选股
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              支持多条件组合、排序和分页；默认排除 ST；查询后可保存条件到“自选”页重跑。
            </p>
          </div>
        </header>

        <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-semibold text-slate-800">筛选条件</h2>
            <label className="flex items-center gap-2 text-xs text-slate-500">
              <input
                type="checkbox"
                checked={excludeSt}
                onChange={(event) => setExcludeSt(event.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-200"
              />
              排除 ST
            </label>
          </div>

          <div className="mt-4 space-y-2.5">
            {conditions.map((condition, index) => (
              <div
                key={condition.id}
                className="grid gap-2 rounded-2xl border border-slate-200/80 bg-slate-50/60 p-3 sm:grid-cols-2 lg:grid-cols-[1.3fr_1fr_1fr_1fr_auto] lg:items-end"
              >
                <label className="block">
                  <span className="text-xs font-medium text-slate-500">
                    条件 {index + 1}
                  </span>
                  <select
                    value={condition.field}
                    onChange={(event) =>
                      updateCondition(condition.id, {
                        field: event.target.value,
                      })
                    }
                    className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
                  >
                    {fields.map((item) => (
                      <option key={item.field} value={item.field}>
                        {item.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="block">
                  <span className="text-xs font-medium text-slate-500">
                    运算符
                  </span>
                  <select
                    value={condition.op}
                    onChange={(event) =>
                      updateCondition(condition.id, {
                        op: event.target.value,
                      })
                    }
                    className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
                  >
                    {OPS.map((item) => (
                      <option key={item.value} value={item.value}>
                        {item.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="block">
                  <span className="text-xs font-medium text-slate-500">值</span>
                  <input
                    value={condition.value1}
                    onChange={(event) =>
                      updateCondition(condition.id, {
                        value1: event.target.value,
                      })
                    }
                    className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
                  />
                </label>

                {condition.op === "between" ? (
                  <label className="block">
                    <span className="text-xs font-medium text-slate-500">
                      到
                    </span>
                    <input
                      value={condition.value2}
                      onChange={(event) =>
                        updateCondition(condition.id, {
                          value2: event.target.value,
                        })
                      }
                      className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
                    />
                  </label>
                ) : (
                  <div className="hidden lg:block" />
                )}

                <button
                  type="button"
                  onClick={() =>
                    setConditions((previous) =>
                      previous.length > 1
                        ? previous.filter(
                            (item) => item.id !== condition.id,
                          )
                        : previous,
                    )
                  }
                  disabled={conditions.length <= 1}
                  className="flex h-10 items-center justify-center rounded-xl border border-slate-200 bg-white px-3 text-slate-400 transition hover:text-red-600 disabled:opacity-30 lg:mb-0.5"
                  title="移除条件"
                >
                  <Trash2 size={14} />
                </button>
              </div>
            ))}
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() =>
                setConditions((previous) => [
                  ...previous,
                  newCondition("total_mv"),
                ])
              }
              className="inline-flex items-center gap-1.5 rounded-xl border border-dashed border-slate-300 px-3 py-2 text-xs text-slate-500 transition hover:border-blue-300 hover:text-blue-600"
            >
              <Plus size={13} />
              添加条件
            </button>
            <button
              type="button"
              onClick={presetPe}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-500 transition hover:bg-slate-50 hover:text-slate-800"
            >
              预设：PE 0–20
            </button>
          </div>

          <div className="mt-4 grid gap-3 border-t border-slate-100 pt-4 sm:grid-cols-2 lg:grid-cols-4 lg:items-end">
            <label className="block">
              <span className="text-xs font-medium text-slate-500">排序字段</span>
              <select
                value={sortField}
                onChange={(event) => setSortField(event.target.value)}
                className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400"
              >
                {sortableFields.map((item) => (
                  <option key={item.field} value={item.field}>
                    {item.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-500">排序方向</span>
              <select
                value={sortDirection}
                onChange={(event) =>
                  setSortDirection(event.target.value as "asc" | "desc")
                }
                className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400"
              >
                <option value="desc">从高到低</option>
                <option value="asc">从低到高</option>
              </select>
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-500">每页</span>
              <select
                value={pageSize}
                onChange={(event) => {
                  const size = Number(event.target.value);
                  void run(1, size);
                }}
                className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400"
              >
                <option value={20}>20 条</option>
                <option value={50}>50 条</option>
                <option value={100}>100 条</option>
              </select>
            </label>

            <button
              type="button"
              onClick={() => void run(1)}
              disabled={loading}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-4 py-2.5 text-sm font-medium text-white shadow-lg shadow-blue-600/20 transition hover:brightness-105 disabled:opacity-50"
            >
              <Search size={15} />
              {loading ? "查询中…" : "查询"}
            </button>
          </div>
        </section>

        {error ? (
          <div className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">
            {error}
          </div>
        ) : null}

        <section className="flex flex-wrap items-center gap-2 rounded-2xl border border-slate-200/80 bg-white/80 p-4 shadow-sm backdrop-blur">
          <span className="flex items-center gap-1.5 text-sm text-slate-600">
            <Save size={14} className="text-slate-400" />
            保存当前条件
          </span>
          <input
            value={saveName}
            onChange={(event) => setSaveName(event.target.value)}
            placeholder="例如：低估值股票"
            className="w-52 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
          />
          <button
            type="button"
            onClick={() => void saveQuery()}
            disabled={!lastDsl || !saveName.trim()}
            className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm text-slate-700 transition hover:bg-slate-50 disabled:opacity-40"
          >
            保存
          </button>
          {saveMessage ? (
            <span className="text-xs text-slate-500">{saveMessage}</span>
          ) : null}
        </section>

        <section className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
            <span>{tradeDate ? `数据日 ${tradeDate}` : ""}</span>
            <div className="flex flex-wrap items-center gap-2">
              {exportEnabled ? (
                <button
                  type="button"
                  onClick={() => void exportCsv()}
                  disabled={!lastDsl || exporting}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-600 transition hover:border-blue-300 hover:text-blue-600 disabled:opacity-40"
                >
                  <Download size={13} />
                  {exporting ? "导出中…" : "导出 CSV"}
                </button>
              ) : null}
              {exportNotice ? (
                <span className="text-emerald-600">{exportNotice}</span>
              ) : null}
              <span>
                第 {page} / {totalPages} 页 · 共 {total} 只
              </span>
              <button
                type="button"
                onClick={() => void run(page - 1)}
                disabled={page <= 1 || loading}
                className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-500 disabled:opacity-30"
              >
                <ChevronLeft size={14} />
              </button>
              <button
                type="button"
                onClick={() => void run(page + 1)}
                disabled={page >= totalPages || loading}
                className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-500 disabled:opacity-30"
              >
                <ChevronRight size={14} />
              </button>
            </div>
          </div>
          <StockTable rows={rows} />
        </section>
      </div>
    </AppShell>
  );
}
