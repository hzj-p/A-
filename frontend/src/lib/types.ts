export interface StockRow {
  symbol: string;
  code: string;
  name: string;
  market: string;
  board: string;
  industry?: string | null;
  is_st: boolean;
  trade_status: string;
  latest_price: number;
  pct_chg: number;
  amount: number;
  turnover_rate: number;
  total_mv: number;
  pe_ttm: number | null;
  pb: number | null;
  roe: number | null;
  revenue_yoy: number | null;
  net_profit_yoy: number | null;
  ret_5d?: number | null;
  ret_20d?: number | null;
  ret_60d?: number | null;
  amplitude?: number | null;
  volume_ratio?: number | null;
  high_120d?: number | null;
  low_120d?: number | null;
  avg_amount_20d?: number | null;
  margin_balance?: number | null;
  margin_net_buy?: number | null;
  northbound_hold_market_cap?: number | null;
  northbound_hold_ratio?: number | null;
  holder_num?: number | null;
  holder_num_change_ratio?: number | null;
  holder_num_date?: string | null;
  dividend_yield?: number | null;
  pledge_ratio?: number | null;
  next_unlock_date?: string | null;
  next_unlock_ratio?: number | null;
  price_time?: string;
  quote_level?: string;
  source?: string;
}

export interface RankingResponse {
  trade_date: string;
  mode: "eod" | "intraday";
  quote_level: string;
  price_time: string;
  source: string;
  total: number;
  rows: StockRow[];
  warnings: string[];
}

export interface IndexRow {
  code: string;
  name: string;
  price: number;
  pct_chg: number;
  amount: number;
}

export interface MarketOverview {
  trade_date: string;
  quote_level: string;
  indices: IndexRow[];
  breadth: {
    advances: number;
    declines: number;
    flats: number;
    total: number;
  };
  note: string;
}

export interface UsageSummary {
  plan: {
    code: string;
    name: string;
    daily_credits: number;
    monthly_credits: number | null;
    allowed_models: string[];
  };
  daily_used: number;
  daily_remaining: number;
  monthly_used: number;
  monthly_remaining: number | null;
  daily_reset_on: string;
  monthly_reset_on: string;
}

export interface MeResponse {
  user_id: string;
  phone: string;
  usage: UsageSummary;
}

export interface Plan {
  intent?: string;
  trade_date?: string;
  filters?: Array<{ field: string; op: string; value: unknown }>;
  sort?: Array<{ field: string; direction: string }>;
  limit?: number;
}

export interface Citation {
  type: string;
  source: string;
  trade_date: string;
  quote_level?: string;
  url?: string;
}

export interface PriceAlertItem {
  id: string;
  symbol: string;
  name: string;
  condition:
    | "price_above"
    | "price_below"
    | "pct_chg_above"
    | "pct_chg_below";
  threshold: number;
  enabled: boolean;
  triggered_at: string | null;
  last_checked_at: string | null;
  created_at: string;
}

export interface SectorTopItem {
  symbol: string;
  name: string;
  latest_price: number | null;
  pct_chg: number | null;
  total_mv: number | null;
}

export interface SectorItem {
  board: string;
  count: number;
  advances: number;
  declines: number;
  flats: number;
  avg_pct_chg: number | null;
  amount: number;
  total_mv: number;
  top: SectorTopItem[];
}

export interface SectorResponse {
  trade_date: string;
  items: SectorItem[];
}

export interface IndustryItem extends Omit<SectorItem, "board"> {
  industry: string;
}

export interface IndustryResponse {
  trade_date: string;
  items: IndustryItem[];
}

export interface ComparePoint {
  date: string;
  value: number;
}

export interface CompareStock {
  symbol: string;
  name: string;
  latest_price: number | null;
  pct_chg: number | null;
  pe_ttm: number | null;
  pb: number | null;
  roe: number | null;
  revenue_yoy: number | null;
  net_profit_yoy: number | null;
  total_mv: number | null;
  series: ComparePoint[];
}

export interface CompareResponse {
  trade_date: string;
  days: number;
  adjust: "none" | "qfq" | "hfq";
  stocks: CompareStock[];
  missing: string[];
}

export interface KlineBar {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  amount: number;
}

export interface KlineResponse {
  symbol: string;
  period: string;
  adjust: string;
  trade_date: string;
  source: string;
  bars: KlineBar[];
}

export interface Announcement {
  id: string;
  symbol: string;
  title: string;
  announce_time: string;
  source: string;
  source_url: string;
}

