import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { useCollectionPage, useRows, useWrite, money, type Row } from "./data";
import {
  Action,
  Badge,
  Button,
  Dialog,
  Grid,
  Panel,
  Select,
  Stats,
  Submit,
  Title,
} from "./shared";
type Entry = {
  item: number;
  quantity: number;
  notes: string;
  modifiers: number[];
};
function Cart({ order, close }: { order?: Row; close: () => void }) {
  const items = useRows("items").data || [],
    options = useRows("options").data || [],
    modifiers = useRows("modifiers").data || [],
    sessions = useRows("sessions", { active: "true" }).data || [],
    tables = useRows("tables").data || [];
  const [query, search] = useState(""),
    [lines, setLines] = useState<Entry[]>(
      order?.lines.map((l) => ({
        ...l,
        modifiers: l.modifiers.map((m) => m.modifier),
      })) || [],
    ),
    write = useWrite();
  function change(i: number, patch: Partial<Entry>) {
    setLines(lines.map((l, j) => (j === i ? { ...l, ...patch } : l)));
  }
  return (
    <Dialog title={order ? "Edit draft" : "New order"} close={close}>
      <Submit
        done={close}
        label="Save draft"
        run={(f) => {
          if (!lines.length) throw Error("Add a dish to the order.");
          return write("actions/cart/", {
            order: order?.id,
            session: f.get("session") || order?.session,
            lines,
          });
        }}
      >
        {!order && (
          <Select
            label="Occupied table"
            name="session"
            options={sessions
              .filter((s) => s.active)
              .map((s) => [
                s.id,
                tables.find((t) => t.id === s.table)?.name + " · " + s.guest,
              ])}
          />
        )}
        <label>
          Find a dish
          <input
            type="search"
            value={query}
            onChange={(e) => search(e.target.value)}
            placeholder="Search menu"
          />
        </label>
        <div className="dishlist">
          {items
            .filter(
              (i) =>
                i.available &&
                i.name.toLowerCase().includes(query.toLowerCase()),
            )
            .map((i) => (
              <button
                type="button"
                key={i.id}
                onClick={() =>
                  setLines([
                    ...lines,
                    { item: i.id, quantity: 1, modifiers: [], notes: "" },
                  ])
                }
              >
                <span>{i.name}</span>
                <small>{money(i.price)}</small>
                <Plus size={14} />
              </button>
            ))}
        </div>
        <h3>Order cart</h3>
        {lines.map((l, i) => (
          <section className="cartline" key={i}>
            <div className="between">
              <b>{items.find((x) => x.id === l.item)?.name}</b>
              <button
                type="button"
                aria-label="Remove dish"
                onClick={() => setLines(lines.filter((_, j) => j !== i))}
              >
                <Trash2 size={16} />
              </button>
            </div>
            <label>
              Quantity
              <input
                type="number"
                required
                min={1}
                max={999}
                value={l.quantity || ""}
                onChange={(e) =>
                  change(i, { quantity: Number(e.target.value) })
                }
              />
            </label>
            <label>
              Kitchen note
              <input
                maxLength={300}
                value={l.notes}
                onChange={(e) => change(i, { notes: e.target.value })}
              />
            </label>
            {options
              .filter((o) => o.item === l.item)
              .map((o) => {
                const m = modifiers.find((x) => x.id === o.modifier);
                return (
                  <label className="check" key={o.id}>
                    <input
                      type="checkbox"
                      checked={l.modifiers.includes(o.modifier)}
                      onChange={(e) =>
                        change(i, {
                          modifiers: e.target.checked
                            ? [...l.modifiers, o.modifier]
                            : l.modifiers.filter((id) => id !== o.modifier),
                        })
                      }
                    />
                    {m?.name} +{money(m?.price || 0)}
                  </label>
                );
              })}
          </section>
        ))}
      </Submit>
    </Dialog>
  );
}
export default function Service() {
  const [history, setHistory] = useState(false);
  const [search, setSearch] = useState("");
  const normalized = search.trim().replace(/^#(?=\d+$)/, "");
  const scope: Record<string, string> = history
    ? {}
    : { active: "true", settled: "false" };
  const orders = useCollectionPage("orders", normalized, scope);
  const drafts = useCollectionPage("orders", "", { ...scope, status: "DRAFT" });
  const ready = useCollectionPage("orders", "", { ...scope, status: "READY" });
  const sessions = useRows("sessions", { active: "true" }).data || [],
    tables = useRows("tables").data || [];
  const [editing, set] = useState<Row | null | undefined>();
  const visibleOrders = orders.rows;
  return (
    <>
      <Title
        name="Table service"
        description="Take orders and follow each table through service."
      >
        <Button onClick={() => set(null)}>
          <Plus size={16} />
          New order
        </Button>
      </Title>
      <Stats
        values={[
          ["Occupied tables", sessions.filter((s) => s.active).length],
          ["Draft orders", drafts.count],
          ["Ready to serve", ready.count],
        ]}
      />
      <Panel title="Occupied tables">
        <div className="chips">
          {sessions
            .filter((s) => s.active)
            .map((s) => (
              <span key={s.id}>
                {tables.find((t) => t.id === s.table)?.name} · {s.guest} ·{" "}
                {s.party} guests
              </span>
            ))}
        </div>
      </Panel>
      <Panel
        title="Service orders"
        aside={
          <div className="actions">
            <input
              type="search"
              aria-label="Search orders"
              placeholder="Order ID, table, guest or dish"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
            <label className="check">
              <input
                type="checkbox"
                checked={history}
                onChange={(e) => setHistory(e.target.checked)}
              />
              Include settled
            </label>
          </div>
        }
      >
        <Grid
          headers={[
            "Order",
            "Table",
            "Dishes",
            "Subtotal",
            "Status",
            "Actions",
          ]}
          rowKeys={visibleOrders.map((order) => order.id)}
          navigation={orders.navigation}
          rows={visibleOrders.map((o) => [
            "#" + o.id,
            o.table_name,
            o.lines.map((l) => l.quantity + " × " + l.label).join(", "),
            money(
              o.lines.reduce(
                (v, l) => v + Number(l.unit_price) * l.quantity,
                0,
              ),
            ),
            <Badge key="status" value={o.status} />,
            <div key="actions" className="actions">
              {o.status === "DRAFT" && (
                <>
                  <Button variant="ghost" onClick={() => set(o)}>
                    Edit
                  </Button>
                  <Action
                    label="Send to kitchen"
                    command="confirm"
                    data={{ order: o.id }}
                  />
                </>
              )}
              {o.status === "READY" && (
                <Action
                  label="Mark served"
                  command="serve"
                  data={{ order: o.id }}
                />
              )}
            </div>,
          ])}
        />
      </Panel>
      {editing !== undefined && (
        <Cart order={editing || undefined} close={() => set(undefined)} />
      )}
    </>
  );
}
