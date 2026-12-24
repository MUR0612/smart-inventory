import type { Item } from "../../api/types.ts";
import { ErrorState, LoadingState } from "../../components/feedback.tsx";
import { CoverEditor } from "../items/CoverEditor.tsx";
import { useItem } from "../items/useItem.ts";

/** Reads the item first: a photo whose answer was lost may be there already, and the revision may have moved. */
export function PhotoRetry({ item, file, onSaved }: { item: Item; file: File; onSaved: () => void }) {
  const { data, error, reload } = useItem(item.id);
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (!data) return <LoadingState />;
  return <CoverEditor item={data} waiting={data.cover ? null : file} onSaved={onSaved} />;
}
