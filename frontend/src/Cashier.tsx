import { useState } from "react";
import {
  money,
  useCollectionPage,
  useRows,
  useWrite,
  when,
  type Row,
} from "./data";
import {
  Badge,
  Button,
  Dialog,
  Grid,
  Input,
  Panel,
  Select,
  Stats,
  Submit,
  Title,
} from "./shared";
function Split({ order, close }: { order: Row; close: () => void }) {
  const [mode, set] = useState("full"),
    write = useWrite();
  return (
    <Dialog title={"Generate bills · " + order.table_name} close={close}>
      <Submit
        done={close}
        label="Generate bills"
        run={(f) => {
          const groups: Record<string, number[]> = {};
          if (mode === "items")
            for (const l of order.lines) {
              const group = String(f.get("line" + l.id));
              (groups[group] ??= []).push(l.id);
            }
          return write("actions/split/", {
            order: order.id,
            mode,
            groups: Object.values(groups),
            discount: f.get("discount"),
            discount_type: f.get("type"),
            ...(mode === "equal" ? { count: f.get("count") } : {}),
          });
        }}
      >
        <label>
          Split method
          <select value={mode} onChange={(e) => set(e.target.value)}>
            <option value="full">One bill</option>
            <option value="equal">Equal shares</option>
            <option value="items">By item</option>
          </select>
        </label>
        {mode === "equal" && (
          <Input
            label="Number of bills"
            name="count"
            type="number"
            value={2}
            min={2}
            max={50}
          />
        )}
        {mode === "items" &&
          order.lines.map((l, i) => (
            <Input
              key={l.id}
              label={l.label + " · bill number"}
              name={"line" + l.id}
              type="number"
              value={Math.min(i + 1, 50)}
              min={1}
              max={50}
            />
          ))}
        <Select
          label="Discount type"
          name="type"
          options={[
            ["fixed", "Fixed amount"],
            ["percent", "Percentage"],
          ]}
        />
        <Input
          type="number"
          name="discount"
          label="Discount"
          min={0}
          step="0.01"
          value={0}
        />
      </Submit>
    </Dialog>
  );
}
function Payment({ bill, close }: { bill: Row; close: () => void }) {
  const write = useWrite(),
    [reference] = useState(() => crypto.randomUUID()),
    balance = (Number(bill.total) - Number(bill.paid)).toFixed(2),
    [method, setMethod] = useState("cash"),
    [amount, setAmount] = useState(balance),
    [tendered, setTendered] = useState(balance);
  return (
    <Dialog title={"Payment · bill #" + bill.id} close={close}>
      <p>
        Outstanding balance <b>{money(balance)}</b>
      </p>
      <Submit
        done={close}
        label="Confirm simulated payment"
        run={(f) =>
          write("actions/pay/", {
            bill: bill.id,
            reference,
            amount: f.get("amount"),
            method,
            ...(method === "cash" ? { tendered: f.get("tendered") } : {}),
          })
        }
      >
        <label>
          Amount
          <input
            name="amount"
            type="number"
            required
            value={amount}
            max={Number(balance)}
            min={0.01}
            step="0.01"
            onChange={(e) => {
              if (tendered === amount) setTendered(e.target.value);
              setAmount(e.target.value);
            }}
          />
        </label>
        <label>
          Payment method
          <select value={method} onChange={(e) => setMethod(e.target.value)}>
            <option value="cash">Cash</option>
            <option value="card">Card</option>
            <option value="mobile">Mobile</option>
          </select>
        </label>
        {method === "cash" ? (
          <>
            <label>
              Cash received
              <input
                name="tendered"
                type="number"
                required
                value={tendered}
                min={Math.max(0.01, Number(amount))}
                max={9999999999.99}
                step="0.01"
                onChange={(e) => setTendered(e.target.value)}
              />
            </label>
            <p>
              Change due{" "}
              <b>{money(Math.max(0, Number(tendered) - Number(amount)))}</b>
            </p>
          </>
        ) : (
          <p>
            {method === "card"
              ? "Simulated card terminal"
              : "Simulated mobile wallet"}{" "}
            payment.
          </p>
        )}
      </Submit>
    </Dialog>
  );
}

