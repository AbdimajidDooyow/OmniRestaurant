import { useState } from "react";
import { Clock3 } from "lucide-react";
import { useRows } from "./data";
import { Action, Badge, Title } from "./shared";
export default function Kitchen() {
  const [filter, set] = useState("");
  const tickets =
    useRows("tickets", {
      active: "true",
      ...(filter ? { status: filter } : {}),
    }).data || [];
  return (
    <>
      <Title
        name="Kitchen display"
        description="Live tickets from the dining room, refreshed every 10 seconds."
      >
        <select
          aria-label="Ticket status"
          value={filter}
          onChange={(e) => set(e.target.value)}
        >
          <option value="">All stations</option>
          {["QUEUED", "PREPARING", "READY"].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </Title>
      <div className="board">
        {["QUEUED", "PREPARING", "READY"]
          .filter((s) => !filter || s === filter)
          .map((s) => {
            const rows = tickets.filter((t) => t.status === s);
            return (
              <section key={s}>
                <header>
                  <Badge value={s} />
                  <b>{rows.length}</b>
                </header>
                {!rows.length && <p className="empty">No tickets</p>}
                {rows.map((t) => (
                  <article className="ticket" key={t.id}>
                    <small>Order #{t.order}</small>
                    <h2>{t.details.table_name}</h2>
                    <p>
                      <Clock3 size={14} />{" "}
                      {Math.max(
                        0,
                        Math.floor(
                          ((t.ready_at ? Date.parse(t.ready_at) : Date.now()) -
                            Date.parse(t.started_at || t.created_at)) /
                            60000,
                        ),
                      )}{" "}
                      min
                    </p>
                    {t.details.lines.map((l) => (
                      <div className="ticketline" key={l.id}>
                        <b>
                          {l.quantity} × {l.label}
                        </b>
                        <small>
                          {[...l.modifiers.map((m) => m.label), l.notes]
                            .filter(Boolean)
                            .join(" · ")}
                        </small>
                      </div>
                    ))}
                    {s !== "READY" && (
                      <Action
                        label={
                          s === "QUEUED" ? "Start preparation" : "Mark ready"
                        }
                        command={s === "QUEUED" ? "prepare" : "ready"}
                        data={{ order: t.order }}
                      />
                    )}
                  </article>
                ))}
              </section>
            );
          })}
      </div>
    </>
  );
}
