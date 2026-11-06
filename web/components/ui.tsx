"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import {
  createContext,
  useContext,
  useEffect,
  useId,
  useRef,
  useState,
  type ComponentProps,
  type FormEvent,
  type ReactNode,
} from "react";
import { ApiError, type FieldErrors } from "@/lib/api";
import styles from "./ui.module.css";

type Tone = "error" | "success" | "info";

export function Notice({ tone = "info", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <p className={`${styles.notice} ${styles[tone]}`} role={tone === "error" ? "alert" : "status"}>
      {children}
    </p>
  );
}

export function errorMessage(error: ApiError, t: ReturnType<typeof useTranslations>) {
  if (error.status === 0) return t("errors.network");
  if (error.status >= 500) return t("errors.server");
  if (error.detail) return error.detail;
  return t("errors.check");
}

type ButtonProps = ComponentProps<"button"> & { kind?: "primary" | "secondary" | "danger" };

export function Button({ kind = "primary", className = "", ...props }: ButtonProps) {
  return <button type="button" className={`${styles.button} ${styles[kind]} ${className}`} {...props} />;
}

export function ButtonLink({ className = "", ...props }: ComponentProps<typeof Link>) {
  return <Link className={`${styles.button} ${styles.secondary} ${className}`} {...props} />;
}

const FormErrors = createContext<FieldErrors>({});

type FormProps = {
  action: (values: Record<string, string>) => Promise<unknown>;
  submit: string;
  kind?: "primary" | "danger";
  done?: string;
  resetOnDone?: boolean;
  children: ReactNode;
};

/** Fields are uncontrolled, so whatever someone typed stays when a request fails. */
export function Form({ action, submit, kind, done, resetOnDone, children }: FormProps) {
  const t = useTranslations();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [succeeded, setSucceeded] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form)) as Record<string, string>;
    setBusy(true);
    setError(null);
    setSucceeded(false);
    try {
      await action(values);
      setSucceeded(true);
      if (resetOnDone) form.reset();
    } catch (caught) {
      const failure = caught as ApiError;
      if (failure.status === 401) router.replace("/sign-in?expired=1");
      else setError(failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className={styles.form} onSubmit={onSubmit}>
      <FormErrors.Provider value={error?.fields ?? {}}>{children}</FormErrors.Provider>
      {error ? <Notice tone="error">{errorMessage(error, t)}</Notice> : null}
      {succeeded && done ? <Notice tone="success">{done}</Notice> : null}
      <div>
        <Button type="submit" kind={kind} disabled={busy}>
          {busy ? t("common.working") : submit}
        </Button>
      </div>
    </form>
  );
}

type FieldProps = ComponentProps<"input"> & {
  name: string;
  label: string;
  hint?: string;
  long?: boolean;
};

export function Field({ name, label, hint, long, ...input }: FieldProps) {
  const id = useId();
  const errors = useContext(FormErrors)[name];
  const described = errors ? `${id}-error` : hint ? `${id}-hint` : undefined;
  // Addresses read left to right, even inside Arabic text.
  const direction = ["email", "tel"].includes(input.type ?? "") ? "ltr" : undefined;
  return (
    <div className={styles.field}>
      <label htmlFor={id}>{label}</label>
      {hint ? (
        <p id={`${id}-hint`} className={styles.hint}>
          {hint}
        </p>
      ) : null}
      {long ? (
        <textarea
          id={id}
          name={name}
          rows={3}
          aria-describedby={described}
          aria-invalid={errors ? true : undefined}
          defaultValue={input.defaultValue}
          required={input.required}
        />
      ) : (
        <input
          id={id}
          name={name}
          dir={direction}
          aria-describedby={described}
          aria-invalid={errors ? true : undefined}
          {...input}
        />
      )}
      {errors ? (
        <p id={`${id}-error`} className={styles.fieldError}>
          {errors.join(" ")}
        </p>
      ) : null}
    </div>
  );
}

type SelectProps = ComponentProps<"select"> & {
  name: string;
  label: string;
  options: { value: string; label: string }[];
};

export function SelectField({ name, label, options, ...select }: SelectProps) {
  const id = useId();
  const errors = useContext(FormErrors)[name];
  return (
    <div className={styles.field}>
      <label htmlFor={id}>{label}</label>
      <select
        id={id}
        name={name}
        aria-describedby={errors ? `${id}-error` : undefined}
        aria-invalid={errors ? true : undefined}
        {...select}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      {errors ? (
        <p id={`${id}-error`} className={styles.fieldError}>
          {errors.join(" ")}
        </p>
      ) : null}
    </div>
  );
}

export function Checkbox({
  name,
  label,
  required,
  defaultChecked,
}: {
  name: string;
  label: string;
  required?: boolean;
  defaultChecked?: boolean;
}) {
  const errors = useContext(FormErrors)[name];
  return (
    <div>
      <label className={styles.checkbox}>
        <input type="checkbox" name={name} required={required} defaultChecked={defaultChecked} />
        <span>{label}</span>
      </label>
      {errors ? <p className={styles.fieldError}>{errors.join(" ")}</p> : null}
    </div>
  );
}

