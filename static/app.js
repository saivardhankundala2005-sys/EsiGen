// =========================================================================
// EMERSON ESIGEN - 3-PANEL AI WORKSTATION CLIENT (COPILOT / CHATGPT LAYOUT)
// =========================================================================

const STORAGE_KEY_PREFIX = "emerson_esigen_sessions_v2_";
const AUTH_TOKEN_KEY = "emerson_esigen_auth_token";
const AUTH_USER_KEY = "emerson_esigen_auth_user";

let currentUser = null;
let authMode = "login";
let sessions = [];
let currentSessionId = null;
let isSubmitting = false;

function getStorageKey() {
    const email = currentUser && currentUser.email ? currentUser.email.toLowerCase() : "guest";
    return `${STORAGE_KEY_PREFIX}${email}`;
}

function getAuthHeaders(extra = {}) {
    const token = localStorage.getItem(AUTH_TOKEN_KEY);
    return token ? { ...extra, Authorization: `Bearer ${token}` } : { ...extra };
}

document.addEventListener("DOMContentLoaded", () => {
    initAuthAndWorkspace();
    setupInputHandling();
});

async function initAuthAndWorkspace() {
    const token = localStorage.getItem(AUTH_TOKEN_KEY);
    if (!token) {
        showAuthModal("login");
        return;
    }
    try {
        const resp = await fetch("/api/auth/me?track_visit=1", {
            headers: getAuthHeaders()
        });
        if (!resp.ok) {
            localStorage.removeItem(AUTH_TOKEN_KEY);
            localStorage.removeItem(AUTH_USER_KEY);
            showAuthModal("login");
            return;
        }
        const data = await resp.json();
        setAuthenticatedUser(data.user, token);
    } catch (e) {
        const cachedUser = localStorage.getItem(AUTH_USER_KEY);
        if (cachedUser) {
            try {
                setAuthenticatedUser(JSON.parse(cachedUser), token);
                return;
            } catch {}
        }
        showAuthModal("login");
    }
}

function setAuthenticatedUser(user, token) {
    currentUser = user;
    if (token) localStorage.setItem(AUTH_TOKEN_KEY, token);
    localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));

    const modal = document.getElementById("authModal");
    if (modal) modal.style.display = "none";

    const footer = document.getElementById("userProfileFooter");
    const nameEl = document.getElementById("userDisplayName");
    const emailEl = document.getElementById("userDisplayEmail");
    const avatarEl = document.getElementById("userAvatarInitials");
    if (footer) footer.style.display = "flex";
    if (nameEl) nameEl.textContent = user.name || "Engineer";
    if (emailEl) emailEl.textContent = user.email || "";
    if (avatarEl) avatarEl.textContent = (user.name || user.email || "U").trim().charAt(0).toUpperCase();

    initSessions();
}

function showAuthModal(mode = "login") {
    switchAuthTab(mode);
    const modal = document.getElementById("authModal");
    if (modal) modal.style.display = "flex";
}

function switchAuthTab(mode) {
    authMode = mode;
    const isSignup = mode === "signup";
    const tabIn = document.getElementById("tabSignIn");
    const tabUp = document.getElementById("tabSignUp");
    const signupFields = document.getElementById("signupFields");
    const heading = document.getElementById("authHeading");
    const submitBtn = document.getElementById("authSubmitBtn");
    const errEl = document.getElementById("authErrorMsg");
    const nameInput = document.getElementById("authName");

    if (tabIn) tabIn.classList.toggle("active", !isSignup);
    if (tabUp) tabUp.classList.toggle("active", isSignup);
    if (signupFields) signupFields.style.display = isSignup ? "block" : "none";
    if (nameInput) nameInput.required = isSignup;
    if (heading) heading.textContent = isSignup ? "Create your EsiGen account" : "Sign in to EsiGen";
    if (submitBtn) submitBtn.textContent = isSignup ? "Create Account & Continue" : "Sign In";
    if (errEl) errEl.style.display = "none";
}

async function handleAuthSubmit(event) {
    if (event) event.preventDefault();
    const email = (document.getElementById("authEmail")?.value || "").trim();
    const password = document.getElementById("authPassword")?.value || "";
    const name = (document.getElementById("authName")?.value || "").trim();
    const department = (document.getElementById("authDepartment")?.value || "Engineering").trim();
    const errEl = document.getElementById("authErrorMsg");
    const submitBtn = document.getElementById("authSubmitBtn");

    if (errEl) errEl.style.display = "none";
    if (submitBtn) submitBtn.disabled = true;

    const endpoint = authMode === "signup" ? "/api/auth/signup" : "/api/auth/login";
    const body = authMode === "signup"
        ? { name, email, password, department }
        : { email, password };

    try {
        const resp = await fetch(endpoint, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body)
        });
        const data = await resp.json();
        if (!resp.ok) {
            throw new Error(data.detail || "Authentication failed.");
        }
        setAuthenticatedUser(data.user, data.token);
    } catch (err) {
        if (errEl) {
            errEl.textContent = err.message || "Unable to authenticate.";
            errEl.style.display = "block";
        }
    } finally {
        if (submitBtn) submitBtn.disabled = false;
    }
}

function logoutUser() {
    localStorage.removeItem(AUTH_TOKEN_KEY);
    localStorage.removeItem(AUTH_USER_KEY);
    currentUser = null;
    sessions = [];
    currentSessionId = null;

    const footer = document.getElementById("userProfileFooter");
    if (footer) footer.style.display = "none";
    renderHistoryList();
    renderChatView();
    resetInspectorPanel();
    showAuthModal("login");
}

// =========================================================================
// 1. SESSION MANAGEMENT & LOCALSTORAGE PERSISTENCE
// =========================================================================

