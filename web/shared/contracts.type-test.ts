import {
  CONVERSATION_SCHEMA_VERSION,
  MAX_ASSISTANT_RESPONSE_BYTES,
  MAX_CHAT_REQUEST_BODY_BYTES,
  MAX_CHAT_STREAM_EVENT_BYTES,
  MAX_CONVERSATION_MESSAGE_COUNT,
  MAX_ERROR_MESSAGE_CHARACTERS,
  MAX_MODEL_NAME_CODE_POINTS,
  MAX_USER_MESSAGE_CODE_POINTS,
} from "./contracts";
import type {
  ApiErrorResponse,
  AssistantMessage,
  ChatRequest,
  ChatStreamEvent,
  Conversation,
  HealthRequest,
  HealthResponse,
  ModelsRequest,
  ModelsResponse,
  UserMessage,
} from "./contracts";

type Equal<Left, Right> =
  (<Value>() => Value extends Left ? 1 : 2) extends
  (<Value>() => Value extends Right ? 1 : 2)
    ? true
    : false;
type Assert<Condition extends true> = Condition;

type _SchemaVersion = Assert<Equal<typeof CONVERSATION_SCHEMA_VERSION, 1>>;
type _RequestBytes = Assert<Equal<typeof MAX_CHAT_REQUEST_BODY_BYTES, 1_048_576>>;
type _MessageCount = Assert<Equal<typeof MAX_CONVERSATION_MESSAGE_COUNT, 200>>;
type _UserCodePoints = Assert<Equal<typeof MAX_USER_MESSAGE_CODE_POINTS, 32_000>>;
type _ModelCodePoints = Assert<Equal<typeof MAX_MODEL_NAME_CODE_POINTS, 256>>;
type _EventBytes = Assert<Equal<typeof MAX_CHAT_STREAM_EVENT_BYTES, 262_144>>;
type _ResponseBytes = Assert<Equal<typeof MAX_ASSISTANT_RESPONSE_BYTES, 4_194_304>>;
type _ErrorCharacters = Assert<Equal<typeof MAX_ERROR_MESSAGE_CHARACTERS, 256>>;

const userMessage: UserMessage = {
  id: "user-1",
  role: "user",
  content: "Hello",
  status: "complete",
  createdAt: "2025-01-01T00:00:00.000Z",
};

const assistantMessage: AssistantMessage = {
  id: "assistant-1",
  role: "assistant",
  content: "Hi",
  status: "complete",
  createdAt: "2025-01-01T00:00:01.000Z",
  associatedUserMessageId: userMessage.id,
};

const conversation: Conversation = {
  schemaVersion: CONVERSATION_SCHEMA_VERSION,
  id: "conversation-1",
  title: "Hello",
  selectedModel: "teddy-local",
  createdAt: "2025-01-01T00:00:00.000Z",
  updatedAt: "2025-01-01T00:00:01.000Z",
  messages: [userMessage, assistantMessage],
};

const healthRequest = {} satisfies HealthRequest;
const modelsRequest = {} satisfies ModelsRequest;
const healthResponse = { status: "ok" } satisfies HealthResponse;
const modelsResponse = { models: ["teddy-local"] } satisfies ModelsResponse;

const chatRequest = {
  model: "teddy-local",
  messages: [
    { role: "user", content: "Hello" },
    { role: "assistant", content: "Hi" },
    { role: "user", content: "Continue" },
  ],
} satisfies ChatRequest;

const events = [
  { type: "start", requestId: "request-1" },
  { type: "delta", content: "Hi" },
  { type: "done" },
  {
    type: "error",
    code: "incomplete_stream",
    message: "The response ended before completion.",
    retryable: true,
  },
] satisfies ChatStreamEvent[];

const errorResponse = {
  error: {
    code: "invalid_request",
    message: "Request validation failed.",
  },
} satisfies ApiErrorResponse;

const forbiddenSystemMessage = {
  model: "teddy-local",
  messages: [
    {
      // @ts-expect-error System messages are outside the browser-visible contract.
      role: "system",
      content: "Hidden instruction",
    },
  ],
} satisfies ChatRequest;

const forbiddenOptions = {
  model: "teddy-local",
  messages: [{ role: "user", content: "Hello" }],
  // @ts-expect-error Arbitrary generation options are not accepted.
  options: { temperature: 0 },
} satisfies ChatRequest;

const forbiddenTarget = {
  model: "teddy-local",
  messages: [{ role: "user", content: "Hello" }],
  // @ts-expect-error Browser requests cannot select an upstream URL.
  url: "http://example.invalid/api/chat",
} satisfies ChatRequest;

const forbiddenDocumentContext = {
  model: "teddy-local",
  messages: [{ role: "user", content: "Hello" }],
  // @ts-expect-error Document context is outside this release.
  documentContext: "private document content",
} satisfies ChatRequest;

const nonEmptyHealthRequest = {
  // @ts-expect-error Health requests accept exactly an empty JSON object.
  detail: true,
} satisfies HealthRequest;

void conversation;
void healthRequest;
void modelsRequest;
void healthResponse;
void modelsResponse;
void chatRequest;
void events;
void errorResponse;
void forbiddenSystemMessage;
void forbiddenOptions;
void forbiddenTarget;
void forbiddenDocumentContext;
void nonEmptyHealthRequest;
