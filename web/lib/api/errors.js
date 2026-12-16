export class ApiError extends Error {
  constructor(
    status,
    code,
    message,
    requestId = null,
    details = null,
    body = null
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
    this.body = body;
  }
}

function getFirstValidationMessage(details) {
  if (Array.isArray(details) && details.length > 0) {
    const first = details[0];
    if (typeof first?.message === "string" && first.message) {
      return first.message;
    }
    if (typeof first?.msg === "string" && first.msg) {
      return first.msg;
    }
  }
  if (details && Array.isArray(details.errors) && details.errors.length > 0) {
    const first = details.errors[0];
    if (typeof first?.message === "string" && first.message) {
      return first.message;
    }
  }
  return null;
}

export function toFriendlyMessage(error) {
  if (!(error instanceof ApiError)) {
    return "Something went wrong. Please try again.";
  }

  if (error.code === "config") {
    return "The server address is not set.";
  }
  if (error.code === "timeout") {
    return "The server is taking too long. Please try again.";
  }
  if (error.code === "network" || error.status === 0) {
    return "Can't reach the Travio server. Check your internet and try again.";
  }
  if (error.status === 401) {
    return "Your session has expired. Please log in again.";
  }
  if (error.status === 403) {
    return "You don't have access to this.";
  }
  if (error.status === 404) {
    return "We couldn't find that.";
  }
  if (error.status === 422) {
    return getFirstValidationMessage(error.details) || "Some details are not valid.";
  }
  if (error.status === 429) {
    return "Too many requests. Please wait a moment.";
  }
  if (error.status >= 500) {
    const base = "Something went wrong on our side. Please try again.";
    return error.requestId ? `${base} (Ref: ${error.requestId})` : base;
  }

  return error.message || "Something went wrong. Please try again.";
}
