"use client";

import {
  Bot,
  Check,
  ExternalLink,
  History,
  Loader2,
  Pencil,
  Plus,
  Send,
  Sparkles,
  Trash2,
  UserRound,
  X,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";

import AppShell from "@/components/AppShell";
import MarkdownText from "@/components/MarkdownText";
import StockTable from "@/components/StockTable";
import {
  apiDelete,
  apiGet,
  apiPatch,
  ApiError,
  csrfHeaders,
} from "@/lib/api";
import { formatTime } from "@/lib/format";
import type { Citation, MeResponse, Plan, StockRow } from "@/lib/types";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  plan?: Plan;
  rows?: StockRow[];
  citations?: Citation[];
  error?: string;
  status?: string;
}

interface SseEvent {
  event: string;
  data: Record<string, unknown>;
}

interface SessionItem {
  session_id: string;
  title: string | null;
  created_at: string;
  last_active_at: string;
}

interface HistoryContent {
  type?: string;
  text?: string;
  rows?: StockRow[];
  columns?: Array<{ field: string; label: string; unit?: string }>;
  total?: number;
}

interface HistoryMessage {
  id: number;
  role: string;
  content: HistoryContent | null;
  query_plan?: Plan | null;
  citations?: Citation[] | null;
  created_at: string;
}

const WELCOME_MESSAGE: ChatMessage = {
  id: "welcome",
  role: "assistant",
  text: "你好，我可以帮你查行情、筛股票、看榜单。试试下面的示例问句。",
};

const FIELD_LABELS: Record<string, string> = {
  is_st: "ST",
  pe_ttm: "PE TTM",
  pb: "PB",
  total_mv: "总市值",
  circ_mv: "流通市值",
  turnover_rate: "换手率",
  amount: "成交额",
  pct_chg: "涨跌幅",
  ret_5d: "5 日涨幅",
  ret_20d: "20 日涨幅",
  roe: "ROE",
  revenue_yoy: "营收同比",
  net_profit_yoy: "净利润同比",
  close: "收盘价",
  name: "名称",
  code: "代码",
  market: "市场",
  board: "板块",
  trade_status: "交易状态",
};

const OP_LABELS: Record<string, string> = {
  eq: "等于",
  ne: "不等于",
  gt: "大于",
  gte: "大于等于",
  lt: "小于",
  lte: "小于等于",
  between: "介于",
  in: "属于",
  not_in: "不属于",
  contains: "包含",
};

function formatFilterValue(value: unknown): string {
  if (Array.isArray(value)) return value.map(String).join("–");
  if (typeof value === "boolean") return value ? "是" : "否";
  return String(value);
}

const INTENT_LABELS: Record<string, string> = {
  ranking: "榜单",
  screener: "筛选",
  stock_detail: "个股",
  quote: "行情",
  market: "市场",
  announcement: "公告",
};

const EXAMPLES = [
  "今日涨幅最多的股票",
  "今日成交额前 20",
  "近 20 个交易日涨幅大于 5% 且 PE TTM 低于 20",
  "平安银行最近有什么公告",
];

async function* readSse(response: Response): AsyncGenerator<SseEvent> {
  if (!response.body) return;
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() ?? "";

    for (const chunk of chunks) {
      let event = "message";
      let data = "";
      for (const line of chunk.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data += line.slice(5).trim();
      }
      if (!data) continue;
      try {
        yield { event, data: JSON.parse(data) as Record<string, unknown> };
      } catch {
        // 忽略不完整或非法事件
      }
    }
  }
}

