import { useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "./ui/button";

export function ActionForm({
  children,
  onSubmit,
  submitLabel,
  disabled = false,
  className = "grid gap-4 min-w-0",
  onError,
}: {
  children?: ReactNode;
  onSubmit: (data: FormData) => Promise<string | void | unknown>;
  submitLabel: string;
  disabled?: boolean;
  className?: string;
  onError?: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const queryClient = useQueryClient();

  return (
    <form
      className={className}
      onSubmit={async (e) => {
        e.preventDefault();
        const form = e.currentTarget;
        setBusy(true);
        setError("");
        try {
          const result = await onSubmit(new FormData(form));
          if (typeof result === "string" && result) {
            toast.success(result);
          }
          queryClient.invalidateQueries();
        } catch (err) {
          setError(err instanceof Error ? err.message : "Please retry.");
          onError?.();
        } finally {
          setBusy(false);
        }
      }}
    >
      <fieldset disabled={busy} className="grid gap-4 min-w-0">
        {children}
      </fieldset>
      {error && <div role="alert">{error}</div>}
      <Button disabled={disabled} loading={busy}>
        {submitLabel}
      </Button>
    </form>
  );
}
