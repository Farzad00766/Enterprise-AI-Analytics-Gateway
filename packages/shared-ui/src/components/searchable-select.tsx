import { useEffect, useId, useLayoutEffect, useRef, useState, type CSSProperties } from "react";
import * as Floating from "@radix-ui/react-dropdown-menu";
import { Input } from "./input";
import { Button } from "./button";

export type SearchOption = { value: string; label: string; detail?: string };
export interface SearchableSelectProps {
  label: string;
  value: string;
  selectedLabel?: string;
  options: readonly SearchOption[];
  onValueChange: (value: string) => void;
  onSearchChange?: (query: string) => void;
  disabled?: boolean;
  loading?: boolean;
  error?: string | null;
  help?: string;
  placeholder: string;
  emptyText: string;
  loadingText: string;
  filterLocally?: boolean;
}

/** Source-owned composition of installed controls: no discovery or authority.
 * The installed Velora/shadcn catalogue has no searchable combobox. No new
 * primitive dependency is acquired. Installed Radix supplies portal, collision
 * positioning and dismissal; this editable combobox retains listbox semantics
 * and input-owned keyboard focus rather than using menu items/typeahead.
 */
export function SearchableSelect({
  label, value, selectedLabel, options, onValueChange, onSearchChange, disabled,
  loading, error, help, placeholder, emptyText, loadingText, filterLocally = true,
}: SearchableSelectProps) {
  const id = useId();
  const root = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const control = useRef<HTMLDivElement>(null);
  const popup = useRef<HTMLDivElement>(null);
  const [floating, setFloating] = useState<{
    width: number; dir: "ltr" | "rtl"; theme?: string; container?: HTMLElement;
  }>({ width: 0, dir: "ltr" });
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const matches = filterLocally ? options.filter(option =>
    `${option.label} ${option.value} ${option.detail ?? ""}`.toLocaleLowerCase().includes(query.toLocaleLowerCase()),
  ) : options;
  const current = selectedLabel ?? options.find(option => option.value === value)?.label ?? value;
  const visible = open && !disabled;
  useLayoutEffect(() => {
    if (!visible || !control.current || !root.current) return;
    const node = control.current;
    const update = () => setFloating({
      width: node.getBoundingClientRect().width,
      dir: getComputedStyle(node).direction === "rtl" || node.closest("[dir]")?.getAttribute("dir") === "rtl" ? "rtl" : "ltr",
      theme: node.closest("[data-theme]")?.getAttribute("data-theme") ?? undefined,
      // Native dialogs must retain their top-layer membership; our modal shell
      // also retains aria-modal ancestry and its input-owned focus trap.
      container: node.closest<HTMLElement>('dialog, [role="dialog"]') ?? undefined,
    });
    update();
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(update);
    observer?.observe(node);
    return () => observer?.disconnect();
  }, [visible]);
  useEffect(() => {
    if (visible && !loading && !error) {
      document.getElementById(`${id}-option-${active}`)?.scrollIntoView?.({ block: "nearest" });
    }
  }, [active, visible, loading, error, id]);
  const choose = (option: SearchOption) => {
    input.current?.focus(); onValueChange(option.value); setOpen(false); setQuery("");
  };
  return (
    <Floating.Root modal={false} open={visible} onOpenChange={setOpen} dir={floating.dir}>
    <div ref={root} className="min-w-0 space-y-1.5" onBlur={(event) => {
      if (!event.currentTarget.contains(event.relatedTarget) && !popup.current?.contains(event.relatedTarget)) setOpen(false);
    }}>
      <label htmlFor={id} className="block text-sm font-medium">{label}</label>
      <div ref={control} className="relative min-w-0">
        <Input ref={input} id={id} role="combobox" aria-autocomplete="list"
          aria-expanded={visible} aria-controls={visible ? `${id}-list` : undefined}
          aria-activedescendant={visible && !loading && !error && matches[active] ? `${id}-option-${active}` : undefined}
          aria-busy={loading} aria-haspopup="listbox" className="pe-10"
          aria-describedby={help || error ? `${id}-help` : undefined}
          aria-invalid={Boolean(error)} disabled={disabled} maxLength={128}
          placeholder={placeholder} value={visible ? query : current}
          onFocus={() => {
            if (!open) { setOpen(true); setQuery(""); setActive(0); onSearchChange?.(""); }
          }}
          onChange={event => {
            setOpen(true); setQuery(event.target.value); setActive(0); onSearchChange?.(event.target.value);
          }}
          onKeyDown={event => {
            if (event.key === "Escape" && visible) { event.preventDefault(); event.stopPropagation(); setOpen(false); return; }
            if (event.key === "ArrowDown" || event.key === "ArrowUp") {
              event.preventDefault();
              if (!open) { setOpen(true); setQuery(""); onSearchChange?.(""); setActive(0); }
              else setActive(index => Math.max(0, Math.min(matches.length - 1, index + (event.key === "ArrowDown" ? 1 : -1))));
            } else if (open && (event.key === "Home" || event.key === "End")) {
              event.preventDefault(); setActive(event.key === "Home" ? 0 : Math.max(0, matches.length - 1));
            } else if (open && event.key === "Enter") {
              event.preventDefault(); if (!loading && !error && matches[active]) choose(matches[active]);
            }
          }} />
         <Floating.Trigger asChild>
           <Button type="button" variant="ghost" size="icon-sm" disabled={disabled} tabIndex={-1}
             className="absolute end-0.5 top-0.5 h-8 w-8 shadow-none"
             aria-label={label} aria-haspopup="listbox" aria-controls={visible ? `${id}-list` : undefined}
             aria-expanded={visible} onPointerDown={event => event.preventDefault()} onClick={() => {
               if (visible) setOpen(false); else {
                 if (document.activeElement === input.current) {
                   setQuery(""); setActive(0); onSearchChange?.("");
                 }
                 input.current?.focus(); setOpen(true);
               }
             }}><span aria-hidden>▾</span></Button>
         </Floating.Trigger>
      </div>
      {visible ? (
        <Floating.Portal container={floating.container}>
        <Floating.Content asChild ref={popup} id={`${id}-list`} role="listbox" aria-label={label}
          aria-labelledby={undefined} aria-busy={loading} data-theme={floating.theme}
          align="end" sideOffset={4} collisionPadding={8} avoidCollisions sticky="always"
          onCloseAutoFocus={event => event.preventDefault()}
          onFocusCapture={event => {
            // Radix Menu's mount focus must not replace editable-combobox focus.
            if (event.target === event.currentTarget) input.current?.focus();
          }}
          onInteractOutside={event => {
            const target = event.detail.originalEvent.target;
            if (target instanceof Node && root.current?.contains(target)) event.preventDefault();
          }}
          onEscapeKeyDown={event => {
            event.preventDefault(); event.stopPropagation(); setOpen(false); input.current?.focus();
          }}
          style={{ "--eaag-select-width": `${floating.width}px` } as CSSProperties}
          className="eaag-searchable-options rounded-control border border-border bg-panel p-1 text-foreground shadow-lg outline-none">
          <div dir={floating.dir}>
          {loading ? <p role="status" className="p-2 text-sm">{loadingText}</p> : error ? (
            <p role="alert" className="p-2 text-sm text-error">{error}</p>
          ) : (
            <div>
              {matches.length ? matches.map((option, index) => (
                <button key={option.value} id={`${id}-option-${index}`} role="option"
                  aria-selected={value === option.value} type="button" tabIndex={-1}
                  className={`block w-full rounded-control px-2 py-2 text-start text-sm ${index === active ? "bg-selection" : "hover:bg-neutral-bg"}`}
                  onMouseDown={event => event.preventDefault()} onMouseEnter={() => setActive(index)}
                  onClick={() => choose(option)}>
                  <span className="block font-medium">{option.label}</span>
                  {option.detail ? <bdi className="block text-xs text-muted-foreground">{option.detail}</bdi> : null}
                </button>
              )) : <p className="p-2 text-sm text-muted-foreground">{emptyText}</p>}
            </div>
          )}
          </div>
        </Floating.Content>
        </Floating.Portal>
      ) : null}
      {help || error ? <p id={`${id}-help`} className={`text-xs ${error ? "text-error" : "text-muted-foreground"}`}>{error ?? help}</p> : null}
    </div>
    </Floating.Root>
  );
}