/** Text that must read left to right inside Arabic, such as a phone number or email. */
export function Ltr({ children }: { children: ReactNode }) {
  return <bdi dir="ltr">{children}</bdi>;
}

export function Rows({ children }: { children: ReactNode }) {
  return <ul className={styles.rows}>{children}</ul>;
}

export function LinkRow({ href, title, detail }: { href: string; title: ReactNode; detail?: ReactNode }) {
  return (
    <li>
      <Link href={href} className={styles.linkRow}>
        <span>
          <span className={styles.rowTitle}>{title}</span>
          {detail ? <span className={styles.rowDetail}>{detail}</span> : null}
        </span>
        <span className={styles.chevron} aria-hidden="true" />
      </Link>
    </li>
  );
}

export function Row({ title, detail, children }: { title: ReactNode; detail?: ReactNode; children?: ReactNode }) {
  return (
    <li className={styles.row}>
      <div>
        <div className={styles.rowTitle}>{title}</div>
        {detail ? <div className={styles.rowDetail}>{detail}</div> : null}
      </div>
      {children ? <div className={styles.actions}>{children}</div> : null}
    </li>
  );
}

export function Facts({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className={styles.facts}>
      {items
        .filter(([, value]) => value !== "" && value !== null && value !== undefined)
        .map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
    </dl>
  );
}

export function Section({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <section className={styles.section}>
      {title ? <h2>{title}</h2> : null}
      {children}
    </section>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className={styles.empty}>{children}</p>;
}

type LoadProps<T> = {
  state: { data: T | null; error: ApiError | null; loading: boolean };
  children: (data: T) => ReactNode;
};

export function Load<T>({ state, children }: LoadProps<T>) {
  const t = useTranslations();
  if (state.error?.status === 403) return <Refused />;
  if (state.error?.status === 404) return <Notice tone="error">{t("errors.notFound")}</Notice>;
  if (state.error) return <Notice tone="error">{errorMessage(state.error, t)}</Notice>;
  if (state.data === null) {
    return state.loading ? <p role="status">{t("common.loading")}</p> : null;
  }
  return <>{children(state.data)}</>;
}

export function Refused() {
  const t = useTranslations();
  return (
    <Section>
      <Notice tone="error">{t("errors.refused")}</Notice>
      <div>
        <ButtonLink href="/">{t("nav.home")}</ButtonLink>
      </div>
    </Section>
  );
}

type ConfirmProps = {
  label: string;
  title: string;
  body: string;
  confirm: string;
  danger?: boolean;
  action: () => Promise<unknown>;
};

/** Asks first, in plain words, before something that's hard to undo. */
export function ConfirmButton({ label, title, body, confirm, danger, action }: ConfirmProps) {
  const t = useTranslations();
  const router = useRouter();
  const dialog = useRef<HTMLDialogElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    const element = dialog.current;
    return () => element?.close();
  }, []);

  async function run() {
    setBusy(true);
    setError(null);
    try {
      await action();
      dialog.current?.close();
    } catch (caught) {
      const failure = caught as ApiError;
      if (failure.status === 401) router.replace("/sign-in?expired=1");
      else setError(failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Button kind={danger ? "danger" : "secondary"} onClick={() => dialog.current?.showModal()}>
        {label}
      </Button>
      <dialog ref={dialog} className={styles.dialog} aria-labelledby={`${title}-title`}>
        <h2 id={`${title}-title`}>{title}</h2>
        <p>{body}</p>
        {error ? <Notice tone="error">{errorMessage(error, t)}</Notice> : null}
        <div className={styles.actions}>
          <Button kind={danger ? "danger" : "primary"} onClick={run} disabled={busy}>
            {busy ? t("common.working") : confirm}
          </Button>
          <Button kind="secondary" onClick={() => dialog.current?.close()}>
            {t("common.cancel")}
          </Button>
        </div>
      </dialog>
    </>
  );
}

export function Pager({
  page,
  hasNext,
  onChange,
}: {
  page: number;
  hasNext: boolean;
  onChange: (page: number) => void;
}) {
  const t = useTranslations();
  if (page === 1 && !hasNext) return null;
  return (
    <div className={styles.actions}>
      <Button kind="secondary" disabled={page === 1} onClick={() => onChange(page - 1)}>
        {t("common.previous")}
      </Button>
      <Button kind="secondary" disabled={!hasNext} onClick={() => onChange(page + 1)}>
        {t("common.next")}
      </Button>
    </div>
  );
}

/** Take a private token out of the address bar, history and any later copy of the link. */
export function useStripQuery() {
  useEffect(() => {
    window.history.replaceState(null, "", window.location.pathname);
  }, []);
}
