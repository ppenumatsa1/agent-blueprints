import { ApiError } from "../api/client";

export interface ErrorDescription {
  message: string;
  reference: string | null;
}

/** Turns API failures into user-safe text; the server message is shown for business errors. */
export function describeError(error: unknown): ErrorDescription {
  if (!(error instanceof ApiError)) {
    return { message: "Something went wrong. Try again.", reference: null };
  }
  const reference = error.correlationId;
  if (error.status === 0) {
    return {
      message: "We couldn't reach the service. Check your connection and try again.",
      reference,
    };
  }
  if (error.status === 401) {
    return { message: "Your session has expired. Sign in again.", reference };
  }
  if (error.status === 403) {
    return { message: "You don't have access to this.", reference };
  }
  if (error.status >= 500) {
    return { message: "The service is temporarily unavailable. Try again shortly.", reference };
  }
  return { message: error.message, reference };
}
