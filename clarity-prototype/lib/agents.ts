// One color per agent, used for its tag everywhere in the run view.
export const AGENT_COLORS: Record<string, string> = {
  MA: "#5fd0c2", FD: "#f4b860", PR: "#7fb2ff", HP: "#ff8f84", TR: "#c7a6ff", SD: "#9fdc7c",
  AC: "#ffd36e", TH: "#6fd6f2", RX: "#ff9f6b", FA: "#e8a4d8", RB: "#b4c7d6", AI: "#ff7fae",
  CT: "#c6db6b", CM: "#e2b98e", EU: "#8fe3c4", QC: "#c9c1b8",
};

export const AGENT_SHORT: Record<string, string> = {
  MA: "Marketing claims", FD: "FDA", PR: "Privacy", HP: "HIPAA", TR: "Tracking", SD: "Health data",
  AC: "Accessibility", TH: "Telehealth", RX: "Prescribing", FA: "Fraud and abuse", RB: "Billing and records", AI: "AI claims",
  CT: "Terms and pricing", CM: "Email and SMS", EU: "EU", QC: "Consistency",
};

export const agentColor = (id: string) => AGENT_COLORS[id] || "#9aa5b6";
export const agentShort = (id: string) => AGENT_SHORT[id] || id;
