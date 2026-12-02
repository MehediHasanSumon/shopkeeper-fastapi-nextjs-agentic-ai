export type TrendDirection = "up" | "down" | "neutral";

export type StatIconName =
  | "messages"
  | "clock"
  | "check"
  | "dollar"
  | "users"
  | "cpu"
  | "activity"
  | "trending";

export interface StatCardItem {
  id: string;
  label: string;
  value: string;
  change: string;
  trend: TrendDirection;
  comparison?: string;
  icon?: StatIconName;
  sparkline?: number[];
}

export interface StatGridWidgetSpec {
  id: string;
  type: "stat-grid";
  pinned?: boolean;
  title?: string;
  subtitle?: string;
  columns?: 2 | 3 | 4;
  items: StatCardItem[];
}

export interface ChartDataPoint {
  label: string;
  primary: number;
  secondary?: number;
}

export interface ChartWidgetSpec {
  id: string;
  type: "chart";
  pinned?: boolean;
  title: string;
  subtitle?: string;
  variant: "area" | "bar";
  allowVariantSwitch?: boolean;
  primaryLabel: string;
  secondaryLabel?: string;
  valuePrefix?: string;
  valueSuffix?: string;
  data: ChartDataPoint[];
  timeframes?: Record<string, ChartDataPoint[]>;
}

export interface DonutSlice {
  id: string;
  label: string;
  value: number;
  color: string;
}

export interface DonutWidgetSpec {
  id: string;
  type: "donut";
  pinned?: boolean;
  title: string;
  subtitle?: string;
  centerLabel: string;
  centerValue: string;
  unit?: string;
  slices: DonutSlice[];
}

export type TableColumnFormat =
  | "text"
  | "mono"
  | "currency"
  | "number"
  | "badge"
  | "progress";

export interface TableColumn {
  key: string;
  label: string;
  format?: TableColumnFormat;
  align?: "left" | "right" | "center";
  sortable?: boolean;
}

export type TableRowValue = string | number;

export interface TableRow {
  id: string;
  [key: string]: TableRowValue;
}

export interface DataTableWidgetSpec {
  id: string;
  type: "table";
  pinned?: boolean;
  title: string;
  subtitle?: string;
  searchable?: boolean;
  columns: TableColumn[];
  rows: TableRow[];
  statusFilterKey?: string;
}

export interface ProgressListItem {
  id: string;
  label: string;
  sublabel?: string;
  value: number;
  maxValue: number;
  displayValue: string;
  color?: string;
}

export interface ProgressListWidgetSpec {
  id: string;
  type: "progress-list";
  pinned?: boolean;
  title: string;
  subtitle?: string;
  items: ProgressListItem[];
}

export type InsightTone = "info" | "success" | "warning";

export interface InsightWidgetSpec {
  id: string;
  type: "insight";
  pinned?: boolean;
  title: string;
  summary: string;
  tone: InsightTone;
  badge?: string;
  highlights: string[];
  actionLabel?: string;
  actionPrompt?: string;
}

export type WidgetSpec =
  | StatGridWidgetSpec
  | ChartWidgetSpec
  | DonutWidgetSpec
  | DataTableWidgetSpec
  | ProgressListWidgetSpec
  | InsightWidgetSpec;

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  widgets?: WidgetSpec[];
  toolsUsed?: string[];
  renderedWidgetCount?: number;
}

export interface ChatThread {
  id: string;
  title: string;
  updatedAt: string;
  messages: ChatMessage[];
}
