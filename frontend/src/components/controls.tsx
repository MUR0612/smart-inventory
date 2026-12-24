import { type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes, useId } from "react";
import { useI18n } from "../i18n/i18n.ts";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "plain" | "primary" | "danger" | "link";
  /** Working: it cannot be pressed again, but it keeps the focus. */
  pending?: boolean;
}

export function Button({ variant = "plain", pending = false, className = "", onClick, children, ...rest }: ButtonProps) {
  const { t } = useI18n();
  const base = variant === "link" ? "link" : variant === "plain" ? "button" : `button ${variant}`;
  return (
    <button
      type="button"
      className={`${base} ${className}`.trim()}
      {...rest}
      {...(pending ? { "aria-disabled": true, "aria-busy": true } : {})}
      onClick={(event) => {
        if (pending) event.preventDefault();
        else onClick?.(event);
      }}
    >
      {pending ? t("write.pending") : children}
    </button>
  );
}

interface FieldProps {
  label: string;
  /** For a control that something else leads to, such as the summary of errors. */
  id?: string;
  /** Beside the control, as in a toolbar. */
  inline?: boolean;
  required?: boolean;
  hint?: string;
  error?: string | undefined;
  children: (control: { id: string; "aria-describedby"?: string; "aria-invalid"?: true; required?: true }) => ReactNode;
}

/** Ties a label, a hint and an error to one control. */
export function Field({ label, id: given, inline = false, required = false, hint, error, children }: FieldProps) {
  const { t } = useI18n();
  const made = useId();
  const id = given ?? made;
  const described = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ");
  return (
    <div className={inline ? "field inline" : "field"}>
      <label htmlFor={id}>
        {label}
        {required && <span className="muted">（{t("required")}）</span>}
      </label>
      {children({
        id,
        ...(described ? { "aria-describedby": described } : {}),
        ...(error ? { "aria-invalid": true } : {}),
        ...(required ? { required: true } : {}),
      })}
      {hint && (
        <span id={`${id}-hint`} className="muted small">
          {hint}
        </span>
      )}
      {error && (
        <span id={`${id}-error`} className="field-error">
          ⚠ {error}
        </span>
      )}
    </div>
  );
}

export function Input({ className = "", ...rest }: InputHTMLAttributes<HTMLInputElement>) {
  return <input type="text" className={`input ${className}`.trim()} {...rest} />;
}

export function SearchField({ label, ...rest }: { label: string } & Omit<InputHTMLAttributes<HTMLInputElement>, "type">) {
  return <Input {...rest} type="search" aria-label={label} className="search" maxLength={150} />;
}

export interface Choice {
  value: string;
  label: string;
}

interface SelectProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, "onChange"> {
  choices: readonly Choice[];
  onChange: (value: string) => void;
}

export function Select({ choices, onChange, className = "", ...rest }: SelectProps) {
  return (
    <select className={`input ${className}`.trim()} {...rest} onChange={(event) => onChange(event.target.value)}>
      {choices.map(({ value, label }) => (
        <option key={value} value={value}>
          {label}
        </option>
      ))}
    </select>
  );
}

export function TextArea({ className = "", ...rest }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea rows={3} className={`input ${className}`.trim()} {...rest} />;
}

interface CheckboxProps {
  id?: string;
  label: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
  /** For something that takes effect at once. */
  asSwitch?: boolean;
  disabled?: boolean;
}

export function Checkbox({ id, label, checked, onChange, asSwitch = false, disabled = false }: CheckboxProps) {
  return (
    <label className="check">
      <input
        id={id}
        type="checkbox"
        checked={checked}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
        {...(asSwitch ? { role: "switch" } : {})}
      />
      {label}
    </label>
  );
}

interface RadioGroupProps<T extends string> {
  label: string;
  value: T;
  choices: readonly { value: T; label: string }[];
  onChange: (value: T) => void;
}

/** One of a few choices, shown side by side. */
export function RadioGroup<T extends string>({ label, value, choices, onChange }: RadioGroupProps<T>) {
  const name = useId();
  return (
    <fieldset className="segments">
      <legend>{label}</legend>
      {choices.map((choice) => (
        <label key={choice.value} className="button segment">
          <input
            type="radio"
            name={name}
            value={choice.value}
            checked={choice.value === value}
            onChange={() => onChange(choice.value)}
          />
          {choice.label}
        </label>
      ))}
    </fieldset>
  );
}