function formatBrochureTitle(src) {
    let t = (src.title || "").replace(/^\d+\.\s*/, "").split("[")[0].trim();
    const file = (src.source_file || "").toLowerCase();
    const docId = (src.doc_id || "").toLowerCase();
    
    // Canonical name mappings (verified against document contents)
    if (file.includes("d352895x012") || docId.includes("d352895x012")) return "DeltaV™ PipelineStudio™ Simulation Data Sheet (D352895X012)";
    if (file.includes("d351555x012") || docId.includes("d351555x012")) return "DeltaV™ PipelineStudio™ Software Data Sheet (D351555X012)";
    if (file.includes("pipelinestudio-brochure")) return "DeltaV™ PipelineStudio™ Simulation Overview Brochure";
    if (file.includes("d352555x012") || docId.includes("d352555x012")) return "DeltaV™ PipelineManager™ Leak Detection & RTTM Data Sheet (D352555X012)";
    if (file.includes("d352896x012") || docId.includes("d352896x012")) return "DeltaV™ PipelineManager™ Batch Tracking Data Sheet (D352896X012)";
    if (file.includes("d352891x012") || docId.includes("d352891x012")) return "DeltaV™ PipelineManager™ Optimization Data Sheet (D352891X012)";
    if (file.includes("d352892x012") || docId.includes("d352892x012")) return "DeltaV™ O2CManager™ Software for Gas Shippers & Merchants Data Sheet (D352892X012)";
    if (file.includes("d352893x012") || docId.includes("d352893x012")) return "DeltaV™ SchedulingManager™ Software for Liquids Pipelines Data Sheet (D352893X012)";
    if (file.includes("d352558x012") || docId.includes("d352558x012")) return "DeltaV™ SchedulingManager™ Software for Terminals Data Sheet (D352558X012)";
    if (file.includes("d352416x012") || docId.includes("d352416x012")) return "DeltaV™ TerminalManager™ Solutions Data Sheet (D352416X012)";
    if (file.includes("d352894x012") || docId.includes("d352894x012")) return "DeltaV™ O2CManager™ Gas Transmission & Distribution Data Sheet (D352894X012)";
    if (file.includes("d352900x012") || docId.includes("d352900x012")) return "DeltaV™ O2CManager™ Software for Liquids Terminals Data Sheet (D352900X012)";
    if (file.includes("d352902x012") || docId.includes("d352902x012")) return "DeltaV™ O2CManager™ Software for Liquids Pipelines Data Sheet (D352902X012)";
    if (file.includes("d301862x012") || docId.includes("d301862x012")) return "DeltaV™ FB3000 Remote Terminal Unit (RTU) Data Sheet (D301862X012)";
    if (file.includes("d301861x012") || docId.includes("d301861x012")) return "DeltaV™ FBxDesigner™ Programming Software Data Sheet (D301861X012)";
    if (file.includes("d301735x012") || docId.includes("d301735x012")) return "DeltaV™ FBxConnect™ Configuration Software Data Sheet (D301735X012)";
    if (file.includes("d301952x012") || docId.includes("d301952x012")) return "DeltaV™ FB3000E Remote Terminal Unit Data Sheet (D301952X012)";
    if (file.includes("pipelinemanager-brochure")) return "DeltaV™ PipelineManager™ Software Suite Brochure";
    if (file.includes("the-power-of-proactivity")) return "World Pipelines: The Power of Proactivity in Leak Detection";
    if (file.includes("navigating-complex-lng")) return "Hydrocarbon Processing: Navigating the Complex LNG Value Chain";

    // Fallback if title is raw "Page X" or "D351555X012 Pipelinestudio"
    if (/^page\s*\d+/i.test(t) || !t || /can't find that page/i.test(t) || /part/i.test(t)) {
        if (src.product_suite) return `${src.product_suite} Technical Data Sheet`;
        const base = file.split('/').pop().replace(/\.pdf$/i, '').replace(/[-_]/g, ' ');
        return `Emerson ${base.charAt(0).toUpperCase() + base.slice(1)} Documentation`;
    }
    
    if (t.toLowerCase().startsWith("d351555x012")) {
        return "DeltaV™ PipelineStudio™ Software Data Sheet (D351555X012)";
    }
    return t;
}

function deduplicateSourceDetails(sources) {
    if (!sources || !Array.isArray(sources)) return [];
    const seenTitles = new Set();
    const seenFiles = new Set();
    const unique = [];
    sources.forEach(src => {
        const cleanTitle = formatBrochureTitle(src);
        src.title = cleanTitle;
        
        const titleKey = cleanTitle.toLowerCase().trim().replace(/[^a-z0-9]/g, "");
        const fileKey = (src.source_file || "").replace(/\\/g, "/").toLowerCase().trim();
        
        // Strict deduplication: Exactly 1 card per unique document
        if (titleKey && seenTitles.has(titleKey)) return;
        if (fileKey && fileKey !== "unknown" && seenFiles.has(fileKey)) return;
        
        if (titleKey) seenTitles.add(titleKey);
        if (fileKey && fileKey !== "unknown") seenFiles.add(fileKey);
        
        unique.push(src);
    });
    return unique;
}

function initSessions() {
    sessions = [];
    try {
        const stored = localStorage.getItem(getStorageKey());
        if (stored) {
            sessions = JSON.parse(stored);
            sanitizeSessionList();
            saveLocalSessionsOnly();
        }
    } catch (e) {
        console.error("Failed to load sessions from localStorage", e);
        sessions = [];
    }

    if (sessions.length > 0) {
        loadSession(sessions[0].id);
    } else {
        createNewSession();
    }

    renderHistoryList();
    syncSessionsFromCloud();
}

function sanitizeSessionList() {
    sessions.forEach(sess => {
        if (sess.messages) {
            sess.messages.forEach(msg => {
                if (msg.source_details) {
                    msg.source_details = deduplicateSourceDetails(msg.source_details);
                }
            });
        }
        if (sess.lastInspection && sess.lastInspection.source_details) {
            sess.lastInspection.source_details = deduplicateSourceDetails(sess.lastInspection.source_details);
        }
    });
    let foundEmpty = false;
    sessions = sessions.filter(s => {
        const isEmpty = !s.messages || s.messages.length === 0;
        if (isEmpty) {
            if (!foundEmpty) {
                foundEmpty = true;
                return true;
            }
            return false;
        }
        return true;
    });
}

function saveLocalSessionsOnly() {
    try {
        localStorage.setItem(getStorageKey(), JSON.stringify(sessions));
    } catch (e) {
        console.error("Failed to save sessions", e);
    }
}

function syncSessionToCloud(session) {
    if (!session || !session.messages || session.messages.length === 0) return;
    fetch("/api/sessions", {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify(session)
    }).catch(() => {});
}

