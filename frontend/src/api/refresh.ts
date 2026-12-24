/**
 * One number that grows whenever stored data may have changed. Every mounted read (useRead) starts again when it
 * does, so lists, details, statistics and filter choices never stay behind a write.
 */
let version = 0;
const watchers = new Set<() => void>();

export function refreshReads(): void {
  version += 1;
  watchers.forEach((tell) => {
    tell();
  });
}

export function watchData(tell: () => void): () => void {
  watchers.add(tell);
  return () => watchers.delete(tell);
}

export function dataVersion(): number {
  return version;
}
