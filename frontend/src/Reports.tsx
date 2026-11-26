import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, money, useCollectionPage, when } from "./data";
import { Grid, Panel, Stats, Title } from "./shared";
type Report = {
  revenue: number;
  completed: number;
  average: number;
  daily: Record<string, number>;
  methods: Record<string, number>;
  popular: { label: string; quantity: number }[];
};
const businessDate = new Intl.DateTimeFormat("en-CA", {
  timeZone: "Africa/Mogadishu",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});
const day = (days: number) =>
  businessDate.format(new Date(Date.now() - 86400000 * days));
export default function Reports() {
  const [start, setStart] = useState(() => day(6)),
    [end, setEnd] = useState(() => day(0)),
    [today, setToday] = useState(() => day(0)),
    audit = useCollectionPage("audit");
  useEffect(() => {
    const timer = window.setInterval(() => setToday(day(0)), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const invalid =
    !start || !end
      ? "Select both report dates."
      : start > today || end > today
        ? "Choose dates through today in Mogadishu."
        : start > end || Date.parse(end) - Date.parse(start) > 365 * 86400000
          ? "Choose an ordered date range of up to 366 days."
          : "";
  const q = useQuery({
    queryKey: ["report", start, end],
    queryFn: () => api<Report>("reports/?start=" + start + "&end=" + end),
    enabled: !invalid,
  });
  const r = invalid ? undefined : q.data,
    days = Object.entries(r?.daily || {}).sort(),
    max = Math.max(1, ...days.map((d) => Number(d[1])));
  return (
    <>
      <Title
        name="Sales reports"
        description="Sales and settlement activity by Mogadishu business date (EAT)."
      />
      <div className="dates">
        <label>
          From
          <input
            type="date"
            value={start}
            max={end && end < today ? end : today}
            onChange={(e) => setStart(e.target.value)}
          />
        </label>
        <label>
          Through
          <input
            type="date"
            value={end}
            min={start}
            max={today}
            onChange={(e) => setEnd(e.target.value)}
          />
        </label>
      </div>
      {(invalid || q.error) && (
        <p role="alert">{invalid || q.error?.message}</p>
      )}
      {r ? (
        <>
          <Stats
            values={[
              ["Collected revenue", money(r.revenue)],
              ["Completed orders", r.completed],
              ["Average order value", money(r.average)],
            ]}
          />
          <Panel title="Daily sales">
            {!days.length && (
              <p className="empty">No payments in this period.</p>
            )}
            <div className="bars">
              {days.map(([d, v]) => (
                <div key={d}>
                  <span>{d}</span>
                  <i style={{ width: (Number(v) / max) * 60 + "%" }} />
                  <b>{money(v)}</b>
                </div>
              ))}
            </div>
          </Panel>
          <div className="columns">
            <Panel title="Popular dishes">
              <Grid
                headers={["Dish", "Servings"]}
                rows={r.popular.map((p) => [p.label, p.quantity])}
              />
            </Panel>
            <Panel title="Payment breakdown">
              <Grid
                headers={["Method", "Collected"]}
                rows={Object.entries(r.methods).map(([k, v]) => [k, money(v)])}
              />
            </Panel>
          </div>
        </>
      ) : !invalid && !q.error ? (
        <p>Loading report…</p>
      ) : null}
      <Panel title="Recent audit activity">
        <Grid
          headers={["Time", "Action", "Record", "Staff ID"]}
          navigation={audit.navigation}
          rows={audit.rows.map((a) => [
            when(a.created_at),
            a.action,
            a.target,
            a.actor,
          ])}
        />
      </Panel>
    </>
  );
}
