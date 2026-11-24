import { useState } from "react";
import { Plus } from "lucide-react";
import { useRows, useWrite, money, type Row, type Me } from "./data";
import {
  Badge,
  Button,
  Dialog,
  Grid,
  Input,
  Panel,
  Select,
  Submit,
  Title,
} from "./shared";
type Field = [keyof Row, string, string];
const tabs: Record<string, [string, Field[]]> = {
  items: [
    "Menu items",
    [
      ["name", "Name", "text"],
      ["category", "Category", "categories"],
      ["price", "Price", "decimal"],
      ["available", "Availability", "bool"],
    ],
  ],
  categories: ["Categories", [["name", "Name", "text"]]],
  modifiers: [
    "Modifiers",
    [
      ["name", "Name", "text"],
      ["price", "Additional price", "decimal"],
    ],
  ],
  options: [
    "Item modifiers",
    [
      ["item", "Menu item", "items"],
      ["modifier", "Modifier", "modifiers"],
    ],
  ],
  ingredients: [
    "Ingredients",
    [
      ["name", "Name", "text"],
      ["unit", "Unit", "text"],
      ["stock", "Stock on hand", "decimal"],
      ["low_threshold", "Low-stock threshold", "decimal"],
    ],
  ],
  recipes: [
    "Recipes",
    [
      ["item", "Menu item", "items"],
      ["ingredient", "Ingredient", "ingredients"],
      ["quantity", "Quantity per serving", "positive"],
    ],
  ],
  tables: [
    "Tables",
    [
      ["name", "Table number", "text"],
      ["zone", "Dining area", "text"],
      ["capacity", "Seats", "integer"],
    ],
  ],
};
function Editor({
  resource,
  row,
  close,
  refs,
}: {
  resource: string;
  row: Row | null;
  close: () => void;
  refs: Record<string, Row[]>;
}) {
  const fields = tabs[resource][1],
    write = useWrite();
  return (
    <Dialog
      title={(row ? "Edit" : "Add") + " · " + tabs[resource][0]}
      close={close}
    >
      <Submit
        done={close}
        run={(f) => {
          const data = Object.fromEntries(f);
          return write(
            resource + "/" + (row ? row.id + "/" : ""),
            {
              ...data,
              ...("available" in data
                ? { available: data.available === "true" }
                : {}),
            },
            row ? "PATCH" : "POST",
          );
        }}
      >
        {fields.map(([key, label, kind]) =>
          refs[kind] ? (
            <Select
              key={key}
              label={label}
              name={key}
              value={String(row?.[key] ?? "")}
              options={refs[kind].map((i) => [i.id, i.name])}
            />
          ) : kind === "bool" ? (
            <Select
              key={key}
              label={label}
              name={key}
              value={String(row?.[key] ?? true)}
              options={[
                ["true", "Available"],
                ["false", "Unavailable"],
              ]}
            />
          ) : (
            <Input
              key={key}
              label={label}
              name={key}
              type={kind === "text" ? "text" : "number"}
              min={kind === "positive" ? 0.01 : kind === "integer" ? 1 : 0}
              step={["positive", "decimal"].includes(kind) ? "0.01" : undefined}
              value={String(row?.[key] ?? "")}
            />
          ),
        )}
      </Submit>
    </Dialog>
  );
}
export default function Catalog({ me }: { me: Me }) {
  const [tab, setTab] = useState("items"),
    [edit, setEdit] = useState<Row | null | undefined>(),
    [query, search] = useState(""),
    [remove, setRemove] = useState<Row>(),
    [settings, setSettings] = useState(false);
  const rows = useRows(tab).data || [],
    refs: Record<string, Row[]> = {
      items: useRows("items").data || [],
      categories: useRows("categories").data || [],
      modifiers: useRows("modifiers").data || [],
      ingredients: useRows("ingredients").data || [],
    },
    write = useWrite(),
    fields = tabs[tab][1];
  function display(r: Row, key: keyof Row, kind: string) {
    if (refs[kind]) return refs[kind].find((x) => x.id === r[key])?.name || "—";
    if (kind === "bool") return r[key] ? "Available" : "Unavailable";
    if (key === "price") return money(r.price);
    return String(r[key]);
  }
  return (
    <>
      <Title
        name="Menu admin"
        description="Maintain the menu, recipes, stock and dining room."
      >
        <Button variant="outline" onClick={() => setSettings(true)}>
          Restaurant settings
        </Button>
        <Button onClick={() => setEdit(null)}>
          <Plus size={16} />
          Add record
        </Button>
      </Title>
      <div className="tabs">
        {Object.entries(tabs).map(([k, [name]]) => (
          <button
            aria-pressed={tab === k}
            key={k}
            onClick={() => {
              setTab(k);
              search("");
            }}
          >
            {name}
          </button>
        ))}
      </div>
      <Panel
        title={tabs[tab][0]}
        aside={
          <input
            aria-label="Search records"
            placeholder="Search records"
            value={query}
            onChange={(e) => search(e.target.value)}
          />
        }
      >
        <Grid
          headers={[...fields.map((f) => f[1]), "Actions"]}
          rows={rows
            .filter((r) =>
              fields.some(([k, , t]) =>
                display(r, k, t).toLowerCase().includes(query.toLowerCase()),
              ),
            )
            .map((r) => [
              ...fields.map(([k, , t]) =>
                k === "stock" && Number(r.stock) <= Number(r.low_threshold) ? (
                  <>
                    {r.stock} <Badge value="Low stock" />
                  </>
                ) : (
                  display(r, k, t)
                ),
              ),
              <div className="actions" key="actions">
                <Button variant="outline" onClick={() => setEdit(r)}>
                  Edit
                </Button>
                <Button variant="ghost" onClick={() => setRemove(r)}>
                  Remove
                </Button>
              </div>,
            ])}
        />
      </Panel>
      {edit !== undefined && (
        <Editor
          resource={tab}
          row={edit}
          refs={refs}
          close={() => setEdit(undefined)}
        />
      )}
      {remove && (
        <Dialog title="Remove record" close={() => setRemove(undefined)}>
          <Submit
            done={() => setRemove(undefined)}
            label="Confirm removal"
            run={() => write(tab + "/" + remove.id + "/", undefined, "DELETE")}
          >
            <p>
              Remove {remove.name || "record #" + remove.id} from{" "}
              {tabs[tab][0].toLowerCase()}? Records used in service history are
              protected.
            </p>
          </Submit>
        </Dialog>
      )}
      {settings && (
        <Dialog title="Restaurant settings" close={() => setSettings(false)}>
          <Submit
            done={() => setSettings(false)}
            run={(f) => write("settings/", Object.fromEntries(f), "PATCH")}
          >
            <Input label="Restaurant name" name="name" value={me.restaurant} />
            <Input
              label="Tax rate (%)"
              name="tax_rate"
              type="number"
              min={0}
              max={100}
              step="0.01"
              value={me.tax_rate}
            />
          </Submit>
        </Dialog>
      )}
    </>
  );
}
