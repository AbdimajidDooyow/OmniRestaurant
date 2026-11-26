import { useDeferredValue, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
export type Role = "host" | "waiter" | "kitchen" | "cashier" | "manager";
export type Me = {
  username: string;
  role: Role;
  restaurant: string;
  tax_rate: string;
};
export type Row = {
  id: number;
  name: string;
  status: string;
  table: number;
  capacity: number;
  zone: string;
  guest: string;
  party: number;
  active: boolean;
  archived_at: string | null;
  has_orders: boolean;
  start: string;
  end: string;
  session: number;
  category: number;
  price: string;
  available: boolean;
  stock: string;
  unit: string;
  low_threshold: string;
  ingredient: number;
  item: number;
  modifier: number;
  quantity: number;
  order: number;
  table_name: string;
  lines: Line[];
  details: Row;
  started_at: string;
  ready_at: string;
  created_at: string;
  subtotal: string;
  total: string;
  paid: string;
  tax: string;
  discount: string;
  action: string;
  target: string;
  actor: number;
  amount: string;
  method: string;
  reference: string;
  tendered: string | null;
  change: string | null;
};
export type Line = {
  id: number;
  item: number;
  label: string;
  unit_price: string;
  quantity: number;
  notes: string;
  modifiers: { modifier: number; label: string }[];
};
type Tokens = { access: string; refresh: string };
export const auth = () =>
  JSON.parse(sessionStorage.getItem("staff-tokens") || "null") as Tokens | null;
export const save = (t: Tokens) =>
  sessionStorage.setItem("staff-tokens", JSON.stringify(t));
export function clear() {
  sessionStorage.removeItem("staff-tokens");
  window.dispatchEvent(new Event("signed-out"));
}
let refreshing: Promise<string> | null = null;
async function refresh(t: Tokens) {
  const r = await fetch("/api/v1/auth/refresh/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh: t.refresh }),
  });
  if (!r.ok) {
    if (auth()?.refresh === t.refresh) clear();
    throw Error("Session expired. Please sign in again.");
  }
  const { access } = await r.json();
  if (auth()?.refresh !== t.refresh) throw Error("Session changed.");
  save({ ...t, access });
  return access as string;
}
function message(value: unknown): string {
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map(message).join(" ");
  if (value && typeof value === "object")
    return Object.entries(value)
      .map(
        ([k, v]) =>
          (["errors", "detail", "non_field_errors"].includes(k)
            ? ""
            : k + " — ") + message(v),
      )
      .join(" ");
  return "Request failed.";
}
class ApiError extends Error {
  readonly status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export async function api<T>(
  path: string,
  body?: unknown,
  method?: string,
): Promise<T> {
  const t = auth();
  const send = (token?: string) =>
    fetch("/api/v1/" + path, {
      method: method || (body ? "POST" : "GET"),
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
  let r = await send(t?.access);
  if (r.status === 401 && t && !path.startsWith("auth/login")) {
    refreshing ??= refresh(t).finally(() => {
      refreshing = null;
    });
    r = await send(await refreshing);
  }
  const data = await r.json().catch(() => ({ detail: "Service unavailable." }));
  if (!r.ok) throw new ApiError(message(data), r.status);
  return data;
}
type Collection = { results: Row[]; next: string | null; count: number };
function collectionPath(resource: string, filters: Record<string, string>) {
  return resource + "/?" + new URLSearchParams(filters).toString();
}

export function useCollectionPage(
  resource: string,
  search: string = "",
  filters: Record<string, string> = {},
) {
  const deferred = useDeferredValue(search);
  const path = collectionPath(resource, {
    ...filters,
    ...(deferred ? { search: deferred } : {}),
    page_size: "10",
  });
  const [position, setPosition] = useState({ path, page: 1 });
  const page = position.path === path ? position.page : 1;
  const query = useQuery({
    queryKey: ["collection", path, page],
    queryFn: async () => {
      try {
        return await api<Collection>(path + "&page=" + page);
      } catch (error) {
        if (page > 1 && error instanceof ApiError && error.status === 404) {
          return { results: [], next: null, count: 0 };
        }
        throw error;
      }
    },
    refetchInterval: 10000,
    throwOnError: true,
  });
  return {
    rows: query.data?.results || [],
    count: query.data?.count ?? 0,
    navigation: {
      page,
      pending: query.isPending,
      hasNext: !!query.data?.next,
      change: (target: number) => setPosition({ path, page: target }),
    },
  };
}

const noFilters: Record<string, string> = {};
export function useRows(resource: string, filters = noFilters) {
  const first = collectionPath(resource, filters);
  return useQuery({
    queryKey: ["rows", first],
    queryFn: async () => {
      const records: Row[] = [];
      let path = first;
      while (path) {
        const page = await api<Collection>(path);
        records.push(...page.results);
        path = page.next ? resource + "/" + new URL(page.next).search : "";
      }
      return records;
    },
    refetchInterval: 10000,
    throwOnError: true,
  });
}
export function useWrite() {
  const client = useQueryClient();
  return async (path: string, data: unknown, method?: string) => {
    const result = await api<{ id: number }>(path, data, method);
    await client.invalidateQueries();
    return result;
  };
}
export const money = (v: string | number) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(
    Number(v),
  );
export const when = (v: string) =>
  new Date(v).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
