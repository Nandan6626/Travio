export const ROLE_RANK = {
  VIEWER: 1,
  EDITOR: 2,
  OWNER: 3,
};

export function canEdit(role) {
  return role === "OWNER" || role === "EDITOR";
}

export function canManage(role) {
  return role === "OWNER";
}

export function roleLabel(role) {
  if (role === "OWNER") return "Owner";
  if (role === "EDITOR") return "Can edit";
  if (role === "VIEWER") return "View only";
  return typeof role === "string" ? role : "";
}
