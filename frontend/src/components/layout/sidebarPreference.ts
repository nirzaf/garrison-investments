const prefix = 'garrisons.sidebar-collapsed:';

/** Whether this user last left the desktop sidebar collapsed. Storage failures read as expanded. */
export function readSidebarCollapsed(userId: string | undefined): boolean {
  if (!userId) return false;
  try {
    return window.localStorage.getItem(prefix + userId) === '1';
  } catch {
    return false;
  }
}

export function writeSidebarCollapsed(userId: string | undefined, collapsed: boolean) {
  if (!userId) return;
  try {
    if (collapsed) window.localStorage.setItem(prefix + userId, '1');
    else window.localStorage.removeItem(prefix + userId);
  } catch {
    // Private browsing or a full quota: the choice still holds for this visit.
  }
}
