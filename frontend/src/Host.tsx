import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Armchair, CalendarPlus, Users } from "lucide-react";
import {
  api,
  useCollectionPage,
  useRows,
  useWrite,
  when,
  type Row,
} from "./data";
import {
  Action,
  Badge,
  Button,
  Dialog,
  Grid,
  Input,
  Panel,
  Stats,
  Submit,
  Title,
} from "./shared";
function local(date: Date) {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}

type Window = {
  kind: "occupied" | "reservation";
  start: string;
  end: string | null;
};
type Availability = {
  table: number;
  available: boolean;
  capacity: number;
  capacity_ok: boolean;
  expected_start: string | null;
  occupied: Window | null;
  conflicts: Window[];
};

function windowLabel(window: Window) {
  const kind =
    window.kind === "occupied" ? "Active visit" : "Existing reservation";
  return `${kind}: ${when(window.start)} to ${window.end ? when(window.end) : "actual release (no reliable estimate)"}.`;
}

function AvailabilityDetails({ result }: { result: Availability }) {
  return (
    <>
      {!result.capacity_ok && <p>Seats at most {result.capacity} guests.</p>}
      {result.conflicts.map((conflict) => (
        <p key={conflict.kind + conflict.start}>{windowLabel(conflict)}</p>
      ))}
      {result.available && result.occupied && (
        <p>
          {windowLabel(result.occupied)} Seating still requires actual release.
        </p>
      )}
      {!result.available && result.expected_start && (
        <p>Next estimated start: {when(result.expected_start)}.</p>
      )}
    </>
  );
}

function BookingForm({
  tables,
  initialTable,
  booking,
  arrival,
  close,
}: {
  tables: Row[];
  initialTable: number;
  booking?: Row;
  arrival: number;
  close: () => void;
}) {
  const [table, setTable] = useState(initialTable);
  const [start, setStart] = useState(() =>
    local(new Date(booking?.start ?? arrival)),
  );
  const [end, setEnd] = useState(() =>
    local(new Date(booking?.end ?? arrival + 5400000)),
  );
  const [party, setParty] = useState(String(booking?.party ?? 2));
  const write = useWrite();
  const startAt = new Date(start);
  const endAt = new Date(end);
  const duration = (endAt.getTime() - startAt.getTime()) / 60000;
  const valid =
    duration > 0 &&
    endAt.getTime() > arrival &&
    Number.isInteger(Number(party)) &&
    Number(party) >= 1 &&
    Number(party) <= 500;
  const params = valid
    ? new URLSearchParams({
        start: startAt.toISOString(),
        end: endAt.toISOString(),
        party,
        ...(booking ? { reservation: String(booking.id) } : {}),
      }).toString()
    : "";
  const availability = useQuery({
    queryKey: ["table-availability", params],
    queryFn: () => api<Availability[]>("table-availability/?" + params),
    enabled: valid,
    refetchInterval: 10000,
  });
  const results = new Map(availability.data?.map((row) => [row.table, row]));
  const selected = results.get(table);
  const unavailable = tables.filter(
    (row) => results.get(row.id)?.available === false,
  );
  return (
    <Submit
      done={close}
      label="Save reservation"
      disabled={!valid || !selected?.available || availability.isError}
      run={async (form) => {
        try {
          await write("actions/reserve/", {
            table,
            guest: form.get("guest"),
            party,
            start: startAt.toISOString(),
            end: endAt.toISOString(),
            ...(booking ? { reservation: booking.id } : {}),
          });
        } catch (error) {
          void availability.refetch();
          throw error;
        }
      }}
    >
      <Input name="guest" label="Guest name" value={booking?.guest} />
      <label>
        Party size
        <input
          type="number"
          min={1}
          max={500}
          required
          value={party}
          onChange={(event) => setParty(event.target.value)}
        />
      </label>
      <label>
        Arrival
        <input
          type="datetime-local"
          required
          value={start}
          onChange={(event) => {
            const next = event.target.value;
            const time = new Date(next).getTime();
            if (Number.isFinite(time) && duration > 0)
              setEnd(local(new Date(time + duration * 60000)));
            setStart(next);
          }}
        />
      </label>
      <label>
        Departure
        <input
          type="datetime-local"
          required
          value={end}
          onChange={(event) => setEnd(event.target.value)}
        />
      </label>
      {duration > 0 && (
        <small>
          {Math.round(duration)} minutes · Times shown in your browser’s time
          zone
        </small>
      )}
      <label>
        Table
        <select
          required
          value={table}
          onChange={(event) => setTable(Number(event.target.value))}
        >
          <option value={0} disabled>
            Choose a table
          </option>
          {tables.map((row) => {
            const result = results.get(row.id);
            return (
              <option key={row.id} value={row.id} disabled={!result?.available}>
                {row.name} · {row.zone} · {row.capacity} seats
                {result && !result.available ? " · unavailable" : ""}
              </option>
            );
          })}
        </select>
      </label>
      {selected && <AvailabilityDetails result={selected} />}
      {!valid && (
        <small>
          Choose a valid time window ending in the future and enter the party
          size.
        </small>
      )}
      {valid && availability.isPending && (
        <p role="status">Checking table availability…</p>
      )}
      {availability.error && <p role="alert">{availability.error.message}</p>}
      {unavailable.length > 0 && (
        <details>
          <summary>Unavailable tables ({unavailable.length})</summary>
          {unavailable.map((row) => (
            <div className="cartline" key={row.id}>
              <b>
                {row.name} · {row.zone}
              </b>
              <AvailabilityDetails result={results.get(row.id)!} />
            </div>
          ))}
        </details>
      )}
    </Submit>
  );
}

