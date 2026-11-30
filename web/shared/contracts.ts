/**
 * Browser-visible data contracts shared by the Vue client and the confined
 * backend. Keep runtime configuration and upstream-only data out of this file.
 */

export const CONVERSATION_SCHEMA_VERSION = 1 as const;

export const MAX_CHAT_REQUEST_BODY_BYTES = 1_048_576 as const;
export const MAX_CONVERSATION_MESSAGE_COUNT = 200 as const;
export const MAX_USER_MESSAGE_CODE_POINTS = 32_000 as const;
export const MAX_MODEL_NAME_CODE_POINTS = 256 as const;
export const MAX_CHAT_STREAM_EVENT_BYTES = 262_144 as const;
export const MAX_ASSISTANT_RESPONSE_BYTES = 4_194_304 as const;
export const MAX_ERROR_MESSAGE_CHARACTERS = 256 as const;

export type MessageRole = "user" | "assistant";
export type MessageStatus =
  | "complete"
  | "streaming"
  | "failed"
  | "interrupted";

interface MessageBase {
  id: string;
  content: string;
  createdAt: string;
}

export interface UserMessage extends MessageBase {
  role: "user";
  status: "complete";
}

export interface AssistantMessage extends MessageBase {
  role: "assistant";
  status: MessageStatus;
  associatedUserMessageId: string;
}

export type Message = UserMessage | AssistantMessage;

export interface Conversation {
  schemaVersion: typeof CONVERSATION_SCHEMA_VERSION;
  id: string;
  title: string;
  selectedModel: string | null;
  createdAt: string;
  updatedAt: string;
  messages: Message[];
}

/** An exact empty JSON object for health and model-list requests. */
export type EmptyApiRequest = Record<string, never>;
export type HealthRequest = EmptyApiRequest;
export type ModelsRequest = EmptyApiRequest;

export interface HealthResponse {
  status: "ok";
}

export interface ModelsResponse {
  models: string[];
}

/**
 * The only message shape accepted on the chat wire. Browser-only metadata is
 * intentionally excluded.
 */
export interface ChatMessage {
  role: MessageRole;
  content: string;
}

/**
 * The complete browser chat request. Exact-field validation is enforced by the
 * backend at the JSON trust boundary.
 */
export interface ChatRequest {
  model: string;
  messages: ChatMessage[];
}

export type ChatStreamErrorCode =
  | "ollama_unavailable"
  | "ollama_timeout"
  | "ollama_rejected"
  | "invalid_ollama_response"
  | "incomplete_stream"
  | "response_too_large";

export type ApiErrorCode =
  | "forbidden"
  | "invalid_request"
  | "unsupported_media_type"
  | "request_too_large"
  | "too_many_messages"
  | "message_too_long"
  | "invalid_model"
  | "model_not_installed"
  | "not_found"
  | "method_not_allowed"
  | "too_many_requests"
  | "shutting_down"
  | "ollama_unavailable"
  | "ollama_timeout"
  | "ollama_rejected"
  | "invalid_ollama_response"
  | "incomplete_stream"
  | "response_too_large"
  | "internal_error";

/** Error messages must not exceed MAX_ERROR_MESSAGE_CHARACTERS. */
export interface BoundedApiError {
  code: ApiErrorCode;
  message: string;
}

export interface ApiErrorResponse {
  error: BoundedApiError;
}

export type ChatStreamEvent =
  | { type: "start"; requestId: string }
  | { type: "delta"; content: string }
  | { type: "done" }
  | {
      type: "error";
      code: ChatStreamErrorCode;
      message: string;
      retryable: boolean;
    };
