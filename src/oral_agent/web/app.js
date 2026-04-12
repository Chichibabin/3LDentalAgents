const state = {
  conversationId: null,
  eventSource: null,
  processing: false,
};

const chatLog = document.getElementById("chat-log");
const eventLog = document.getElementById("event-log");
const summaryJson = document.getElementById("summary-json");
const conversationIdEl = document.getElementById("conversation-id");
const form = document.getElementById("composer");
const input = document.getElementById("message-input");
const sendButton = document.getElementById("send-button");
const newConversationButton = document.getElementById("new-conversation");

async function createConversation() {
  const response = await fetch("/api/conversations", { method: "POST" });
  const data = await response.json();
  state.conversationId = data.conversation_id;
  conversationIdEl.textContent = data.conversation_id;
  chatLog.innerHTML = "";
  eventLog.innerHTML = "";
  summaryJson.textContent = "{}";
  connectEvents();
}

function connectEvents() {
  if (state.eventSource) {
    state.eventSource.close();
  }
  state.eventSource = new EventSource(`/api/conversations/${state.conversationId}/events`);
  state.eventSource.onmessage = async (event) => {
    const data = JSON.parse(event.data);
    appendEvent(data);
    if (data.agent === "System" && data.phase === "complete") {
      state.processing = false;
      sendButton.disabled = false;
      input.disabled = false;
      await refreshState();
    }
    if (data.phase === "error") {
      state.processing = false;
      sendButton.disabled = false;
      input.disabled = false;
    }
  };
}

async function refreshState() {
  const response = await fetch(`/api/conversations/${state.conversationId}/state`);
  const data = await response.json();
  renderMessages(data.messages);
  summaryJson.textContent = JSON.stringify(data.last_state || {}, null, 2);
}

function renderMessages(messages) {
  chatLog.innerHTML = "";
  messages.forEach((message) => {
    const item = document.createElement("div");
    item.className = `message ${message.role}`;
    item.innerHTML = `<span class="role">${message.role === "user" ? "你" : "系统"}</span><p>${message.content}</p>`;
    chatLog.appendChild(item);
  });
  chatLog.scrollTop = chatLog.scrollHeight;
}

function appendEvent(event) {
  const item = document.createElement("div");
  item.className = `event ${event.phase}`;
  item.innerHTML = `
    <div class="event-head">
      <strong>${event.agent}</strong>
      <span>${event.phase}</span>
    </div>
    <p>${event.message}</p>
    ${event.payload && Object.keys(event.payload).length ? `<pre>${JSON.stringify(event.payload, null, 2)}</pre>` : ""}
  `;
  eventLog.prepend(item);
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const message = input.value.trim();
  if (!message || state.processing) return;
  state.processing = true;
  sendButton.disabled = true;
  input.disabled = true;
  await fetch(`/api/conversations/${state.conversationId}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  input.value = "";
});

newConversationButton.addEventListener("click", async () => {
  await createConversation();
});

createConversation();
