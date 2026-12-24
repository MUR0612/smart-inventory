/** What went wrong with a request, and what that means for the data. */

/**
 * not_committed: nothing was changed.
 * unknown: the change may have been stored. Read the current state before anything else and never send it again blindly.
 */
export type Outcome = "not_committed" | "unknown";

/** NETWORK_ERROR and INVALID_RESPONSE are found by the client; every other code comes from the server (API_SPEC). */
export const NETWORK_ERROR = "NETWORK_ERROR";
export const INVALID_RESPONSE = "INVALID_RESPONSE";

export class ApiError extends Error {
  override readonly name = "ApiError";
  readonly code: string;
  /** 0 when there was no answer. */
  readonly status: number;
  readonly details: Readonly<Record<string, unknown>>;
  readonly outcome: Outcome;

  constructor(code: string, status: number, outcome: Outcome, details: Record<string, unknown> = {}) {
    super(code);
    this.code = code;
    this.status = status;
    this.outcome = outcome;
    this.details = details;
  }
}

export type FailureKind = "unknown" | "conflict" | "confirmation" | "duplicate" | "validation" | "network" | "other";

const KINDS: Record<string, FailureKind> = {
  STALE_DATA_VERSION: "conflict",
  CONFIRMATION_MISMATCH: "confirmation",
  IMPORT_PREVIEW_STALE: "confirmation",
  POTENTIAL_DUPLICATE: "duplicate",
  DUPLICATE_MODEL: "duplicate",
  DUPLICATE_NAME: "duplicate",
  VALIDATION_ERROR: "validation",
  INVALID_QUANTITY: "validation",
  QUANTITY_OVERFLOW: "validation",
  NETWORK_ERROR: "network",
  INVALID_RESPONSE: "network",
  DATABASE_UNAVAILABLE: "network",
};

/** An unknown outcome always comes first: it decides what the user may do next. */
export function failureKind(error: ApiError): FailureKind {
  return error.outcome === "unknown" ? "unknown" : (KINDS[error.code] ?? "other");
}

export function toApiError(error: unknown): ApiError {
  return error instanceof ApiError ? error : new ApiError(INVALID_RESPONSE, 0, "unknown");
}
