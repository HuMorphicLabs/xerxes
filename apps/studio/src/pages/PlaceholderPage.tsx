interface PlaceholderPageProps {
  title: string;
  phase: string;
  description: string;
}

export function PlaceholderPage({ title, phase, description }: PlaceholderPageProps) {
  return (
    <div className="p-5 rounded bg-surface border border-borderSubtle max-w-2xl">
      <div className="flex items-center gap-2">
        <h1 className="text-base font-semibold text-textPrimary">{title}</h1>
        <span className="px-2 py-0.5 rounded text-xs font-mono bg-elevated border border-borderSubtle text-accent">
          {phase}
        </span>
      </div>
      <p className="text-xs text-textSecondary mt-2 leading-relaxed">{description}</p>
    </div>
  );
}
