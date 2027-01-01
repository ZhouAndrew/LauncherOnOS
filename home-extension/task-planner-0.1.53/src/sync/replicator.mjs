// Conflict-preserving incremental replication for SQLite stores.
// A remote change is never allowed to overwrite a newer local value.
export function createReplicator({ store, peer, send }) {
  if (!store || !peer || typeof send !== "function") throw Error("store, peer and send are required");
  return {
    async exportBatch(limit = 500) {
      const state = await store.getSyncState(peer);
      return { cursor: state.cursor, changes: await store.changesSince(state.cursor, limit) };
    },
    async push(limit = 500) {
      const batch = await this.exportBatch(limit);
      if (!batch.changes.length) return { sent: 0, cursor: batch.cursor };
      const receipt = await send({ peer, cursor: batch.cursor, changes: batch.changes });
      if (receipt?.cursor != null) await store.setSyncState(peer, { cursor: receipt.cursor, etag: receipt.etag ?? null });
      return { sent: batch.changes.length, cursor: receipt?.cursor ?? batch.cursor };
    },
    async applyBatch(batch) {
      if (!batch || !Array.isArray(batch.changes)) throw Error("Invalid replication batch");
      const results = [];
      for (const change of batch.changes) {
        const result = await store.writeResource(change.resource, change.payload, {
          baseVersion: Number(change.baseVersion ?? 0),
          operation: "remote:" + (change.operation ?? "write"),
          changeId: `${peer}:${change.changeId ?? change.seq}`,
        });
        results.push({ changeId: change.changeId ?? change.seq, ...result });
      }
      if (batch.cursor != null) await store.setSyncState(peer, { cursor: batch.cursor, etag: batch.etag ?? null });
      return { applied: results.filter(x => x.ok && !x.duplicate).length, conflicts: results.filter(x => x.conflict).length, results };
    },
  };
}