export default function Host() {
  const tables = useRows("tables").data || [],
    visits = useRows("sessions", { active: "true" }).data || [];
  const [dialog, setDialog] = useState(""),
    [table, setTable] = useState(0),
    [booking, setBooking] = useState<Row>(),
    [query, setQuery] = useState(""),
    [zone, setZone] = useState(""),
    [status, setStatus] = useState("");
  const bookings = useCollectionPage(
    "reservations",
    query,
    status ? { status } : {},
  );
  const [arrival, setArrival] = useState(() => Date.now());
  const write = useWrite(),
    close = () => setDialog("");
  function show(mode: string, id?: number, row?: Row) {
    setArrival(Date.now());
    setBooking(row);
    setTable(id || tables.at(-1)?.id || 0);
    setDialog(mode);
  }
  const selected = tables.find((t) => t.id === table),
    visit = visits.find((v) => v.active && v.table === table);
  return (
    <>
      <Title
        name="Host stand"
        description="Manage arrivals, reservations and the dining room."
      >
        <Button onClick={() => show("Reservation")}>
          <CalendarPlus size={16} />
          New reservation
        </Button>
      </Title>
      <Stats
        values={[
          ["Dining tables", tables.length],
          ["Available", tables.filter((t) => t.status === "AVAILABLE").length],
          ["Occupied", visits.filter((v) => v.active).length],
          [
            "Seated guests",
            visits.filter((v) => v.active).reduce((v, s) => v + s.party, 0),
          ],
        ]}
      />
      <Panel
        title="Floor plan"
        aside={
          <select
            aria-label="Dining area"
            value={zone}
            onChange={(e) => setZone(e.target.value)}
          >
            <option value="">All areas</option>
            {[...new Set(tables.map((t) => t.zone))].map((z) => (
              <option key={z}>{z}</option>
            ))}
          </select>
        }
      >
        <div className="floor">
          {tables
            .filter((t) => !zone || t.zone === zone)
            .sort((a, b) => a.name.localeCompare(b.name))
            .map((t) => (
              <button
                key={t.id}
                className={"tile " + t.status.toLowerCase()}
                onClick={() => show("Table details", t.id)}
              >
                <span className="tilehead">
                  <Armchair size={18} />
                  <Badge value={t.status} />
                </span>
                <b>{t.name}</b>
                <small>
                  {t.zone} · {t.capacity} seats
                </small>
              </button>
            ))}
        </div>
      </Panel>
      <Panel
        title="Reservations"
        aside={
          <div className="actions">
            <select
              aria-label="Reservation status"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
            >
              <option value="">All statuses</option>
              {["PENDING", "CONFIRMED", "SEATED", "CANCELLED"].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
            <input
              aria-label="Search reservations"
              placeholder="Search guests or status"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
        }
      >
        <Grid
          headers={["Guest", "Table", "Arrival", "Party", "Status", "Actions"]}
          navigation={bookings.navigation}
          rowKeys={bookings.rows.map((booking) => booking.id)}
          rows={bookings.rows.map((b) => [
            b.guest,
            b.table_name,
            when(b.start),
            b.party,
            <Badge key="status" value={b.status} />,
            <div key="actions" className="actions">
              {["PENDING", "CONFIRMED"].includes(b.status) && (
                <>
                  <Button
                    variant="ghost"
                    onClick={() => show("Reservation", b.table, b)}
                  >
                    Edit
                  </Button>
                  <Action
                    label="Cancel"
                    command="cancel"
                    data={{ reservation: b.id }}
                  />
                  {b.status === "PENDING" ? (
                    <Action
                      label="Confirm booking"
                      command="accept"
                      data={{ reservation: b.id }}
                    />
                  ) : (
                    <Action
                      label="Seat guests"
                      command="seat"
                      data={{ reservation: b.id }}
                    />
                  )}
                </>
              )}
            </div>,
          ])}
        />
      </Panel>
      {dialog && (
        <Dialog
          title={dialog === "Table details" ? selected?.name || dialog : dialog}
          close={close}
        >
          {dialog === "Table details" ? (
            <>
              <p>
                {selected?.zone} · {selected?.capacity} seats
              </p>
              <Badge value={selected?.status || ""} />
              {visit && (
                <p>
                  <Users size={16} /> {visit.guest} · Party of {visit.party}
                </p>
              )}
              <div className="formend">
                {visit && !visit.has_orders && (
                  <Action
                    label="Release visit without orders"
                    command="release"
                    data={{ session: visit.id }}
                  />
                )}
                {selected?.status === "AVAILABLE" && (
                  <Button onClick={() => setDialog("Walk-in seating")}>
                    Seat walk-in
                  </Button>
                )}
                <Button
                  variant="outline"
                  onClick={() => setDialog("Reservation")}
                >
                  Reserve table
                </Button>
              </div>
            </>
          ) : dialog === "Reservation" ? (
            <BookingForm
              tables={tables}
              booking={booking}
              initialTable={table}
              arrival={arrival}
              close={close}
            />
          ) : (
            <Submit
              done={close}
              label="Seat guests"
              disabled={selected?.status !== "AVAILABLE"}
              run={(f) =>
                write("actions/seat/", { ...Object.fromEntries(f), table })
              }
            >
              <label>
                Table
                <select
                  required
                  value={table}
                  onChange={(event) => setTable(Number(event.target.value))}
                >
                  {tables.map((row) => (
                    <option
                      key={row.id}
                      value={row.id}
                      disabled={row.status !== "AVAILABLE"}
                    >
                      {row.name} · {row.zone} · {row.status.toLowerCase()}
                    </option>
                  ))}
                </select>
              </label>
              {selected?.status !== "AVAILABLE" && (
                <p>The selected table is no longer available for seating.</p>
              )}
              <Input name="guest" label="Guest name" value={booking?.guest} />
              <Input
                name="party"
                label="Party size"
                type="number"
                min={1}
                value={booking?.party || 2}
              />
              <Input
                name="duration_minutes"
                label="Expected visit (minutes)"
                type="number"
                min={1}
                max={1440}
                value={90}
              />
            </Submit>
          )}
        </Dialog>
      )}
    </>
  );
}
