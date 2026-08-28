/**
 * Modular Frontend Chat Logic with MCP & Gemini Backend Integration
 */

const API_BASE = (window.location.protocol.startsWith("http") && window.location.port !== "3000")
    ? window.location.origin
    : "http://127.0.0.1:8000";

// State
let chatHistory = [];
let isProcessing = false;

// DOM Elements
const chatHistoryContainer = document.getElementById("chat-history");
const chatForm = document.getElementById("chat-form");
const userInput = document.getElementById("user-input");
const sendBtn = document.getElementById("send-btn");
const mcpStatusPill = document.getElementById("mcp-status-pill");
const mcpStatusText = document.getElementById("mcp-status-text");
const toolsToggleBtn = document.getElementById("tools-toggle-btn");
const toolsDrawer = document.getElementById("tools-drawer");
const toolsList = document.getElementById("tools-list");

// Initialize on page load
document.addEventListener("DOMContentLoaded", () => {
    checkServerHealth();
    setupEventListeners();
});

function setupEventListeners() {
    // Submit form
    chatForm.addEventListener("submit", (e) => {
        e.preventDefault();
        handleSendMessage();
    });

    // Enter key submits (Shift+Enter adds newline)
    userInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            handleSendMessage();
        }
    });

    // Auto-resize textarea
    userInput.addEventListener("input", () => {
        userInput.style.height = "auto";
        userInput.style.height = Math.min(userInput.scrollHeight, 140) + "px";
    });

    // Tools drawer toggle
    toolsToggleBtn.addEventListener("click", () => {
        toolsDrawer.classList.toggle("hidden");
    });

    // Prompt suggestion chips
    document.querySelectorAll(".prompt-suggestion").forEach((btn) => {
        btn.addEventListener("click", () => {
            const promptText = btn.querySelector(".font-medium").innerText.replace(/^"|"$/g, "");
            userInput.value = promptText;
            userInput.focus();
            handleSendMessage();
        });
    });
}

/**
 * Checks backend health and MCP server connectivity
 */
async function checkServerHealth() {
    try {
        const resp = await fetch(`${API_BASE}/api/health`);
        if (!resp.ok) throw new Error("Health check failed");
        const data = await resp.json();

        if (data.mcp_server === "connected") {
            mcpStatusPill.className = "flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/30";
            mcpStatusText.textContent = `MCP Connected (${data.available_tools_count} tools)`;
            fetchAvailableTools();
        } else {
            mcpStatusPill.className = "flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-500/10 text-amber-400 border border-amber-500/30";
            mcpStatusText.textContent = "MCP Disconnected";
        }
    } catch (err) {
        mcpStatusPill.className = "flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-rose-500/10 text-rose-400 border border-rose-500/30";
        mcpStatusText.textContent = "Backend Offline";
    }
}

/**
 * Fetches tool metadata from backend and renders into tools drawer
 */
async function fetchAvailableTools() {
    try {
        const resp = await fetch(`${API_BASE}/api/tools`);
        if (!resp.ok) return;
        const data = await resp.json();
        toolsList.innerHTML = "";

        data.tools.forEach((tool) => {
            const card = document.createElement("div");
            card.className = "p-2.5 bg-slate-800 rounded-lg border border-slate-700/80";
            card.innerHTML = `
                <div class="font-mono text-indigo-300 font-semibold mb-1 flex items-center gap-1">
                    <span class="w-1.5 h-1.5 rounded-full bg-indigo-400"></span>
                    ${escapeHtml(tool.name)}
                </div>
                <div class="text-[11px] text-slate-400 leading-snug">${escapeHtml(tool.description)}</div>
            `;
            toolsList.appendChild(card);
        });
    } catch (err) {
        console.error("Could not fetch tools:", err);
    }
}

/**
 * Main message handler
 */
async function handleSendMessage() {
    const text = userInput.value.trim();
    if (!text || isProcessing) return;

    // Reset input
    userInput.value = "";
    userInput.style.height = "auto";

    // Hide welcome banner after first message
    const welcomeCard = document.getElementById("welcome-card");
    if (welcomeCard) welcomeCard.style.display = "none";

    // Append User message to UI & history
    appendMessage("user", text);
    chatHistory.push({ role: "user", content: text });

    // Set Loading State
    isProcessing = true;
    sendBtn.disabled = true;
    const loadingEl = renderLoadingIndicator();
    scrollToBottom();

    try {
        const response = await fetch(`${API_BASE}/api/chat`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                message: text,
                history: chatHistory.slice(-10) // Send recent context
            })
        });

        loadingEl.remove();

        if (!response.ok) {
            const errData = await response.json().catch(() => ({ detail: response.statusText }));
            throw new Error(errData.detail || "Server error occurred");
        }

        const data = await response.json();
        
        // Append Model Response to UI & History
        appendMessage("model", data.reply, data.tools_used || []);
        chatHistory.push({ role: "model", content: data.reply });

    } catch (error) {
        if (loadingEl) loadingEl.remove();
        appendErrorMessage(`Failed to reach the server: ${error.message}`);
    } finally {
        isProcessing = false;
        sendBtn.disabled = false;
        userInput.focus();
        scrollToBottom();
    }
}