export default function ChatPage() {
  const router = useRouter();
  const [messages, setMessages] = useState<ChatMessage[]>([
    WELCOME_MESSAGE,
  ]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState("");
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  const loadSessions = useCallback(async () => {
    try {
      const data = await apiGet<{ items: SessionItem[] }>("/api/sessions");
      setSessions(data.items);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        router.replace("/login?next=/chat");
      }
    } finally {
      setHistoryLoading(false);
    }
  }, [router]);

  useEffect(() => {
    apiGet<MeResponse>("/api/auth/me")
      .then(() => loadSessions())
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) {
          router.replace("/login?next=/chat");
        } else if (err instanceof ApiError && err.status >= 500) {
          setError("后端服务暂不可用，请确认后端已在 8001 端口启动。");
        }
        setHistoryLoading(false);
      });
  }, [router, loadSessions]);

  function newChat() {
    setSessionId(null);
    setMessages([WELCOME_MESSAGE]);
    setError(null);
    setInput("");
  }

  async function openSession(item: SessionItem) {
    setHistoryLoading(true);
    setError(null);
    try {
      const data = await apiGet<{ items: HistoryMessage[] }>(
        `/api/sessions/${item.session_id}/messages`,
      );
      const mapped: ChatMessage[] = data.items.map((message) => ({
        id: String(message.id),
        role: message.role === "assistant" ? "assistant" : "user",
        text: message.content?.text ?? "",
        plan: message.query_plan ?? undefined,
        rows: Array.isArray(message.content?.rows)
          ? message.content.rows
          : undefined,
        citations: message.citations ?? undefined,
      }));
      setMessages(mapped.length > 0 ? mapped : [WELCOME_MESSAGE]);
      setSessionId(item.session_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载会话失败");
    } finally {
      setHistoryLoading(false);
    }
  }

  function startRename(item: SessionItem, event: React.MouseEvent) {
    event.stopPropagation();
    setEditingSessionId(item.session_id);
    setEditingTitle(item.title || "新会话");
  }

  async function submitRename(item: SessionItem) {
    const title = editingTitle.trim();
    if (!title) {
      setEditingSessionId(null);
      return;
    }
    try {
      await apiPatch(`/api/sessions/${item.session_id}`, { title });
      setSessions((previous) =>
        previous.map((session) =>
          session.session_id === item.session_id
            ? { ...session, title }
            : session,
        ),
      );
      setEditingSessionId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "重命名失败");
    }
  }

  async function removeSession(item: SessionItem) {
    if (!window.confirm("删除这个会话？")) return;
    try {
      await apiDelete(`/api/sessions/${item.session_id}`);
      if (sessionId === item.session_id) {
        newChat();
      }
      await loadSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "删除会话失败");
    }
  }

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  async function send(raw: string) {
    const text = raw.trim();
    if (!text || sending) return;

    setInput("");
    setError(null);
    setSending(true);

    const assistantId = crypto.randomUUID();
    setMessages((previous) => [
      ...previous,
      { id: crypto.randomUUID(), role: "user", text },
      { id: assistantId, role: "assistant", text: "" },
    ]);

    const patchAssistant = (patch: Partial<ChatMessage>) => {
      setMessages((previous) =>
        previous.map((message) =>
          message.id === assistantId ? { ...message, ...patch } : message,
        ),
      );
    };

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ...csrfHeaders(),
        },
        body: JSON.stringify({ message: text, session_id: sessionId }),
      });

      if (response.status === 401) {
        router.replace("/login?next=/chat");
        return;
      }

      if (!response.ok) {
        if (response.status >= 500) {
          throw new Error(
            "后端服务暂不可用，请确认后端已在 8001 端口启动。",
          );
        }
        const payload = await response.json().catch(() => null);
        const detail = payload?.detail;
        const message =
          typeof detail === "string"
            ? detail
            : detail?.message ?? `请求失败（${response.status}）`;
        throw new Error(message);
      }

      if (!response.body) {
        throw new Error("服务端未返回对话流");
      }

      for await (const event of readSse(response)) {
        if (event.event === "meta") {
          const sid = event.data.session_id;
          if (typeof sid === "string" && sid) {
            setSessionId(sid);
            void loadSessions();
          }
        } else if (event.event === "status") {
          patchAssistant({
            status:
              typeof event.data.text === "string" ? event.data.text : undefined,
          });
        } else if (event.event === "plan") {
          patchAssistant({ plan: event.data as unknown as Plan });
        } else if (event.event === "block") {
          const rows = Array.isArray(event.data.rows)
            ? (event.data.rows as StockRow[])
            : [];
          patchAssistant({ rows });
        } else if (event.event === "citations") {
          const items = Array.isArray(event.data.items)
            ? (event.data.items as Citation[])
            : [];
          patchAssistant({ citations: items });
        } else if (event.event === "delta") {
          const delta = typeof event.data.text === "string" ? event.data.text : "";
          setMessages((previous) =>
            previous.map((message) =>
              message.id === assistantId
                ? { ...message, text: message.text + delta, status: undefined }
                : message,
            ),
          );
        } else if (event.event === "error") {
          patchAssistant({ status: undefined });
          throw new Error(
            typeof event.data.message === "string"
              ? event.data.message
              : "对话失败",
          );
        } else if (event.event === "done") {
          patchAssistant({ status: undefined });
          window.dispatchEvent(new Event("quota:refresh"));
        }
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : "对话失败";
      setError(message);
      patchAssistant({ error: message, text: "" });
    } finally {
      setSending(false);
    }
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void send(input);
  }

  return (
    <AppShell>
      <div className="mx-auto flex h-[calc(100vh-4rem)] max-w-6xl gap-4">
        <aside className="hidden w-64 shrink-0 flex-col lg:flex">
          <div className="flex h-full flex-col rounded-3xl border border-slate-200/80 bg-white/80 p-3 shadow-sm backdrop-blur">
            <button
              type="button"
              onClick={newChat}
              className="flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-3 py-2.5 text-sm font-medium text-white shadow-lg shadow-blue-600/20 transition hover:brightness-105"
            >
              <Plus size={15} />
              新对话
            </button>

            <div className="mt-4 flex items-center gap-1.5 px-1 text-[10px] font-medium uppercase tracking-[0.18em] text-slate-400">
              <History size={12} />
              对话历史
            </div>

            <div className="mt-2 flex-1 space-y-1 overflow-y-auto pr-1">
              {historyLoading ? (
                <div className="px-2 py-4 text-xs text-slate-400">加载中…</div>
              ) : sessions.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-200 px-3 py-6 text-center text-xs text-slate-400">
                  还没有历史会话
                </div>
              ) : (
                sessions.map((item) => {
                  const active = item.session_id === sessionId;
                  return (
                    <div
                      key={item.session_id}
                      className={`group relative rounded-xl px-3 py-2.5 text-xs transition ${
                        active
                          ? "bg-gradient-to-r from-slate-900 to-slate-800 text-white shadow-md"
                          : "text-slate-600 hover:bg-white hover:shadow-sm"
                      }`}
                    >
                      {editingSessionId === item.session_id ? (
                        <div className="space-y-1.5">
                          <input
                            autoFocus
                            value={editingTitle}
                            onChange={(event) =>
                              setEditingTitle(event.target.value)
                            }
                            onKeyDown={(event) => {
                              if (event.key === "Enter") {
                                event.preventDefault();
                                void submitRename(item);
                              }
                              if (event.key === "Escape") {
                                setEditingSessionId(null);
                              }
                            }}
                            maxLength={100}
                            className={`w-full rounded-lg border px-2 py-1.5 text-xs outline-none ${
                              active
                                ? "border-white/20 bg-white/95 text-slate-900"
                                : "border-slate-300 bg-white text-slate-800 focus:border-blue-400"
                            }`}
                          />
                          <div className="flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => void submitRename(item)}
                              className={`rounded-md p-1 transition ${
                                active
                                  ? "text-slate-300 hover:bg-white/10 hover:text-white"
                                  : "text-slate-400 hover:bg-slate-100 hover:text-emerald-600"
                              }`}
                              title="保存"
                            >
                              <Check size={12} />
                            </button>
                            <button
                              type="button"
                              onClick={() => setEditingSessionId(null)}
                              className={`rounded-md p-1 transition ${
                                active
                                  ? "text-slate-300 hover:bg-white/10 hover:text-white"
                                  : "text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                              }`}
                              title="取消"
                            >
                              <X size={12} />
                            </button>
                          </div>
                        </div>
                      ) : (
                        <>
                          <button
                            type="button"
                            onClick={() => void openSession(item)}
                            className="block w-full text-left"
                          >
                            <div className="truncate font-medium">
                              {item.title || "新会话"}
                            </div>
                            <div className="mt-0.5 text-[10px] text-slate-400">
                              {formatTime(item.last_active_at)}
                            </div>
                          </button>
                          <button
                            type="button"
                            onClick={(event) => startRename(item, event)}
                            className={`absolute right-8 top-2 rounded-md p-1 opacity-0 transition group-hover:opacity-100 ${
                              active
                                ? "text-slate-400 hover:bg-white/10 hover:text-white"
                                : "text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                            }`}
                            title="重命名会话"
                          >
                            <Pencil size={12} />
                          </button>
                          <button
                            type="button"
                            onClick={(event) => {
                              event.stopPropagation();
                              void removeSession(item);
                            }}
                            className={`absolute right-2 top-2 rounded-md p-1 opacity-0 transition group-hover:opacity-100 ${
                              active
                                ? "text-slate-400 hover:bg-white/10 hover:text-white"
                                : "text-slate-400 hover:bg-slate-100 hover:text-red-600"
                            }`}
                            title="删除会话"
                          >
                            <Trash2 size={12} />
                          </button>
                        </>
                      )}
                    </div>
                  );
                })
              )}
            </div>

            <div className="mt-2 border-t border-slate-100 px-1 pt-2 text-[10px] text-slate-400">
              共 {sessions.length} 个会话
            </div>
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="mb-5 flex flex-wrap items-end justify-between gap-4">
          <div className="flex items-start gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-indigo-600 text-white shadow-lg shadow-blue-600/20">
              <Sparkles size={20} />
            </span>
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
                AI 对话
              </h1>
              <p className="mt-1 text-sm text-slate-500">
                用自然语言查行情、筛股票、看榜单，结果可点进 K 线核对。
              </p>
            </div>
          </div>
          <span className="flex items-center gap-2 rounded-full border border-emerald-200/70 bg-emerald-50/80 px-3 py-1.5 text-xs text-emerald-700">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500" />
            DeepSeek · 流式
          </span>
        </header>

        <div className="flex-1 space-y-5 overflow-y-auto pb-4 pr-1">
          {messages.map((message) => (
            <div
              key={message.id}
              className={`flex gap-3 ${
                message.role === "user" ? "flex-row-reverse" : ""
              }`}
            >
              <div
                className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl ${
                  message.role === "user"
                    ? "bg-slate-200 text-slate-600"
                    : "bg-gradient-to-br from-blue-600 to-indigo-600 text-white shadow-md shadow-blue-600/20"
                }`}
              >
                {message.role === "user" ? (
                  <UserRound size={15} />
                ) : (
                  <Bot size={15} />
                )}
              </div>

              <div
                className={`max-w-[84%] rounded-2xl px-4 py-3 ${
                  message.role === "user"
                    ? "bg-gradient-to-br from-blue-600 to-indigo-600 text-white shadow-lg shadow-blue-600/15"
                    : "border border-slate-200/80 bg-white/90 text-slate-800 shadow-sm backdrop-blur"
                }`}
              >
                {message.role === "assistant" &&
                message.plan &&
                !["chitchat", "term_explain"].includes(
                  message.plan.intent ?? "",
                ) ? (
                  <div className="mb-2 flex flex-wrap gap-1.5 text-[11px]">
                    <span className="rounded-full border border-blue-100 bg-blue-50 px-2.5 py-0.5 font-medium text-blue-700">
                      理解：{INTENT_LABELS[message.plan.intent ?? ""] ?? "查询"}
                    </span>
                    {message.plan.trade_date ? (
                      <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-slate-500">
                        数据日：{message.plan.trade_date}
                      </span>
                    ) : null}
                    {message.plan.limit ? (
                      <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-slate-500">
                        数量：{message.plan.limit}
                      </span>
                    ) : null}
                    {message.plan.sort?.[0] ? (
                      <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-slate-500">
                        排序：
                        {FIELD_LABELS[message.plan.sort[0].field] ??
                          message.plan.sort[0].field}
                        {message.plan.sort[0].direction === "desc"
                          ? " 降序"
                          : " 升序"}
                      </span>
                    ) : null}
                    {message.plan.filters?.slice(0, 5).map((filter, index) => (
                      <span
                        key={`${filter.field}-${index}`}
                        className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-slate-500"
                      >
                        {FIELD_LABELS[filter.field] ?? filter.field}{" "}
                        {OP_LABELS[filter.op] ?? filter.op}{" "}
                        {formatFilterValue(filter.value)}
                      </span>
                    ))}
                    {message.plan.filters && message.plan.filters.length > 5 ? (
                      <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-slate-400">
                        +{message.plan.filters.length - 5}
                      </span>
                    ) : null}
                  </div>
                ) : null}

                {message.text ? (
                  message.role === "assistant" ? (
                    <div>
                      <MarkdownText text={message.text} />
                      {sending &&
                      message.id === messages[messages.length - 1]?.id ? (
                        <span className="ml-0.5 inline-block h-4 w-1 animate-pulse bg-blue-500 align-middle" />
                      ) : null}
                    </div>
                  ) : (
                    <p className="whitespace-pre-wrap text-sm leading-6">
                      {message.text}
                    </p>
                  )
                ) : message.role === "assistant" && (sending || message.status) ? (
                  <div className="inline-flex items-center gap-2 rounded-full bg-slate-50 px-3 py-1.5 text-xs text-slate-500">
                    <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-blue-500" />
                    {message.status ?? "正在生成…"}
                  </div>
                ) : null}

                {message.rows && message.rows.length > 0 ? (
                  <div className="mt-3">
                    <StockTable rows={message.rows} />
                  </div>
                ) : null}

                {message.citations && message.citations.length > 0 ? (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {message.citations.map((citation, index) => {
                      const label = `来源：${citation.source} · ${citation.trade_date}${
                        citation.quote_level ? ` · ${citation.quote_level}` : ""
                      }`;
                      return citation.url ? (
                        <a
                          key={`${citation.source}-${index}`}
                          href={citation.url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] text-slate-500 transition hover:border-blue-300 hover:text-blue-600"
                        >
                          {label}
                          <ExternalLink size={10} />
                        </a>
                      ) : (
                        <span
                          key={`${citation.source}-${index}`}
                          className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] text-slate-500"
                        >
                          {label}
                        </span>
                      );
                    })}
                  </div>
                ) : null}

                {message.error ? (
                  <p className="mt-2 text-sm text-red-600">{message.error}</p>
                ) : null}
              </div>
            </div>
          ))}
          <div ref={bottomRef} />
        </div>

        {error ? (
          <div className="mb-2 rounded-xl bg-red-50 px-4 py-2.5 text-sm text-red-600">
            {error}
          </div>
        ) : null}

        <div className="rounded-3xl border border-slate-200/80 bg-white/90 p-3 shadow-xl shadow-slate-900/5 backdrop-blur">
          <div className="mb-3 flex flex-wrap gap-2 px-1">
            {EXAMPLES.map((example) => (
              <button
                key={example}
                type="button"
                disabled={sending}
                onClick={() => void send(example)}
                className="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-600 transition hover:border-blue-300 hover:bg-blue-50/50 hover:text-blue-600 disabled:opacity-50"
              >
                {example}
              </button>
            ))}
          </div>
          <form onSubmit={onSubmit} className="flex items-center gap-2">
            <input
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="例如：今日涨幅最多的股票、PE 20 以下的非 ST、某只股票的公告"
              className="min-w-0 flex-1 rounded-2xl bg-slate-50 px-4 py-3 text-sm text-slate-800 outline-none ring-1 ring-transparent transition placeholder:text-slate-400 focus:bg-white focus:ring-blue-200"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              aria-label="发送"
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-indigo-600 text-white shadow-lg shadow-blue-600/20 transition hover:brightness-105 disabled:opacity-40"
            >
              {sending ? (
                <Loader2 size={18} className="animate-spin" />
              ) : (
                <Send size={17} />
              )}
            </button>
          </form>
          <p className="mt-2 px-1 text-[10px] text-slate-400">
            AI 可能出错，行情与财务数据以页面来源为准，不构成投资建议。
          </p>
        </div>
      </div>
      </div>
    </AppShell>
  );
}
