import { read } from "../../api/client.ts";
import { useRead } from "../../api/useRead.ts";

export function useItem(id: string, { once = false } = {}) {
  return useRead(`item ${id}`, (signal) => read("/api/v1/models/{model_id}", { path: { model_id: id }, signal }), { once });
}
