"use client";
export default function WorkspaceError({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="panel empty-state">
      <h1>This view could not be loaded.</h1>
      <p>Refresh the view after checking system health. No command is retried automatically.</p>
      <button type="button" className="action" onClick={reset}>
        Reload view
      </button>
    </div>
  );
}
