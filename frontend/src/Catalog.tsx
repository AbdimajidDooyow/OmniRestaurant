import { useState } from "react";
import { Plus } from "lucide-react";
import {
  useCollectionPage,
  useRows,
  useWrite,
  money,
  type Row,
  type Me,
} from "./data";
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
type CatalogAction = "archive" | "restore" | "delete";
const actionLabels = {
  archive: "Archive",
  restore: "Restore",
  delete: "Delete permanently",
};
const actionDescriptions = {
  archive:
    "Archiving removes it from operational screens. Its history is kept and you can restore it later.",
  restore:
    "Restoring makes the record available for operational use again. A dish keeps its previous availability setting.",
  delete:
    "Permanent deletion cannot be undone. The server checks for active use, linked records and stock before deleting.",
};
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
              options={refs[kind]
                .filter((i) => !i.archived_at || i.id === row?.[key])
                .map((i) => [
                  i.id,
                  i.name + (i.archived_at ? " (archived)" : ""),
                ])}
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
    [lifecycle, setLifecycle] = useState<{
      row: Row;
      action: CatalogAction;
      resource: string;
    }>(),
    [archived, setArchived] = useState("false"),
    [settings, setSettings] = useState(false);
  const collection = useCollectionPage(tab, query, { archived }),
    refs: Record<string, Row[]> = {
      items: useRows("items", { archived: "all" }).data || [],
      categories: useRows("categories", { archived: "all" }).data || [],
      modifiers: useRows("modifiers", { archived: "all" }).data || [],
      ingredients: useRows("ingredients", { archived: "all" }).data || [],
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
          <div className="actions">
            <input
              aria-label="Search records"
              placeholder="Search records"
              value={query}
              onChange={(e) => search(e.target.value)}
            />
            <label>
              Record status
              <select
                value={archived}
                onChange={(event) => setArchived(event.target.value)}
              >
                <option value="false">Active</option>
                <option value="true">Archived</option>
                <option value="all">All records</option>
              </select>
            </label>
          </div>
        }
      >
        <Grid
          headers={[...fields.map((f) => f[1]), "Record status", "Actions"]}
          navigation={collection.navigation}
          rowKeys={collection.rows.map((row) => row.id)}
          rows={collection.rows.map((r) => [
            ...fields.map(([k, , t]) =>
              k === "stock" && Number(r.stock) <= Number(r.low_threshold) ? (
                <>
                  {r.stock} <Badge value="Low stock" />
                </>
              ) : (
                display(r, k, t)
              ),
            ),
            <Badge
              key="record-status"
              value={r.archived_at ? "ARCHIVED" : "ACTIVE"}
            />,
            <div className="actions" key="actions">
              {!r.archived_at && (
                <Button variant="outline" onClick={() => setEdit(r)}>
                  Edit
                </Button>
              )}
              <Button
                variant="outline"
                onClick={() =>
                  setLifecycle({
                    row: r,
                    action: r.archived_at ? "restore" : "archive",
                    resource: tab,
                  })
                }
              >
                {r.archived_at ? "Restore" : "Archive"}
              </Button>
              <Button
                variant="ghost"
                onClick={() =>
                  setLifecycle({ row: r, action: "delete", resource: tab })
                }
              >
                Delete permanently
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
      {lifecycle && (
        <Dialog
          title={actionLabels[lifecycle.action] + " record"}
          close={() => setLifecycle(undefined)}
        >
          <Submit
            done={() => setLifecycle(undefined)}
            label={actionLabels[lifecycle.action]}
            run={() => {
              const base = lifecycle.resource + "/" + lifecycle.row.id + "/";
              return lifecycle.action === "delete"
                ? write(base, undefined, "DELETE")
                : write(base + lifecycle.action + "/", undefined, "POST");
            }}
          >
            <p>
              {actionLabels[lifecycle.action]}{" "}
              {lifecycle.row.name || "record #" + lifecycle.row.id}?
            </p>
            <p>{actionDescriptions[lifecycle.action]}</p>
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