async function syncSessionsFromCloud() {
    try {
        const resp = await fetch("/api/sessions", {
            headers: getAuthHeaders()
        });
        if (!resp.ok) return;
        const data = await resp.json();
        if (!data.enabled || !Array.isArray(data.sessions) || data.sessions.length === 0) return;

        const localById = new Map(sessions.map(s => [s.id, s]));
        let changed = false;
        data.sessions.forEach(cloudSess => {
            const localSess = localById.get(cloudSess.id);
            if (!localSess || (cloudSess.messages && cloudSess.messages.length > (localSess.messages || []).length)) {
                localById.set(cloudSess.id, cloudSess);
                changed = true;
            }
        });
        if (changed) {
            sessions = Array.from(localById.values()).sort((a, b) => {
                return new Date(b.updatedAt || b.createdAt || 0) - new Date(a.updatedAt || a.createdAt || 0);
            });
            sanitizeSessionList();
            saveLocalSessionsOnly();
            renderHistoryList();
            if (!getCurrentSession() && sessions.length > 0) {
                loadSession(sessions[0].id);
            }
        }
    } catch (e) {
        console.warn("Cloud session sync skipped:", e);
    }
}

function saveSessions() {
    saveLocalSessionsOnly();
    const current = getCurrentSession();
    if (current) syncSessionToCloud(current);
}

function getCurrentSession() {
    return sessions.find(s => s.id === currentSessionId);
}

function createNewSession() {
    const current = getCurrentSession();
    // Do not create duplicate empty sessions if user hasn't typed anything yet in current session
    if (current && (!current.messages || current.messages.length === 0)) {
        renderChatView();
        resetInspectorPanel();
        focusQueryInput();
        return;
    }

    // If any empty session already exists, switch to it instead of creating another
    const existingEmpty = sessions.find(s => !s.messages || s.messages.length === 0);
    if (existingEmpty) {
        loadSession(existingEmpty.id);
        focusQueryInput();
        return;
    }

    const newSession = {
        id: "sess_" + Date.now(),
        title: "New Technical Session",
        createdAt: new Date().toISOString(),
        messages: [],
        lastInspection: null
    };

    sessions.unshift(newSession);
    currentSessionId = newSession.id;
    saveSessions();

    renderHistoryList();
    renderChatView();
    resetInspectorPanel();
    focusQueryInput();
}

function loadSession(sessionId) {
    currentSessionId = sessionId;
    const session = getCurrentSession();
    if (!session) return;

    renderHistoryList();
    renderChatView();
    renderSessionInspector(session);

    focusQueryInput();
}

function deleteSession(sessionId, event) {
    if (event) event.stopPropagation();

    sessions = sessions.filter(s => s.id !== sessionId);
    saveLocalSessionsOnly();
    fetch(`/api/sessions/${encodeURIComponent(sessionId)}`, {
        method: "DELETE",
        headers: getAuthHeaders()
    }).catch(() => {});

    if (currentSessionId === sessionId) {
        if (sessions.length > 0) {
            loadSession(sessions[0].id);
        } else {
            createNewSession();
        }
    } else {
        renderHistoryList();
    }
}

function renderHistoryList(filterQuery = "") {
    const listEl = document.getElementById("historyList");
    if (!listEl) return;

    listEl.innerHTML = "";
    const filtered = filterQuery 
        ? sessions.filter(s => s.title.toLowerCase().includes(filterQuery.toLowerCase()))
        : sessions;

    if (filtered.length === 0) {
        listEl.innerHTML = `
            <div style="padding: 12px 10px; font-size: 0.74rem; color: #64748B; text-align: center;">
                No matching inquiries
            </div>
        `;
        return;
    }

    filtered.forEach(sess => {
        const isActive = sess.id === currentSessionId;
        const item = document.createElement("div");
        item.className = `history-item ${isActive ? "active" : ""}`;
        item.onclick = () => loadSession(sess.id);

        item.innerHTML = `
            <div class="history-item-left">
                <span class="history-icon">
                    <svg class="history-icon-svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path></svg>
                </span>
                <span class="history-title-text" title="${escapeHtml(sess.title)}">${escapeHtml(sess.title)}</span>
            </div>
            <button class="history-delete-btn" onclick="deleteSession('${sess.id}', event)" title="Delete session">✕</button>
        `;
        listEl.appendChild(item);
    });
}

function filterHistoryList(query) {
    renderHistoryList(query.trim());
}

// =========================================================================
// 2. CHAT STREAM RENDERING & UI UPDATES
// =========================================================================

function renderChatView() {
    const session = getCurrentSession();
    const welcomeContainer = document.getElementById("welcomeContainer");
    const messagesStream = document.getElementById("messagesStream");
    const activeTopicTitle = document.getElementById("activeTopicTitle");

    if (!session || session.messages.length === 0) {
        if (welcomeContainer) welcomeContainer.style.display = "flex";
        if (messagesStream) messagesStream.innerHTML = "";
        if (activeTopicTitle) activeTopicTitle.textContent = "New Technical Session";
        resetInspectorPanel();
        return;
    }

    if (welcomeContainer) welcomeContainer.style.display = "none";
    if (activeTopicTitle) activeTopicTitle.textContent = session.title;
    if (!messagesStream) return;

    messagesStream.innerHTML = "";
    let assistantCount = 0;
    session.messages.forEach(msg => {
        if (msg.role === "user") {
            appendUserBubble(msg.content, false);
        } else {
            assistantCount++;
            appendAssistantBubble(msg.content, msg.source_details || [], false, assistantCount, {
                query: msg.query || "",
                active_product: msg.active_product || ""
            });
        }
    });

    scrollChatToBottom();
}

function appendUserBubble(text, shouldScroll = true) {
    const stream = document.getElementById("messagesStream");
    const welcome = document.getElementById("welcomeContainer");
    if (welcome) welcome.style.display = "none";

    const row = document.createElement("div");
    row.className = "message-row-user";
    row.innerHTML = `
        <div class="user-bubble">
            ${escapeHtml(text)}
        </div>
    `;
    stream.appendChild(row);

    if (shouldScroll) scrollChatToBottom();
}

