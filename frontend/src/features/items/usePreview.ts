import { useCallback, useRef, useState } from "react";
import { type ApiError, toApiError } from "../../api/errors.ts";

interface PreviewState<Input, Result> {
  /** What the shown result was asked for. A commit sends exactly this. */
  input: Input | null;
  result: Result | null;
  error: ApiError | null;
  pending: boolean;
}

/**
 * A preview of the server that writes nothing. Only the answer to the latest question counts, and `invalidate` makes a
 * result unusable at once: a confirmation belongs to the values it was made for.
 */
export function usePreview<Input, Result>(ask: (input: Input) => Promise<Result>) {
  const [state, setState] = useState<PreviewState<Input, Result>>({ input: null, result: null, error: null, pending: false });
  const number = useRef(0);
  const run = useCallback(
    async (input: Input): Promise<Result | null> => {
      number.current += 1;
      const mine = number.current;
      setState({ input: null, result: null, error: null, pending: true });
      try {
        const result = await ask(input);
        if (mine !== number.current) return null;
        setState({ input, result, error: null, pending: false });
        return result;
      } catch (error) {
        if (mine === number.current) setState({ input: null, result: null, error: toApiError(error), pending: false });
        return null;
      }
    },
    [ask],
  );
  const invalidate = useCallback(() => {
    number.current += 1;
    setState({ input: null, result: null, error: null, pending: false });
  }, []);
  return { ...state, run, invalidate };
}