export interface FinancialSummary {
  symbol?: string;
  report_period: string;
  announce_date?: string;
  roe: number | null;
  revenue_yoy: number | null;
  net_profit_yoy: number | null;
  pe_ttm?: number | null;
  pb?: number | null;
}

export interface PeerStock {
  symbol: string;
  name: string;
  latest_price: number | null;
  pct_chg: number | null;
  total_mv: number | null;
  pe_ttm: number | null;
}

export interface StockMargin {
  trade_date: string | null;
  financing_balance: number | null;
  securities_balance: number | null;
  total_balance: number | null;
  financing_buy: number | null;
  financing_repay: number | null;
  financing_net_buy: number | null;
  financing_balance_ratio: number | null;
}

export interface StockNorthbound {
  trade_date: string | null;
  hold_shares: number | null;
  hold_market_cap: number | null;
  hold_shares_ratio: number | null;
  free_shares_ratio: number | null;
}

export interface StockProfile extends StockRow {
  trade_date: string;
  industry_detail?: string | null;
  main_business?: string | null;
  province?: string | null;
  financials: FinancialSummary;
  announcements: Announcement[];
  industry_peers: PeerStock[];
  margin: StockMargin;
  northbound: StockNorthbound;
  shareholder: {
    end_date: string | null;
    holder_num: number | null;
    prev_holder_num: number | null;
    holder_num_change: number | null;
    holder_num_ratio: number | null;
    avg_market_cap: number | null;
    notice_date: string | null;
  };
  dragon_tiger: Array<{
    trade_date: string;
    net_amount: number | null;
    buy_amount: number | null;
    sell_amount: number | null;
    deal_amount: number | null;
    pct_chg: number | null;
    explanation: string | null;
  }>;
  dragon_tiger_seats: Array<{
    trade_date: string;
    side: "buy" | "sell";
    rank: number;
    department: string;
    buy_amount: number | null;
    sell_amount: number | null;
    net_amount: number | null;
  }>;
  block_trades: Array<{
    trade_date: string;
    deal_price: number | null;
    premium_ratio: number | null;
    deal_volume: number | null;
    deal_amount: number | null;
    buyer_name: string | null;
    seller_name: string | null;
  }>;
  dividends: Array<{
    report_period: string;
    plan_notice_date: string;
    ex_dividend_date: string | null;
    pretax_bonus_per10: number | null;
    bonus_ratio: number | null;
    transfer_ratio: number | null;
    dividend_yield: number | null;
    progress: string | null;
    plan_profile: string | null;
  }>;
  unlocks: Array<{
    free_date: string;
    batch_holder_num: number | null;
    free_shares: number | null;
    lift_market_cap: number | null;
    free_ratio: number | null;
    total_shares_ratio: number | null;
    free_shares_type: string | null;
  }>;
  pledge: {
    trade_date: string | null;
    pledge_ratio: number | null;
    pledge_market_cap: number | null;
    repurchase_balance: number | null;
    pledge_deal_num: number | null;
  };
}

export interface CapitalOverview {
  trade_date: string;
  northbound: {
    date: string;
    turnover: number | null;
    sh_turnover: number | null;
    sz_turnover: number | null;
    southbound_net: number | null;
    net_disclosed: boolean;
  } | null;
  margin: {
    date: string;
    count: number;
    financing_balance: number | null;
    securities_balance: number | null;
    total_balance: number | null;
    financing_net_buy: number | null;
  } | null;
  top_margin_net_buy: Array<{
    symbol: string;
    name: string;
    financing_balance: number | null;
    financing_net_buy: number | null;
    pct_chg: number | null;
  }>;
  history: Array<{
    trade_date: string;
    northbound_turnover: number | null;
    southbound_net: number | null;
  }>;
}

export interface DragonTigerResponse {
  trade_date: string;
  total: number;
  net_buy_total: number | null;
  rows: Array<{
    symbol: string;
    name: string;
    close: number | null;
    pct_chg: number | null;
    turnover_rate: number | null;
    buy_amount: number | null;
    sell_amount: number | null;
    net_amount: number | null;
    deal_amount: number | null;
    explanation: string | null;
  }>;
}

export interface BlockTradesResponse {
  trade_date: string;
  total: number;
  deal_amount_total: number | null;
  rows: Array<{
    symbol: string;
    name: string;
    deal_price: number | null;
    premium_ratio: number | null;
    deal_volume: number | null;
    deal_amount: number | null;
    close: number | null;
    pct_chg: number | null;
    buyer_name: string | null;
    seller_name: string | null;
  }>;
}

