import {
  useEffect,
  useId,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import { X, CheckCircle2 } from "lucide-react";
import { Button } from "./components/ui/button";
import { useWrite } from "./data";
export { Button };
export function Badge({ value }: { value: string }) {
  return (
    <span className={"badge " + value.toLowerCase()}>
      {value.replaceAll("_", " ").toLowerCase()}
    </span>
  );
}
export function Title({
  name,
  description,
  children,
}: {
  name: string;
  description: string;
  children?: ReactNode;
}) {
  return (
    <header className="title">
      <div>
        <h1>{name}</h1>
        <p>{description}</p>
      </div>
      <div className="actions">{children}</div>
    </header>
  );
}
export function Stats({ values }: { values: [string, ReactNode][] }) {
  return (
    <div className="stats">
      {values.map(([label, value]) => (
        <div key={label}>
          <small>{label}</small>
          <strong>{value}</strong>
        </div>
      ))}
    </div>
  );
}
export function Panel({
  title,
  children,
  aside,
}: {
  title: string;
  children: ReactNode;
  aside?: ReactNode;
}) {
  return (
    <section className="panel">
      <header>
        <h2>{title}</h2>
        {aside}
      </header>
      {children}
    </section>
  );
}
export function Grid({
  headers,
  rows,
  rowKeys,
  navigation,
}: {
  rowKeys?: number[];
  navigation?: {
    page: number;
    hasNext: boolean;
    pending: boolean;
    change: (page: number) => void;
  };
  headers: string[];
  rows: ReactNode[][];
}) {
  const [page, setPage] = useState(0);
  const last = Math.max(0, Math.ceil(rows.length / 10) - 1),
    p = Math.min(page, last);
  return (
    <>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {headers.map((h) => (
                <th key={h} scope="col">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(navigation ? rows : rows.slice(p * 10, p * 10 + 10)).map(
              (row, i) => (
                <tr key={rowKeys?.[navigation ? i : p * 10 + i] ?? i}>
                  {row.map((v, j) => (
                    <td key={j}>{v}</td>
                  ))}
                </tr>
              ),
            )}
          </tbody>
        </table>
        {navigation?.pending ? (
          <p className="empty" role="status">
            Loading records…
          </p>
        ) : (
          !rows.length && <p className="empty">No matching records.</p>
        )}
      </div>
      {navigation && (navigation.page > 1 || navigation.hasNext) && (
        <footer>
          <Button
            variant="outline"
            disabled={navigation.page === 1 || navigation.pending}
            onClick={() => navigation.change(navigation.page - 1)}
          >
            Previous
          </Button>{" "}
          Page {navigation.page}{" "}
          <Button
            variant="outline"
            disabled={!navigation.hasNext || navigation.pending}
            onClick={() => navigation.change(navigation.page + 1)}
          >
            Next
          </Button>
        </footer>
      )}
      {!navigation && last > 0 && (
        <footer>
          <Button
            variant="outline"
            disabled={!p}
            onClick={() => setPage(p - 1)}
          >
            Previous
          </Button>{" "}
          Page {p + 1} of {last + 1}{" "}
          <Button
            variant="outline"
            disabled={p === last}
            onClick={() => setPage(p + 1)}
          >
            Next
          </Button>
        </footer>
      )}
    </>
  );
}
export function Dialog({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null),
    id = useId();
  useEffect(() => {
    const d = ref.current;
    d?.showModal();
    return () => d?.close();
  }, []);
  return (
    <dialog ref={ref} onCancel={close} aria-labelledby={id}>
      <header>
        <h2 id={id}>{title}</h2>
        <button aria-label="Close" onClick={close}>
          <X size={18} />
        </button>
      </header>
      {children}
    </dialog>
  );
}
export function Submit({
  children,
  run,
  label = "Save changes",
  done,
  disabled = false,
}: {
  children?: ReactNode;
  run: (form: FormData) => Promise<unknown>;
  label?: string;
  done: () => void;
  disabled?: boolean;
}) {
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy || disabled) return;
    const form = new FormData(e.currentTarget);
    setBusy(true);
    setError("");
    try {
      await run(form);
      window.dispatchEvent(
        new CustomEvent("notice", { detail: "Changes saved" }),
      );
      done();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={submit}>
      {children}
      {error && <p role="alert">{error}</p>}
      <div className="formend">
        <Button disabled={busy || disabled}>{busy ? "Saving…" : label}</Button>
      </div>
    </form>
  );
}
export function Action({
  label,
  command,
  data,
}: {
  label: string;
  command: string;
  data: unknown;
}) {
  const [open, setOpen] = useState(false),
    write = useWrite();
  return (
    <>
      <Button variant="outline" onClick={() => setOpen(true)}>
        {label}
      </Button>
      {open && (
        <Dialog title={label} close={() => setOpen(false)}>
          <Submit
            done={() => setOpen(false)}
            label="Confirm"
            run={() => write("actions/" + command + "/", data)}
          >
            <p>Confirm this change to the service record?</p>
          </Submit>
        </Dialog>
      )}
    </>
  );
}
export function Input({
  label,
  name,
  type = "text",
  value = "",
  min,
  step,
  max,
}: {
  label: string;
  name: string;
  type?: string;
  value?: string | number;
  min?: number;
  max?: number;
  step?: string;
}) {
  return (
    <label>
      {label}
      <input
        name={name}
        type={type}
        defaultValue={value}
        required
        min={min}
        max={max}
        step={step}
      />
    </label>
  );
}
export function Select({
  label,
  name,
  options,
  value,
}: {
  label: string;
  name: string;
  options: [number | string, string][];
  value?: number | string;
}) {
  return (
    <label>
      {label}
      <select required name={name} defaultValue={value}>
        {options.map(([id, text]) => (
          <option key={id} value={id}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Notice() {
  const [v, set] = useState("");
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    const show = (e: Event) => {
      set((e as CustomEvent<string>).detail);
      clearTimeout(timer);
      timer = setTimeout(() => set(""), 2700);
    };
    window.addEventListener("notice", show);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("notice", show);
    };
  }, []);
  return v ? (
    <div role="status" className="toast">
      <CheckCircle2 size={16} />
      {v}
    </div>
  ) : null;
}
