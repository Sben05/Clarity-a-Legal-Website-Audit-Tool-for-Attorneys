import { agentColor, agentShort } from "@/lib/agents";

export function AgentTag({ id }: { id: string }) {
  return <span className="tag" style={{ background: agentColor(id) }} title={agentShort(id)}>{id}</span>;
}

export function AgentTags({ ids, max = 8 }: { ids: string[]; max?: number }) {
  return (
    <span>
      {ids.slice(0, max).map((a) => <AgentTag key={a} id={a} />)}
      {ids.length > max && <span className="muted small">+{ids.length - max}</span>}
    </span>
  );
}
