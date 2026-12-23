// Identity only, so the technical portal can use it without the offline store.
export type OfflineScope = {
  namespace: string;
  ownerUserId: string;
  generation: string;
};

export function sameScope(left: OfflineScope | null | undefined, right: OfflineScope): boolean {
  return (
    left?.namespace === right.namespace &&
    left.ownerUserId === right.ownerUserId &&
    left.generation === right.generation
  );
}