function Receipts({ bill, close }: { bill: Row; close: () => void }) {
  const payments = useCollectionPage("payments", "", { bill: String(bill.id) });
  return (
    <Dialog title={`Payment receipts · bill #${bill.id}`} close={close}>
      <p>{bill.table_name} · Simulated payments</p>
      {payments.rows.map((payment) => (
        <article className="ticket" key={payment.id}>
          <h3>
            {money(payment.amount)} · {payment.method}
          </h3>
          <p>{when(payment.created_at)}</p>
          <p style={{ overflowWrap: "anywhere" }}>
            Reference {payment.reference}
          </p>
          {payment.tendered !== null && (
            <p>
              Cash received {money(payment.tendered)} · Change{" "}
              {money(payment.change ?? "0")}
            </p>
          )}
        </article>
      ))}
      {payments.navigation.pending && <p role="status">Loading receipts…</p>}
      {!payments.navigation.pending && !payments.rows.length && (
        <p>No payment receipts on this page.</p>
      )}
      {(payments.navigation.page > 1 || payments.navigation.hasNext) && (
        <div className="actions">
          <Button
            disabled={
              payments.navigation.page === 1 || payments.navigation.pending
            }
            onClick={() =>
              payments.navigation.change(payments.navigation.page - 1)
            }
          >
            Previous
          </Button>
          <Button
            disabled={
              !payments.navigation.hasNext || payments.navigation.pending
            }
            onClick={() =>
              payments.navigation.change(payments.navigation.page + 1)
            }
          >
            Next
          </Button>
        </div>
      )}
    </Dialog>
  );
}
export default function Cashier() {
  const [history, set] = useState(false);
  const orders = useRows("orders", { status: "SERVED" }).data || [],
    bills = useRows("bills", history ? {} : { outstanding: "true" }).data || [],
    served = orders.filter(
      (o) => o.status === "SERVED" && !bills.some((b) => b.order === o.id),
    );
  const [split, setSplit] = useState<Row>(),
    [pay, setPay] = useState<Row>(),
    [receipt, setReceipt] = useState<Row>();
  return (
    <>
      <Title
        name="Cashier"
        description="Split checks, record simulated payments and close out service."
      />
      <Stats
        values={[
          ["Awaiting billing", served.length],
          ["Open bills", bills.filter((b) => b.status !== "PAID").length],
          [
            "Outstanding balance",
            money(
              bills.reduce((v, b) => v + Number(b.total) - Number(b.paid), 0),
            ),
          ],
        ]}
      />
      <Panel title="Ready for billing">
        <Grid
          headers={["Order", "Table", "Subtotal", "Action"]}
          rows={served.map((o) => [
            "#" + o.id,
            o.table_name,
            money(
              o.lines.reduce(
                (v, l) => v + Number(l.unit_price) * l.quantity,
                0,
              ),
            ),
            <Button key="split" variant="outline" onClick={() => setSplit(o)}>
              Generate bills
            </Button>,
          ])}
        />
      </Panel>
      <Panel
        title="Guest bills"
        aside={
          <label className="check">
            <input
              type="checkbox"
              checked={history}
              onChange={(e) => set(e.target.checked)}
            />
            Include paid
          </label>
        }
      >
        <Grid
          headers={[
            "Bill",
            "Table",
            "Subtotal",
            "Discount",
            "Tax",
            "Total",
            "Balance",
            "Status",
            "Action",
          ]}
          rows={bills
            .filter((b) => history || b.status !== "PAID")
            .map((b) => [
              "#" + b.id,
              b.table_name,
              money(b.subtotal),
              money(b.discount),
              money(b.tax),
              money(b.total),
              money(Number(b.total) - Number(b.paid)),
              <Badge key="status" value={b.status} />,
              <div className="actions" key="actions">
                {b.status !== "PAID" && (
                  <Button variant="outline" onClick={() => setPay(b)}>
                    Take payment
                  </Button>
                )}
                {Number(b.paid) > 0 && (
                  <Button variant="outline" onClick={() => setReceipt(b)}>
                    Receipts
                  </Button>
                )}
              </div>,
            ])}
        />
      </Panel>
      {split && <Split order={split} close={() => setSplit(undefined)} />}{" "}
      {pay && <Payment bill={pay} close={() => setPay(undefined)} />}
      {receipt && (
        <Receipts bill={receipt} close={() => setReceipt(undefined)} />
      )}
    </>
  );
}
