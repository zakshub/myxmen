/** Central lightweight client state store for MYXMEN. */

export const state = {
  route: "command",
  projectId: null,
  projectTab: "brief",
  session: {
    authenticated: true,
    pin_required: false,
    is_loopback: true,
    actor: { name: "Zak", role_slug: "zak-owner", role_tier: "OWNER" },
  },
  health: null,
  vocabularies: null,
  organization: null,
  overview: null,
  projects: [],
};

export function getActorKey() {
  const slug = state.session?.actor?.role_slug || "zak-owner";
  if (slug === "sirfaraz-commander") return "sirfaraz";
  if (slug === "specialist-operator") return "specialist";
  return "zak";
}

export function getRolesList() {
  return state.organization?.roles || [];
}

export function getSpecialistRoles() {
  return getRolesList().filter((r) => r.role_tier === "SPECIALIST" || r.role_tier === "OVERSIGHT");
}
