import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def new_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    phone: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    last_active_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    query_plan: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    citations: Mapped[list | None] = mapped_column(JSON, nullable=True)
    trace_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class Plan(Base):
    __tablename__ = "plans"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    daily_credits: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    monthly_credits: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_tokens_per_request: Mapped[int] = mapped_column(
        Integer, default=1024, nullable=False
    )
    allowed_models: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    price_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class UserQuota(Base):
    __tablename__ = "user_quotas"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    plan_code: Mapped[str] = mapped_column(
        ForeignKey("plans.code"), nullable=False, index=True
    )
    daily_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    monthly_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_reset_on: Mapped[date] = mapped_column(Date, nullable=False)
    monthly_reset_on: Mapped[date] = mapped_column(Date, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class UsageLedger(Base):
    __tablename__ = "usage_ledger"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    plan_code: Mapped[str] = mapped_column(String(32), nullable=False)
    trace_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    model: Mapped[str] = mapped_column(String(64), nullable=False)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cached_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    credits: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal(0), nullable=False
    )
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(14, 8), default=Decimal(0), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class Security(Base):
    """证券主表：低频变化，按日更新。"""

    __tablename__ = "securities"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    code: Mapped[str] = mapped_column(String(8), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    market: Mapped[str] = mapped_column(String(4), index=True, nullable=False)
    board: Mapped[str | None] = mapped_column(String(16), nullable=True)
    industry: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    industry_detail: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    main_business: Mapped[str | None] = mapped_column(Text, nullable=True)
    province: Mapped[str | None] = mapped_column(String(32), nullable=True)
    list_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="listed", nullable=False)
    is_st: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class TradingCalendar(Base):
    __tablename__ = "trading_calendar"

    exchange: Mapped[str] = mapped_column(String(4), primary_key=True)
    trade_date: Mapped[date] = mapped_column(Date, primary_key=True)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    prev_trade_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    next_trade_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class DailyQuote(Base):
    """日线行情：收盘后写入，历史事实不覆盖，只修正错误。"""

    __tablename__ = "daily_quotes"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    trade_date: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    open: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    high: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    low: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    close: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    pre_close: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    pct_chg: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    turnover_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    adj_factor: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="tushare", nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class DailyBasic(Base):
    """每日估值：收盘后写入。"""

    __tablename__ = "daily_basic"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    trade_date: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    total_mv: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    circ_mv: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    turnover_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    pe_ttm: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    pb: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="tushare", nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class FinancialReport(Base):
    """财务报告：按报告期与披露时间保存，供时点快照使用。"""

    __tablename__ = "financial_reports"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    report_period: Mapped[date] = mapped_column(Date, primary_key=True)
    report_type: Mapped[str] = mapped_column(String(8), primary_key=True)
    revision_no: Mapped[int] = mapped_column(
        Integer, primary_key=True, default=1
    )
    announce_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    revenue: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    net_profit: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    roe: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    revenue_yoy: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    net_profit_yoy: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    source: Mapped[str] = mapped_column(
        String(16), default="eastmoney", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class Announcement(Base):
    """公告元数据：只存标题、时间与原文链接，不镜像全文。"""

    __tablename__ = "announcements"
    __table_args__ = (
        UniqueConstraint("source", "source_url", name="uq_ann_source_url"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    announce_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True, nullable=False
    )
    source: Mapped[str] = mapped_column(
        String(32), default="cninfo", nullable=False
    )
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class IndexQuote(Base):
    """指数最新行情：上证、深证、沪深 300。"""

    __tablename__ = "index_quotes"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(32), nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    pct_chg: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="sina", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class MinuteQuote(Base):
    """分钟 K 线：按需拉取，保留最近 N 天。"""

    __tablename__ = "minute_quotes"

    trade_date: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    symbol: Mapped[str] = mapped_column(String(16), primary_key=True, index=True)
    period: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    bar_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True, index=True
    )
    open: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    high: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    low: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    close: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="sina", nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class PriceAlert(Base):
    """价格/涨跌幅提醒，由分钟轮询 worker 检查触发。"""

    __tablename__ = "price_alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    symbol: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    condition: Mapped[str] = mapped_column(String(32), nullable=False)
    threshold: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    triggered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class SavedQuery(Base):
    __tablename__ = "saved_queries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    dsl: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    last_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class Watchlist(Base):
    __tablename__ = "watchlists"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), default="默认分组", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class WatchlistItem(Base):
    __tablename__ = "watchlist_items"

    watchlist_id: Mapped[str] = mapped_column(
        ForeignKey("watchlists.id", ondelete="CASCADE"), primary_key=True
    )
    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class StockDailySnapshot(Base):
    """日终选股快照：每日收盘后由 ETL 重建，查询只读这一张表。"""

    __tablename__ = "stock_daily_snapshot"

    trade_date: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(String(36), nullable=False)
    market: Mapped[str] = mapped_column(String(4), nullable=False)
    board: Mapped[str | None] = mapped_column(String(16), nullable=True)
    industry: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    trade_status: Mapped[str] = mapped_column(
        String(16), default="trading", nullable=False
    )
    is_st: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    price_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    close: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    pct_chg: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    ret_5d: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    ret_20d: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    ret_60d: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    amplitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    volume_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    high_120d: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4), nullable=True
    )
    low_120d: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4), nullable=True
    )
    avg_amount_20d: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    margin_balance: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    margin_net_buy: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    margin_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    northbound_hold_market_cap: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    northbound_hold_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    northbound_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    holder_num: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    holder_num_change_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    holder_num_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    dividend_yield: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    pledge_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    next_unlock_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    next_unlock_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    total_mv: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    circ_mv: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    turnover_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    pe_ttm: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    pb: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    roe: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    revenue_yoy: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    net_profit_yoy: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    missing_fields: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    source: Mapped[str] = mapped_column(String(16), default="tushare", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class IntradaySnapshot(Base):
    """盘中最新快照：每个交易日只保留每个证券的最新状态。"""

    __tablename__ = "intraday_snapshot"

    trade_date: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    price_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    latest_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    pre_close: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    pct_chg: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    quote_level: Mapped[str] = mapped_column(
        String(16), default="minute", nullable=False
    )
    source: Mapped[str] = mapped_column(String(16), default="tushare", nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class MarginDetail(Base):
    """融资融券个股明细：交易所每日收盘后披露。"""

    __tablename__ = "margin_details"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    trade_date: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    market_name: Mapped[str | None] = mapped_column(String(32), nullable=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    financing_balance: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    securities_balance: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    total_balance: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    financing_buy: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    financing_repay: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    financing_net_buy: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    securities_balance_volume: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )
    securities_sell_volume: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )
    securities_repay_volume: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )
    securities_net_sell: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )
    financing_balance_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    close: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    pct_chg: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    source: Mapped[str] = mapped_column(
        String(16), default="eastmoney", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class NorthboundFlow(Base):
    """沪深港通每日成交与资金流；北向净买入 2024 年后未披露，字段可空。"""

    __tablename__ = "northbound_flows"

    trade_date: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    mutual_type: Mapped[str] = mapped_column(String(8), primary_key=True)
    name: Mapped[str] = mapped_column(String(32), nullable=False)
    net_buy_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    buy_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    sell_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    turnover_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    index_close: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4), nullable=True
    )
    index_change_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    source: Mapped[str] = mapped_column(
        String(16), default="eastmoney", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class NorthboundHolding(Base):
    """北向持股：按披露日保存每股持股数量、市值和占比。"""

    __tablename__ = "northbound_holdings"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    trade_date: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    hold_shares: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    hold_market_cap: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    hold_shares_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    free_shares_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    source: Mapped[str] = mapped_column(
        String(16), default="eastmoney", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class DragonTigerDetail(Base):
    """龙虎榜个股日汇总：买卖金额、净额和上榜原因。"""

    __tablename__ = "dragon_tiger_details"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    trade_date: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    close: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    pct_chg: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    turnover_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    buy_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    sell_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    net_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    deal_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    deal_amount_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    market: Mapped[str | None] = mapped_column(String(16), nullable=True)
    source: Mapped[str] = mapped_column(
        String(16), default="eastmoney", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class DragonTigerSeat(Base):
    """龙虎榜买卖席位：每个上榜股票保留买/卖前 5 个营业部。"""

    __tablename__ = "dragon_tiger_seats"

    seat_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    side: Mapped[str] = mapped_column(String(8), nullable=False)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    department: Mapped[str] = mapped_column(String(128), nullable=False)
    buy_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    sell_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    net_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(
        String(16), default="eastmoney", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class BlockTrade(Base):
    """大宗交易明细：同一股票同一天可能有多笔，用交易键去重。"""

    __tablename__ = "block_trades"

    trade_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    deal_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4), nullable=True
    )
    premium_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    deal_volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    deal_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    close: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    pct_chg: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    buyer_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    seller_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source: Mapped[str] = mapped_column(
        String(16), default="eastmoney", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class ShareholderCount(Base):
    """股东户数：每只股票保留最近一次披露。"""

    __tablename__ = "shareholder_counts"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    end_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    holder_num: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    prev_holder_num: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )
    holder_num_change: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )
    holder_num_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    avg_market_cap: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    avg_hold_num: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    notice_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source: Mapped[str] = mapped_column(
        String(16), default="eastmoney", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class DividendPlan(Base):
    """分红送转方案：按报告期和公告日保存。"""

    __tablename__ = "dividend_plans"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    report_period: Mapped[date] = mapped_column(Date, primary_key=True)
    plan_notice_date: Mapped[date] = mapped_column(
        Date, primary_key=True, index=True
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    equity_record_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    ex_dividend_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    pretax_bonus_per10: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4), nullable=True
    )
    bonus_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    transfer_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    dividend_yield: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    progress: Mapped[str | None] = mapped_column(String(64), nullable=True)
    plan_profile: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source: Mapped[str] = mapped_column(
        String(16), default="eastmoney", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class UnlockEvent(Base):
    """限售解禁事件：一只股票同一解禁日可能有多批。"""

    __tablename__ = "unlock_events"

    event_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    free_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    batch_holder_num: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    free_shares: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    lift_market_cap: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    free_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    total_shares_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    free_shares_type: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    source: Mapped[str] = mapped_column(
        String(16), default="eastmoney", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class PledgeSnapshot(Base):
    """股权质押：按披露日保存质押比例和市值。"""

    __tablename__ = "pledge_snapshots"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    trade_date: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    pledge_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    pledge_market_cap: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    repurchase_balance: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    pledge_deal_num: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    industry: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source: Mapped[str] = mapped_column(
        String(16), default="eastmoney", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class EtfSnapshot(Base):
    """ETF 最新行情快照。"""

    __tablename__ = "etf_snapshots"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    trade_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    pct_chg: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    turnover_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    total_mv: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    fund_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    source: Mapped[str] = mapped_column(
        String(16), default="sina", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class ReitSnapshot(Base):
    """公募 REITs 最新行情快照。"""

    __tablename__ = "reit_snapshots"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    trade_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    pct_chg: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    fund_scale: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    asset_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    exchange: Mapped[str | None] = mapped_column(String(4), nullable=True)
    source: Mapped[str] = mapped_column(
        String(16), default="sina", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class ConvertibleBondSnapshot(Base):
    """可转债最新行情与发行要素。"""

    __tablename__ = "convertible_bond_snapshots"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    trade_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    pct_chg: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    conversion_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4), nullable=True
    )
    conversion_premium_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    underlying_symbol: Mapped[str | None] = mapped_column(
        String(16), nullable=True
    )
    underlying_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    rating: Mapped[str | None] = mapped_column(String(16), nullable=True)
    issue_scale: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    expire_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source: Mapped[str] = mapped_column(
        String(16), default="eastmoney", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class IndustryFundFlow(Base):
    """行业资金流：新浪行业板块的当日资金净流入与领涨股。"""

    __tablename__ = "industry_fund_flows"

    trade_date: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    category: Mapped[str] = mapped_column(String(32), primary_key=True)
    flow_type: Mapped[str] = mapped_column(
        String(8), primary_key=True, default="broad", nullable=False
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    avg_pct_chg: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    in_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    out_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    net_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    net_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    turnover: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 4), nullable=True
    )
    leader_symbol: Mapped[str | None] = mapped_column(
        String(16), nullable=True
    )
    leader_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    leader_pct_chg: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    leader_net_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4), nullable=True
    )
    source: Mapped[str] = mapped_column(
        String(16), default="sina", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class DataSyncBatch(Base):
    __tablename__ = "data_sync_batches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    dataset: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    trade_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="running", nullable=False)
    rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