function renderMarkdownWithCitations(markdownText, sourceDetails = [], isStreaming = false) {
    let cleanedText = (markdownText || "")
        .replace(/\s*[【\[\(]\s*(?:Retrieved\s+)?(?:Evidence|Source)\s*\d+(?:\s*[,;\-–]\s*\d+)*\s*[】\]\)]/gi, "")
        .replace(/[ \t]+([.,;:!?])/g, "$1");
    let html = marked.parse(cleanedText);
    const sourceMap = new Map();
    (sourceDetails || []).forEach(src => {
        const docId = (src.doc_id || "").trim().toUpperCase();
        if (docId) sourceMap.set(docId, src);
        const match = (src.title || "").match(/\b(D\d{6}X\d{3})\b/i);
        if (match && !sourceMap.has(match[1].toUpperCase())) {
            sourceMap.set(match[1].toUpperCase(), src);
        }
    });

    html = html.replace(/\[([A-Z]\d{6}X\d{3})(?:\s*,?\s*p\.?\s*(\d+))?\]/gi, (full, code, citedPage) => {
        const upper = code.toUpperCase();
        const match = sourceMap.get(upper);
        let url = match && match.url && match.url !== "#" ? match.url : null;
        if (url && citedPage && url.toLowerCase().includes(".pdf")) {
            url = url.split("#")[0] + `#page=${citedPage}`;
        }
        const label = citedPage ? `${upper} p.${citedPage}` : upper;
        if (url) {
            return `<a href="${url}" target="_blank" class="citation-pill" title="Open ${escapeHtml(match.title || upper)}">${label} ↗</a>`;
        }
        return `<span class="citation-pill" onclick="focusInspectorSources(null)" title="View cited document ${label}">${label}</span>`;
    });

    if (isStreaming) {
        html += `<span class="streaming-cursor"></span>`;
    }
    return html;
}

function buildAssistantCardInnerHtml(parsedHtml, uniqueSources, targetTurnArg, msgMeta = {}) {
    const qAttr = escapeHtml(msgMeta.query || "");
    const pAttr = escapeHtml(msgMeta.active_product || "");
    const idxAttr = targetTurnArg;
    return `
        <div class="assistant-avatar" title="Emerson EsiGen Specialist">
            <img src="/static/images/emerson-icon.png" alt="Emerson" class="avatar-icon-img">
        </div>
        <div class="assistant-card" data-query="${qAttr}" data-product="${pAttr}" data-turn="${idxAttr}">
            <div class="assistant-meta-bar">
                <span class="assistant-name">
                    Emerson Specialist
                </span>
            </div>
            <div class="assistant-prose">
                ${parsedHtml}
            </div>
            <div class="assistant-actions-bar">
                <div class="action-buttons-left">
                    <button class="msg-action-btn" onclick="copyResponseText(this)" title="Copy answer text">
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>
                        <span>Copy</span>
                    </button>
                    <button class="msg-action-btn" onclick="exportResponseCsv(this)" title="Export specification table or points to CSV">
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="7 10 12 15 17 10"></polyline><line x1="12" y1="15" x2="12" y2="3"></line></svg>
                        <span>Export CSV</span>
                    </button>
                    <button class="msg-action-btn" onclick="focusInspectorSources(${targetTurnArg})" title="View brochures & official documents in right panel">
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>
                        <span>Brochures & Documents (${uniqueSources.length})</span>
                    </button>
                </div>
                <div class="action-feedback-right">
                    <span>Helpful?</span>
                    <button class="feedback-btn" onclick="sendFeedback(this, true)" title="Helpful">👍</button>
                    <button class="feedback-btn" onclick="sendFeedback(this, false)" title="Not helpful">👎</button>
                </div>
            </div>
        </div>
    `;
}

function appendAssistantBubble(answerHtml, sourceDetails = [], shouldScroll = true, turnIndex = null, msgMeta = {}) {
    const stream = document.getElementById("messagesStream");
    const row = document.createElement("div");
    row.className = "message-row-assistant";

    const uniqueSources = deduplicateSourceDetails(sourceDetails);
    const parsedHtml = renderMarkdownWithCitations(answerHtml, uniqueSources, false);
    const targetTurnArg = turnIndex !== null ? turnIndex : "null";

    row.innerHTML = buildAssistantCardInnerHtml(parsedHtml, uniqueSources, targetTurnArg, msgMeta);
    stream.appendChild(row);
    if (shouldScroll) scrollChatToBottom();
    return row;
}

function createStreamingAssistantBubble(sourceDetails = [], turnIndex = null, msgMeta = {}) {
    const stream = document.getElementById("messagesStream");
    const row = document.createElement("div");
    row.className = "message-row-assistant";

    const uniqueSources = deduplicateSourceDetails(sourceDetails);
    const targetTurnArg = turnIndex !== null ? turnIndex : "null";
    row.innerHTML = buildAssistantCardInnerHtml('<span class="streaming-cursor"></span>', uniqueSources, targetTurnArg, msgMeta);
    stream.appendChild(row);
    scrollChatToBottom();

    const proseEl = row.querySelector(".assistant-prose");
    return {
        row,
        update(markdownText, isStreaming = true) {
            if (proseEl) {
                proseEl.innerHTML = renderMarkdownWithCitations(markdownText, uniqueSources, isStreaming);
            }
            scrollChatToBottom();
        }
    };
}

function showLoadingIndicator() {
    const stream = document.getElementById("messagesStream");
    const loader = document.createElement("div");
    loader.className = "message-row-assistant";
    loader.id = "assistantLoader";
    loader.innerHTML = `
        <div class="assistant-avatar">
            <img src="/static/images/emerson-icon.png" alt="Emerson" class="avatar-icon-img">
        </div>
        <div class="assistant-loading-box">
            <div class="loading-spinner"></div>
        </div>
    `;
    stream.appendChild(loader);
    scrollChatToBottom();
}

function removeLoadingIndicator() {
    const loader = document.getElementById("assistantLoader");
    if (loader) loader.remove();
}

function scrollChatToBottom() {
    const viewport = document.getElementById("chatViewport");
    if (viewport) {
        viewport.scrollTop = viewport.scrollHeight;
    }
}

function clearCurrentChat() {
    const session = getCurrentSession();
    if (!session) return;

    session.messages = [];
    session.title = "New Technical Session";
    session.lastInspection = null;
    saveSessions();

    renderChatView();
    renderHistoryList();
    resetInspectorPanel();
    focusQueryInput();
}

// =========================================================================
// 3. QUERY SUBMISSION & BACKEND API INTERACTION
// =========================================================================