/**
 * Renders user or AI message into DOM
 */
function appendMessage(role, text, toolsUsed = []) {
    const wrapper = document.createElement("div");
    wrapper.className = "flex gap-3 text-sm animate-fade-in";

    if (role === "user") {
        wrapper.classList.add("justify-end");
        wrapper.innerHTML = `
            <div class="max-w-[80%] bg-indigo-600 text-white px-4 py-3 rounded-2xl rounded-tr-none shadow-sm leading-relaxed">
                ${escapeHtml(text).replace(/\n/g, "<br>")}
            </div>
            <div class="flex-none h-8 w-8 rounded-full bg-indigo-500/30 border border-indigo-400/40 flex items-center justify-center text-xs font-semibold text-indigo-200">
                You
            </div>
        `;
    } else {
        // AI message with tool calls indicator
        wrapper.classList.add("justify-start");
        
        let toolCallsHtml = "";
        if (toolsUsed && toolsUsed.length > 0) {
            toolCallsHtml = `
                <div class="mb-3 space-y-1.5">
                    <div class="text-[11px] font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                        <svg class="w-3.5 h-3.5 text-indigo-400 animate-spin" fill="none" viewBox="0 0 24 24">
                            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
                        </svg>
                        MCP Tools Executed:
                    </div>
                    ${toolsUsed.map(tool => `
                        <details class="bg-slate-900/80 rounded-lg border border-slate-700/80 text-xs overflow-hidden">
                            <summary class="cursor-pointer px-3 py-1.5 font-mono text-indigo-300 hover:bg-slate-800/50 flex items-center justify-between">
                                <span>🔧 ${escapeHtml(tool.name)}</span>
                                <span class="text-[10px] text-slate-500">View I/O</span>
                            </summary>
                            <div class="p-2.5 border-t border-slate-700/80 bg-slate-950/60 font-mono text-[11px] space-y-1.5">
                                <div><span class="text-slate-500">Args:</span> <span class="text-amber-300">${escapeHtml(JSON.stringify(tool.args))}</span></div>
                                <div><span class="text-slate-500">Result:</span> <pre class="text-slate-300 whitespace-pre-wrap mt-0.5">${escapeHtml(tool.result)}</pre></div>
                            </div>
                        </details>
                    `).join("")}
                </div>
            `;
        }

        const parsedContent = typeof marked !== "undefined" ? marked.parse(text) : escapeHtml(text);

        wrapper.innerHTML = `
            <div class="flex-none h-8 w-8 rounded-full bg-gradient-to-tr from-violet-600 to-indigo-600 flex items-center justify-center text-xs font-semibold text-white shadow-md shadow-indigo-500/20">
                AI
            </div>
            <div class="max-w-[85%] bg-slate-800/90 border border-slate-700/80 px-4 py-3.5 rounded-2xl rounded-tl-none text-slate-200 leading-relaxed shadow-sm">
                ${toolCallsHtml}
                <div class="prose prose-invert prose-sm max-w-none prose-pre:bg-slate-900 prose-pre:border prose-pre:border-slate-700 prose-p:my-1.5 prose-headings:my-2">
                    ${parsedContent}
                </div>
            </div>
        `;
    }

    chatHistoryContainer.appendChild(wrapper);
    return wrapper;
}

/**
 * Displays active loading wave
 */
function renderLoadingIndicator() {
    const el = document.createElement("div");
    el.className = "flex gap-3 text-sm justify-start items-center animate-fade-in";
    el.innerHTML = `
        <div class="flex-none h-8 w-8 rounded-full bg-gradient-to-tr from-violet-600 to-indigo-600 flex items-center justify-center text-xs font-semibold text-white shadow-md">
            AI
        </div>
        <div class="bg-slate-800 border border-slate-700 px-4 py-3 rounded-2xl rounded-tl-none text-slate-400 flex items-center gap-1.5">
            <span class="text-xs mr-1 text-slate-300">Thinking & checking tools</span>
            <span class="w-1.5 h-1.5 rounded-full bg-indigo-400 dot-1"></span>
            <span class="w-1.5 h-1.5 rounded-full bg-indigo-400 dot-2"></span>
            <span class="w-1.5 h-1.5 rounded-full bg-indigo-400 dot-3"></span>
        </div>
    `;
    chatHistoryContainer.appendChild(el);
    return el;
}

/**
 * Displays error message banner in chat
 */
function appendErrorMessage(msg) {
    const el = document.createElement("div");
    el.className = "p-3 bg-rose-500/10 border border-rose-500/30 rounded-xl text-xs text-rose-300 flex items-center gap-2";
    el.innerHTML = `
        <svg class="w-4 h-4 text-rose-400 flex-none" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
        <span>${escapeHtml(msg)}</span>
    `;
    chatHistoryContainer.appendChild(el);
}

function scrollToBottom() {
    chatHistoryContainer.scrollTo({
        top: chatHistoryContainer.scrollHeight,
        behavior: "smooth"
    });
}

function escapeHtml(string) {
    if (!string) return "";
    return String(string)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}
