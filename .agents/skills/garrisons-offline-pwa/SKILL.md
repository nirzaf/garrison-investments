---
name: garrisons-offline-pwa
description: "Use when asked to change IndexedDB, service workers, offline evidence, reconnect behavior, or drafts in Garrisons."
---

# Garrisons Offline PWA

Apply the shared [repository instructions](../../../AGENTS.md) first.

1. Trace [offlineDb.ts](../../../frontend/src/api/offlineDb.ts), [offlineQueue.ts](../../../frontend/src/api/offlineQueue.ts), [browserSession.ts](../../../frontend/src/api/browserSession.ts) and [sw.js](../../../frontend/public/sw.js).
2. Preserve actor and environment scoping, session generation, immutable retry keys, claim expiry, and stale-result rejection. Keep private API responses out of worker caches. Load required modules before claiming queue rows and keep background registration independent of local-save feedback.
3. Test offline save, reconnect, stale or lost acknowledgment, logout and switching accounts. Preserve the owner’s supported draft-recovery behavior.

## Verification

Run the frontend `offlineQueue.test.ts` suite and the documented Playwright setup with `e2e/offline-isolation.e2e.ts`. Require no cross-account read, upload or duplicate evidence.