async function handleQuerySubmit(event) {
    if (event) event.preventDefault();
    if (isSubmitting) return;

    const input = document.getElementById("queryInput");
    const query = input.value.trim();
    if (!query) return;

    input.value = "";
    autoResizeInput(input);

    const session = getCurrentSession();
    if (!session) return;

    // Set topic title from first query if new
    if (session.messages.length === 0) {
        session.title = generateSessionTitle(query);
        saveSessions();
        renderHistoryList();
        const activeTopicTitle = document.getElementById("activeTopicTitle");
        if (activeTopicTitle) activeTopicTitle.textContent = session.title;
    }

    // Append User Message
    appendUserBubble(query, true);
    session.messages.push({ role: "user", content: query });
    saveSessions();

    // Build History for Contextual Continuity (strictly prior messages, retaining product tags)
    const priorMessages = session.messages.slice(0, -1);
    const historyPayload = priorMessages.slice(-6).map(m => ({
        role: m.role,
        content: m.content,
        product: m.active_product || m.product || null
    }));

    showLoadingIndicator();
    isSubmitting = true;

    try {
        const resp = await fetch("/api/chat/stream", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                query: query,
                history: historyPayload,
                top_k: 6
            })
        });

        removeLoadingIndicator();

        if (resp.ok && resp.body) {
            const assistantTurnIndex = session.messages.filter(m => m.role === "assistant").length + 1;
            const turnId = `turn_${assistantTurnIndex}_${Date.now()}`;

            let streamMeta = { source_details: [], active_product: null, confidence: 0, domain: null };
            let uniqueSources = [];
            let streamer = null;
            let accumulated = "";
            let finalAnswer = "";

            const reader = resp.body.getReader();
            const decoder = new TextDecoder("utf-8");
            let buffer = "";

            while (true) {
                const { value, done } = await reader.read();
                if (done) break;
                buffer += decoder.decode(value, { stream: true });

                const lines = buffer.split("\n");
                buffer = lines.pop() || "";

                for (const rawLine of lines) {
                    const line = rawLine.trim();
                    if (!line.startsWith("data:")) continue;
                    const jsonStr = line.slice(5).trim();
                    if (!jsonStr) continue;

                    let evt;
                    try { evt = JSON.parse(jsonStr); } catch { continue; }

                    if (evt.type === "meta") {
                        streamMeta = evt;
                        uniqueSources = deduplicateSourceDetails(evt.source_details || []);
                        streamer = createStreamingAssistantBubble(uniqueSources, assistantTurnIndex, {
                            query: query,
                            active_product: evt.active_product || ""
                        });
                        appendTurnToInspector({
                            query: query,
                            active_product: evt.active_product,
                            source_details: uniqueSources,
                            domain: evt.domain,
                            turnId: turnId
                        }, assistantTurnIndex, true);
                    } else if (evt.type === "token" && evt.delta) {
                        accumulated += evt.delta;
                        if (streamer) streamer.update(accumulated, true);
                    } else if (evt.type === "done") {
                        finalAnswer = evt.answer || accumulated;
                        if (streamer) streamer.update(finalAnswer, false);
                    } else if (evt.type === "error") {
                        throw new Error(evt.detail || "Streaming error");
                    }
                }
            }

            const finalText = finalAnswer || accumulated;
            if (streamer) streamer.update(finalText, false);

            const assistantMsg = {
                role: "assistant",
                content: finalText,
                source_details: uniqueSources,
                active_product: streamMeta.active_product,
                confidence: streamMeta.confidence,
                domain: streamMeta.domain,
                query: query,
                turnId: turnId
            };
            session.messages.push(assistantMsg);
            session.lastInspection = assistantMsg;
            saveSessions();
            isSubmitting = false;
        } else {
            isSubmitting = false;
            const err = await resp.json().catch(() => ({}));
            appendAssistantBubble(`⚠️ **Notice:** ${escapeHtml(err.detail || "Unable to complete technical query.")}`, [], true);
        }
    } catch (err) {
        removeLoadingIndicator();
        isSubmitting = false;
        appendAssistantBubble("⚠️ **Connection Error:** Could not contact the local Emerson knowledge base server at `http://localhost:8000`.", [], true);
    }
}

function sendStarterQuery(promptText) {
    const input = document.getElementById("queryInput");
    if (input) {
        input.value = promptText;
        handleQuerySubmit();
    }
}

function submitQuickChip(promptText) {
    const input = document.getElementById("queryInput");
    if (input) {
        input.value = promptText;
        handleQuerySubmit();
    }
}

function generateSessionTitle(query) {
    let q = query.toLowerCase();
    if (q.includes("floboss") || q.includes("s600")) return "FloBoss S600+ Specs";
    if (q.includes("fb3000") || q.includes("deltav fb")) return "DeltaV FB3000 RTU";
    if (q.includes("pipelinemanager") || q.includes("leak")) return "PipelineManager RTTM";
    if (q.includes("pipelinestudio") || q.includes("simulation")) return "PipelineStudio Simulation";
    if (q.includes("scada") || q.includes("openenterprise")) return "OpenEnterprise SCADA";
    if (q.includes("chromatograph") || q.includes("gc")) return "Gas Chromatographs";
    if (q.includes("roc800")) return "ROC800 Remote Controller";
    if (query.length > 28) return query.substring(0, 26) + "...";
    return query;
}

// =========================================================================
// =========================================================================
// 4. RIGHT SIDEBAR: CONTINUOUS BROCHURES, SCHEMATICS & HISTORY SCROLLER
// =========================================================================