export interface ShareholdersResponse {
  end_date: string;
  items: Array<{
    symbol: string;
    name: string;
    end_date: string;
    holder_num: number | null;
    prev_holder_num: number | null;
    holder_num_change: number | null;
    holder_num_ratio: number | null;
    avg_market_cap: number | null;
    notice_date: string | null;
  }>;
}

export interface DividendsResponse {
  plan_date: string;
  rows: Array<{
    symbol: string;
    name: string;
    report_period: string;
    plan_notice_date: string;
    ex_dividend_date: string | null;
    pretax_bonus_per10: number | null;
    bonus_ratio: number | null;
    transfer_ratio: number | null;
    dividend_yield: number | null;
    progress: string | null;
    plan_profile: string | null;
  }>;
}

export interface UnlocksResponse {
  start: string;
  end: string;
  rows: Array<{
    symbol: string;
    name: string;
    free_date: string;
    batch_holder_num: number | null;
    free_shares: number | null;
    lift_market_cap: number | null;
    free_ratio: number | null;
    total_shares_ratio: number | null;
    free_shares_type: string | null;
  }>;
}

export interface PledgesResponse {
  trade_date: string;
  rows: Array<{
    symbol: string;
    name: string;
    pledge_ratio: number | null;
    pledge_market_cap: number | null;
    repurchase_balance: number | null;
    pledge_deal_num: number | null;
    industry: string | null;
  }>;
}

export interface InstrumentDetail {
  kind: "etf" | "reit" | "bond";
  symbol: string;
  name: string;
  price: number | null;
  pct_chg: number | null;
  amount: number | null;
  volume: number | null;
  trade_date: string;
  turnover_rate?: number | null;
  total_mv?: number | null;
  fund_type?: string | null;
  fund_scale?: number | null;
  asset_type?: string | null;
  exchange?: string | null;
  conversion_price?: number | null;
  conversion_premium_ratio?: number | null;
  underlying_symbol?: string | null;
  underlying_name?: string | null;
  rating?: string | null;
  issue_scale?: number | null;
  expire_date?: string | null;
}

export interface EtfsResponse {
  count: number;
  total_amount: number | null;
  total_mv: number | null;
  rows: Array<{
    symbol: string;
    name: string;
    price: number | null;
    pct_chg: number | null;
    volume: number | null;
    amount: number | null;
    turnover_rate: number | null;
    total_mv: number | null;
    fund_type: string | null;
    trade_date: string;
  }>;
}

export interface ReitsResponse {
  count: number;
  rows: Array<{
    symbol: string;
    name: string;
    price: number | null;
    pct_chg: number | null;
    volume: number | null;
    amount: number | null;
    fund_scale: number | null;
    asset_type: string | null;
    exchange: string | null;
    trade_date: string;
  }>;
}

export interface ConvertibleBondsResponse {
  count: number;
  rows: Array<{
    symbol: string;
    name: string;
    price: number | null;
    pct_chg: number | null;
    volume: number | null;
    amount: number | null;
    conversion_price: number | null;
    conversion_premium_ratio: number | null;
    underlying_symbol: string | null;
    underlying_name: string | null;
    rating: string | null;
    issue_scale: number | null;
    expire_date: string | null;
    trade_date: string;
  }>;
}

export interface IndustryFundFlowResponse {
  trade_date: string;
  flow_type: string;
  total: number;
  net_inflow_total: number | null;
  net_outflow_total: number | null;
  rows: Array<{
    category: string;
    name: string;
    avg_pct_chg: number | null;
    in_amount: number | null;
    out_amount: number | null;
    net_amount: number | null;
    net_ratio: number | null;
    turnover: number | null;
    leader_symbol: string | null;
    leader_name: string | null;
    leader_pct_chg: number | null;
    leader_net_ratio: number | null;
  }>;
}

export interface FinancialHistory {
  symbol: string;
  rows: Array<{
    report_period: string;
    report_type: string;
    announce_date: string | null;
    revenue: number | null;
    net_profit: number | null;
    single_revenue: number | null;
    single_net_profit: number | null;
    roe: number | null;
    revenue_yoy: number | null;
    net_profit_yoy: number | null;
    revenue_qoq: number | null;
    net_profit_qoq: number | null;
  }>;
}

export interface ScreenerField {
  field: string;
  label: string;
  type: string;
  unit?: string;
  filterable: boolean;
  sortable: boolean;
}
