import { Button } from "./Button";

export function ErrorState({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center px-4 py-10 text-center">
      <p className="font-display font-semibold">Something went wrong</p>
      <p className="mt-1 text-sm text-ink-soft">{message ?? "We couldn't load this. Please try again."}</p>
      {onRetry && <Button variant="outline" className="mt-4" onClick={onRetry}>Try again</Button>}
    </div>
  );
}