function getProductMedia(product, query, primarySourceTitle = "") {
    const combined = ((product || "") + " " + (query || "") + " " + (primarySourceTitle || "")).toLowerCase();
    
    if (combined.includes("operations management") || combined.includes("midstream software") || combined.includes("midstream solutions")) {
        return {
            title: "DeltaV™ PipelineManager Suite",
            badge: "Operations Management",
            caption: "Integrated operations management, real-time transient modeling (RTTM), and pipeline simulation suite from Emerson.",
            imgUrl: "/static/images/products/pipelinemanager-leak-detection.jpg"
        };
    } else if (combined.includes("terminalmanager") || combined.includes("terminal automation") || combined.includes("load rack") || combined.includes("terminal logistics")) {
        return {
            title: "DeltaV™ TerminalManager Logistics",
            badge: "Terminal Automation",
            caption: "Inbound/outbound movements, planned transfers, and physical stock reconciliation from Emerson Terminal Solutions.",
            imgUrl: "/static/images/products/terminalmanager-terminal.jpg"
        };
    } else if (combined.includes("pipelinestudio") || combined.includes("hydraulic simulation") || combined.includes("transient simulation") || combined.includes("hydraulic modeling")) {
        return {
            title: "PipelineStudio™ Hydraulic Simulation",
            badge: "Network Topology",
            caption: "Official steady-state & transient simulation model interface from Emerson PipelineStudio Documentation.",
            imgUrl: "/static/images/products/pipelinestudio-simulation.jpg"
        };
    } else if (combined.includes("pipelinemanager") || combined.includes("leak") || combined.includes("rttm") || combined.includes("rupture")) {
        return {
            title: "DeltaV™ PipelineManager RTTM",
            badge: "Leak & Rupture Interface",
            caption: "Real-Time Transient Model (RTTM) continuous acoustic & mass balance monitoring from Emerson Technical Manual.",
            imgUrl: "/static/images/products/pipelinemanager-leak-detection.jpg"
        };
    } else if (combined.includes("floboss") || combined.includes("s600")) {
        return {
            title: "FloBoss™ S600+ Flow Computer",
            badge: "Fiscal Custody Transfer",
            caption: "Official panel-mount custody transfer instrumentation from Emerson Measurement Field Documentation.",
            imgUrl: "/static/images/products/floboss-s600.jpg"
        };
    } else if (combined.includes("fb3000") || combined.includes("fb 3000") || combined.includes("remote terminal unit") || combined.includes("fbxconnect") || combined.includes("fbxdesigner")) {
        return {
            title: "DeltaV™ FB3000 RTU Hardware",
            badge: "Product Drawing",
            caption: "Official controller drawing and modular assembly from Emerson DeltaV FB3000 Product Data Sheet D301862X012.",
            imgUrl: "/static/images/products/fb3000-rtu.jpg"
        };
    } else if (combined.includes("o2c") || combined.includes("order to cash") || combined.includes("order-to-cash") || combined.includes("shipper")) {
        return {
            title: "DeltaV™ O2CManager Architecture",
            badge: "Commercial O2C",
            caption: "Commercial energy logistics platform unifying nominations, ticketing, transport contracts, and billing settlements.",
            imgUrl: "/static/images/products/o2cmanager-logistics.jpg"
        };
    } else if (combined.includes("openenterprise") || combined.includes("scada")) {
        return {
            title: "OpenEnterprise SCADA Platform",
            badge: "Telemetry Network",
            caption: "Enterprise SCADA host architecture polling RTUs, flow computers, and chromatographs across radio and cellular links.",
            imgUrl: "/static/images/products/openenterprise-scada.jpg"
        };
    } else if (combined.includes("chromatograph") || combined.includes("rosemount") || combined.includes("370xa") || combined.includes("700xa") || combined.includes("gc")) {
        return {
            title: "Rosemount™ Gas Chromatograph",
            badge: "Measurement Instrument",
            caption: "Field-mounted process gas chromatograph system from Emerson Rosemount Gas Analysis Technical Manual.",
            imgUrl: "/static/images/products/rosemount-gc.jpg"
        };
    } else if (combined.includes("pipeline") || combined.includes("software") || combined.includes("scheduling")) {
        return {
            title: "DeltaV™ PipelineManager Suite",
            badge: "Midstream Software Suite",
            caption: "Integrated operations management, real-time transient modeling (RTTM), and pipeline simulation suite from Emerson.",
            imgUrl: "/static/images/products/pipelinemanager-leak-detection.jpg"
        };
    } else {
        return {
            title: "DeltaV™ FB3000 RTU Hardware",
            badge: "Product Drawing",
            caption: "Official hardware controller drawing from Emerson DeltaV FB3000 Technical Specifications.",
            imgUrl: "/static/images/products/fb3000-rtu.jpg"
        };
    }
}

function createSourceCardHtml(src) {
    const docType = src.doc_type || "Technical Document";
    const link = src.url && src.url !== "#" ? src.url : "#";
    let cleanTitle = (src.title || "Emerson Product").replace(/^\d+\.\s*/, "").split("[")[0].trim();
    
    // Canonical Title fallbacks
    if (cleanTitle.toLowerCase().startsWith("d351555x012")) {
        cleanTitle = "DeltaV™ PipelineStudio™ Software Data Sheet (D351555X012)";
    } else if (cleanTitle.toLowerCase().startsWith("d301862x012")) {
        cleanTitle = "DeltaV™ FB3000 Remote Terminal Unit Data Sheet (D301862X012)";
    } else if (cleanTitle.toLowerCase().startsWith("d301735x012")) {
        cleanTitle = "DeltaV™ FBxConnect™ Configuration Software Data Sheet (D301735X012)";
    }

    const baseLink = link.split("#")[0].toLowerCase();
    const isPdf = baseLink.endsWith(".pdf") || docType.toLowerCase().includes("pdf") || (src.source_file && src.source_file.toLowerCase().endsWith(".pdf"));
    const pageBadge = src.page ? ` · Page ${src.page}` : "";

    return `
        <div class="source-card">
            <div class="source-card-top">
                <span class="source-card-type">${isPdf ? "OFFICIAL PDF" : "DATA SHEET"}${pageBadge}</span>
                <span class="source-match-badge">${isPdf ? "Official Manual" : "Specification"}</span>
            </div>
            <div class="source-card-title">${escapeHtml(cleanTitle)}</div>
            <a href="${link}" target="_blank" class="source-card-link" title="Open official Emerson document in new tab">
                <span>${isPdf ? (src.page ? `Open PDF (Page ${src.page})` : "Open Official PDF Brochure") : "Open Specification Sheet"}</span>
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path><polyline points="15 3 21 3 21 9"></polyline><line x1="10" y1="14" x2="21" y2="3"></line></svg>
            </a>
        </div>
    `;
}

function toggleExtraSources(turnId, extraCount) {
    const drawer = document.getElementById("extraSources_" + turnId);
    const btn = document.getElementById("btnToggle_" + turnId);
    if (!drawer || !btn) return;

    const isHidden = drawer.style.display === "none";
    if (isHidden) {
        drawer.style.display = "flex";
        btn.classList.add("expanded");
        btn.innerHTML = `
            <span class="toggle-icon">▴</span>
            <span class="toggle-text">Show fewer sources</span>
        `;
    } else {
        drawer.style.display = "none";
        btn.classList.remove("expanded");
        btn.innerHTML = `
            <span class="toggle-icon">▾</span>
            <span class="toggle-text">View ${extraCount} more source${extraCount > 1 ? 's' : ''}</span>
        `;
    }
}

