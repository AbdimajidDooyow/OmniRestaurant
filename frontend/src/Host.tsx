import { useState } from "react";
import { Armchair, CalendarPlus, Users } from "lucide-react";
import { useCollectionPage, useRows, useWrite, when, type Row } from "./data";
import {
  Action,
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
function local(date: Date) {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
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
            tables.find((t) => t.id === b.table)?.name,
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
          ) : (
            <Submit
              done={close}
              label={
                dialog === "Reservation" ? "Save reservation" : "Seat guests"
              }
              run={(f) => {
                const values = Object.fromEntries(f);
                return write(
                  "actions/" +
                    (dialog === "Reservation" ? "reserve" : "seat") +
                    "/",
                  {
                    ...values,
                    ...(booking ? { reservation: booking.id } : {}),
                    ...(dialog === "Reservation"
                      ? {
                          start: new Date(String(values.start)).toISOString(),
                          end: new Date(String(values.end)).toISOString(),
                        }
                      : {}),
                  },
                );
              }}
            >
              <Select
                name="table"
                label="Table"
                value={table}
                options={tables.map((t) => [t.id, t.name + " · " + t.zone])}
              />
              <Input name="guest" label="Guest name" value={booking?.guest} />
              <Input
                name="party"
                label="Party size"
                type="number"
                min={1}
                value={booking?.party || 2}
              />
              {dialog === "Reservation" && (
                <>
                  <Input
                    label="Arrival"
                    name="start"
                    type="datetime-local"
                    value={local(
                      booking ? new Date(booking.start) : new Date(arrival),
                    )}
                  />
                  <Input
                    label="Departure"
                    name="end"
                    type="datetime-local"
                    value={local(
                      booking
                        ? new Date(booking.end)
                        : new Date(arrival + 5400000),
                    )}
                  />
                </>
              )}
            </Submit>
          )}
        </Dialog>
      )}
    </>
  );
}