function buildSourcesSectionHtml(sources, blockId) {
    let sourcesHtml = "";
    if (!sources || sources.length === 0) {
        sourcesHtml = `
            <div class="empty-sources-msg" style="padding: 10px; font-size: 0.74rem;">
                <span>No specific brochures cited for this inquiry turn.</span>
            </div>
        `;
    } else {
        const mainSource = sources[0];
        const extraSources = sources.slice(1);
        const mainCardHtml = createSourceCardHtml(mainSource);

        let extraHtml = "";
        if (extraSources.length > 0) {
            const extraCardsHtml = extraSources.map(s => createSourceCardHtml(s)).join("");
            extraHtml = `
                <div class="extra-sources-drawer" id="extraSources_${blockId}" style="display: none;">
                    ${extraCardsHtml}
                </div>
                <button type="button" class="btn-toggle-more-sources" id="btnToggle_${blockId}" onclick="toggleExtraSources('${blockId}', ${extraSources.length})">
                    <span class="toggle-icon">▾</span>
                    <span class="toggle-text">View ${extraSources.length} more source${extraSources.length > 1 ? 's' : ''}</span>
                </button>
            `;
        }

        sourcesHtml = `
            <div class="sources-stack">
                ${mainCardHtml}
                ${extraHtml}
            </div>
        `;
    }

    return `
        <div class="section-title-row">
            <span class="section-heading">OFFICIAL BROCHURES & MANUALS</span>
            <span class="badge-count">${sources.length}</span>
        </div>
        ${sourcesHtml}
    `;
}

function getMediaTopicKey(media) {
    return `${(media.imgUrl || "").toLowerCase()}|${(media.title || "").toLowerCase()}`;
}

function getSourcesSignature(sources) {
    return (sources || []).map(s => (s.doc_id || s.title || s.url || "").toLowerCase().trim()).join("|");
}

function createInspectorTurnElement(turn, turnIndex) {
    const turnId = turn.turnId || `turn_${turnIndex}`;
    const sources = deduplicateSourceDetails(turn.source_details || []);
    const primaryTitle = sources.length > 0 ? sources[0].title : "";
    const media = getProductMedia(turn.active_product, turn.query, primaryTitle);
    const mediaKey = getMediaTopicKey(media);

    const turnDiv = document.createElement("div");
    turnDiv.className = "inspector-turn-block";
    turnDiv.id = `turnBlock_${turnId}`;
    turnDiv.dataset.blockId = turnId;
    turnDiv.dataset.mediaKey = mediaKey;
    turnDiv.dataset.sourceSig = getSourcesSignature(sources);
    turnDiv.dataset.firstTurn = String(turnIndex);
    turnDiv.dataset.turnIndices = `,${turnIndex},`;

    const querySummary = turn.query
        ? (turn.query.length > 36 ? turn.query.substring(0, 34) + "..." : turn.query)
        : media.title;

    turnDiv.innerHTML = `
        <div class="inspector-turn-header">
            <span class="inspector-turn-badge">Inquiry #${turnIndex}</span>
            <span class="inspector-turn-query" title="${escapeHtml(turn.query || '')}">${escapeHtml(querySummary)}</span>
        </div>
        <div class="schematic-card">
            <div class="schematic-card-header">
                <span class="schematic-title">${escapeHtml(media.title)}</span>
                <span class="schematic-badge">${escapeHtml(media.badge)}</span>
            </div>
            <div class="product-img-body">
                <img src="${media.imgUrl}" alt="${escapeHtml(media.title)}" class="official-product-img" loading="lazy" onclick="window.open('${media.imgUrl}', '_blank')" title="Click to view full image in new tab">
            </div>
            <div class="schematic-caption">${escapeHtml(media.caption)}</div>
        </div>
        <div class="inspector-turn-sources">
            ${buildSourcesSectionHtml(sources, turnId)}
        </div>
    `;

    return turnDiv;
}

function upsertOrAppendInspectorTurn(feed, turnData, turnIndex) {
    const sources = deduplicateSourceDetails(turnData.source_details || []);
    const primaryTitle = sources.length > 0 ? sources[0].title : "";
    const media = getProductMedia(turnData.active_product, turnData.query, primaryTitle);
    const mediaKey = getMediaTopicKey(media);
    const lastBlock = feed.lastElementChild && feed.lastElementChild.classList.contains("inspector-turn-block")
        ? feed.lastElementChild
        : null;

    // If an unverified/out-of-scope guardrail turn occurs after a valid product, leave the panel untouched
    const isOutOfScopeTurn = !turnData.active_product && sources.length === 0;
    if (lastBlock && isOutOfScopeTurn) {
        return lastBlock;
    }

    // If continuing on the same product/topic, keep the existing image constant and update source files only if changed
    if (lastBlock && lastBlock.dataset.mediaKey === mediaKey) {
        const blockId = lastBlock.dataset.blockId || `turn_${turnIndex}`;
        const firstTurn = lastBlock.dataset.firstTurn || String(turnIndex);
        const existingIndices = lastBlock.dataset.turnIndices || `,${firstTurn},`;
        if (!existingIndices.includes(`,${turnIndex},`)) {
            lastBlock.dataset.turnIndices = `${existingIndices}${turnIndex},`;
        }

        const badgeEl = lastBlock.querySelector(".inspector-turn-badge");
        if (badgeEl) {
            badgeEl.textContent = firstTurn === String(turnIndex) ? `Inquiry #${turnIndex}` : `Inquiry #${firstTurn}–#${turnIndex}`;
        }
        const queryEl = lastBlock.querySelector(".inspector-turn-query");
        if (queryEl && turnData.query) {
            const summary = turnData.query.length > 36 ? turnData.query.substring(0, 34) + "..." : turnData.query;
            queryEl.textContent = summary;
            queryEl.title = turnData.query;
        }

        const newSig = getSourcesSignature(sources);
        if (sources.length > 0 && newSig !== (lastBlock.dataset.sourceSig || "")) {
            const sourcesEl = lastBlock.querySelector(".inspector-turn-sources");
            if (sourcesEl) {
                sourcesEl.innerHTML = buildSourcesSectionHtml(sources, blockId);
                lastBlock.dataset.sourceSig = newSig;
            }
        }
        return lastBlock;
    }

    const el = createInspectorTurnElement(turnData, turnIndex);
    feed.appendChild(el);
    return el;
}

function appendTurnToInspector(turnData, turnIndex, shouldScroll = true) {
    const feed = document.getElementById("inspectorFeed");
    const emptyMsg = document.getElementById("emptyInspectorMsg");
    const scrollContainer = document.getElementById("inspectorScroll");

    if (emptyMsg) emptyMsg.style.display = "none";
    if (!feed) return;

    const targetEl = upsertOrAppendInspectorTurn(feed, turnData, turnIndex);

    if (shouldScroll && scrollContainer && targetEl) {
        setTimeout(() => {
            targetEl.scrollIntoView({ behavior: "smooth", block: "end" });
        }, 60);
    }
}

function renderSessionInspector(session) {
    const feed = document.getElementById("inspectorFeed");
    const emptyMsg = document.getElementById("emptyInspectorMsg");
    const scrollContainer = document.getElementById("inspectorScroll");

    if (!feed) return;
    feed.innerHTML = "";

    if (!session || !session.messages || session.messages.length === 0) {
        if (emptyMsg) emptyMsg.style.display = "block";
        return;
    }

    const turns = [];
    let lastUserQuery = "";
    session.messages.forEach(msg => {
        if (msg.role === "user") {
            lastUserQuery = msg.content;
        } else if (msg.role === "assistant") {
            turns.push({
                query: msg.query || lastUserQuery,
                active_product: msg.active_product,
                source_details: msg.source_details || [],
                domain: msg.domain,
                turnId: msg.turnId || `turn_${turns.length + 1}`
            });
        }
    });

    if (turns.length === 0) {
        if (emptyMsg) emptyMsg.style.display = "block";
        return;
    }

    if (emptyMsg) emptyMsg.style.display = "none";
    turns.forEach((turn, idx) => {
        upsertOrAppendInspectorTurn(feed, turn, idx + 1);
    });

    if (scrollContainer) {
        setTimeout(() => {
            scrollContainer.scrollTop = scrollContainer.scrollHeight;
        }, 60);
    }
}

function resetInspectorPanel() {
    const feed = document.getElementById("inspectorFeed");
    const emptyMsg = document.getElementById("emptyInspectorMsg");
    if (feed) feed.innerHTML = "";
    if (emptyMsg) emptyMsg.style.display = "block";
}

function updateInspectorPanel(data) {
    if (!data) return;
    const session = getCurrentSession();
    if (session) {
        renderSessionInspector(session);
    }
}

function focusInspectorSources(turnIndex) {
    const layout = document.getElementById("appLayout");
    if (layout && layout.classList.contains("inspector-collapsed")) {
        toggleInspector();
    }
    if (turnIndex) {
        const turnEl = document.querySelector(`[data-turn-indices*=",${turnIndex},"]`) ||
                       document.getElementById(`turnBlock_turn_${turnIndex}`) ||
                       document.querySelector(`.inspector-turn-block:nth-child(${turnIndex})`);
        if (turnEl) {
            turnEl.scrollIntoView({ behavior: "smooth", block: "start" });
            return;
        }
    }
    const scrollContainer = document.getElementById("inspectorScroll");
    if (scrollContainer) {
        scrollContainer.scrollTo({ top: scrollContainer.scrollHeight, behavior: "smooth" });
    }
}

// =========================================================================
// 5. WORKSPACE TOGGLES & INPUT EVENT LISTENERS
// =========================================================================

function toggleSidebar() {
    const layout = document.getElementById("appLayout");
    if (layout) {
        layout.classList.toggle("sidebar-collapsed");
    }
}

function toggleInspector() {
    const layout = document.getElementById("appLayout");
    if (layout) {
        layout.classList.toggle("inspector-collapsed");
    }
}

function setupInputHandling() {
    const textarea = document.getElementById("queryInput");
    if (!textarea) return;

    textarea.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            handleQuerySubmit();
        }
    });

    // Global keyboard shortcut: Ctrl+K or Cmd+K creates New Chat
    document.addEventListener("keydown", (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
            e.preventDefault();
            createNewSession();
        }
    });
}

function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        handleQuerySubmit();
    }
}

function autoResizeInput(textarea) {
    textarea.style.height = "auto";
    textarea.style.height = Math.min(textarea.scrollHeight, 120) + "px";
}

function focusQueryInput() {
    const input = document.getElementById("queryInput");
    if (input) input.focus();
}

function copyResponseText(btn) {
    const card = btn.closest(".assistant-card");
    if (!card) return;

    const prose = card.querySelector(".assistant-prose");
    if (prose) {
        const text = prose.innerText;
        navigator.clipboard.writeText(text).then(() => {
            const originalHtml = btn.innerHTML;
            btn.innerHTML = `<span style="color: #00A859;">✓ Copied!</span>`;
            setTimeout(() => { btn.innerHTML = originalHtml; }, 2000);
        });
    }
}

function exportResponseCsv(btn) {
    const card = btn.closest(".assistant-card");
    if (!card) return;
    const prose = card.querySelector(".assistant-prose");
    if (!prose) return;

    const csvEscape = (val) => `"${String(val || "").replace(/"/g, '""').trim()}"`;
    const rows = [];
    const tables = prose.querySelectorAll("table");

    if (tables.length > 0) {
        tables.forEach(tbl => {
            tbl.querySelectorAll("tr").forEach(tr => {
                const cells = Array.from(tr.querySelectorAll("th, td")).map(c => csvEscape(c.innerText));
                if (cells.length > 0) rows.push(cells.join(","));
            });
        });
    } else {
        rows.push("Category,Specification / Detail");
        const prod = card.getAttribute("data-product") || "Emerson Product";
        const items = prose.querySelectorAll("li, p");
        items.forEach(el => {
            const txt = el.innerText.trim();
            if (!txt) return;
            const colonIdx = txt.indexOf(":");
            if (colonIdx > 0 && colonIdx < 50) {
                rows.push(`${csvEscape(txt.slice(0, colonIdx))},${csvEscape(txt.slice(colonIdx + 1))}`);
            } else {
                rows.push(`${csvEscape(prod)},${csvEscape(txt)}`);
            }
        });
    }

    const blob = new Blob([rows.join("\r\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `EsiGen_Specs_${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);

    const originalHtml = btn.innerHTML;
    btn.innerHTML = `<span style="color: #00A859;">✓ Exported</span>`;
    setTimeout(() => { btn.innerHTML = originalHtml; }, 2000);
}

function sendFeedback(btn, isHelpful) {
    const parent = btn.closest(".action-feedback-right");
    const card = btn.closest(".assistant-card");
    const prose = card ? card.querySelector(".assistant-prose") : null;
    const session = getCurrentSession();

    const payload = {
        helpful: Boolean(isHelpful),
        query: card ? (card.getAttribute("data-query") || "") : "",
        answer: prose ? prose.innerText.slice(0, 3000) : "",
        active_product: card ? (card.getAttribute("data-product") || null) : null,
        session_id: session ? session.id : null
    };

    fetch("/api/feedback", {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify(payload)
    }).catch(() => {});

    if (parent) {
        parent.innerHTML = `<span style="color: #004B87; font-weight: 600;">✓ Saved to cloud feedback</span>`;
    }
}

function escapeHtml(text) {
    if (!text) return "";
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}
