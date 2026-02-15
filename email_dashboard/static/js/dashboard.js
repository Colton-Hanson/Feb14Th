/* ═══════════════════════════════════════════════════════════
   Email Intelligence Dashboard — Frontend Logic
   ═══════════════════════════════════════════════════════════ */

let allEmails = [];
let allEvents = [];
let activeAccount = "all";
let activePriority = "all";

// ── Boot ────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
    loadDashboard();
    setupFilters();
    setupModal();
    setupRefresh();
});

// ── Data Loading ────────────────────────────────────────────
async function loadDashboard() {
    const [emails, events, summary] = await Promise.all([
        fetchJSON("/api/emails"),
        fetchJSON("/api/events"),
        fetchJSON("/api/summary"),
    ]);
    allEmails = emails || [];
    allEvents = events || [];
    renderSummary(summary);
    renderEmails();
    renderEvents();
    renderAccountStatus(summary?.accounts || {});
    updateRefreshTime(summary?.last_refresh);
}

async function fetchJSON(url) {
    try {
        const res = await fetch(url);
        return await res.json();
    } catch (e) {
        console.error("Fetch error:", e);
        return null;
    }
}

// ── Summary Cards ───────────────────────────────────────────
function renderSummary(s) {
    if (!s) return;
    setText("stat-total", s.total_emails);
    setText("stat-critical", s.critical);
    setText("stat-high", s.high);
    setText("stat-events", s.upcoming_events);
}

// ── Email List ──────────────────────────────────────────────
function renderEmails() {
    const container = document.getElementById("email-list");
    let filtered = allEmails;

    if (activeAccount !== "all") {
        filtered = filtered.filter(e => e.account === activeAccount);
    }
    if (activePriority !== "all") {
        filtered = filtered.filter(e => e.priority_label === activePriority);
    }

    if (filtered.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <div class="icon">&#128237;</div>
                <p>No emails match the current filter.</p>
            </div>`;
        return;
    }

    container.innerHTML = filtered.map((email, i) => `
        <div class="email-item" data-index="${allEmails.indexOf(email)}">
            <div class="priority-bar ${email.priority_label}"></div>
            <div class="email-content">
                <div class="email-top-row">
                    <span class="email-sender">${escapeHtml(extractName(email.from))}</span>
                    <span class="email-account-tag ${email.account}">${email.account}</span>
                    <span class="email-category">${email.category || ""}</span>
                </div>
                <div class="email-subject">${escapeHtml(email.subject)}</div>
                <div class="email-preview">${escapeHtml(email.preview || "")}</div>
            </div>
            <div class="email-meta">
                <div class="email-date">${formatDate(email.date)}</div>
                <div class="email-score ${email.priority_label}">${email.priority_score}</div>
            </div>
        </div>
    `).join("");

    // Click handlers
    container.querySelectorAll(".email-item").forEach(item => {
        item.addEventListener("click", () => {
            const idx = parseInt(item.dataset.index);
            openModal(allEmails[idx]);
        });
    });
}

// ── Event List ──────────────────────────────────────────────
function renderEvents() {
    const container = document.getElementById("event-list");
    let events = allEvents.filter(e => e.days_until === null || e.days_until >= -1);

    if (activeAccount !== "all") {
        events = events.filter(e => e.account === activeAccount);
    }

    if (events.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <div class="icon">&#128197;</div>
                <p>No upcoming events detected.</p>
            </div>`;
        return;
    }

    // Sort by days_until ascending
    events.sort((a, b) => (a.days_until ?? 999) - (b.days_until ?? 999));

    container.innerHTML = events.slice(0, 15).map(event => {
        const days = event.days_until;
        let urgencyClass = "";
        if (days !== null && days <= 1) urgencyClass = "urgent";
        else if (days !== null && days <= 3) urgencyClass = "soon";

        const daysDisplay = days === null ? "?" :
                            days < 0 ? "PAST" :
                            days === 0 ? "TODAY" :
                            days === 1 ? "1" : String(days);
        const daysLabel = days === null ? "" :
                          days < 0 ? "day" :
                          days === 0 ? "" :
                          days === 1 ? "day" : "days";

        return `
            <div class="event-item">
                <div class="countdown-badge ${urgencyClass}">
                    <span class="countdown-number">${daysDisplay}</span>
                    <span class="countdown-label">${daysLabel}</span>
                </div>
                <div class="event-details">
                    <div class="event-title">${escapeHtml(event.title || event.email_subject || "Event")}</div>
                    <div class="event-date">${formatEventDate(event.start)}</div>
                    <div class="event-source">
                        <span class="tag">${event.account || ""}</span>
                        ${event.source === "ical" ? '<span class="tag">Calendar Invite</span>' : '<span class="tag">Extracted</span>'}
                    </div>
                </div>
            </div>
        `;
    }).join("");
}

// ── Account Status ──────────────────────────────────────────
function renderAccountStatus(accounts) {
    const container = document.getElementById("account-status");
    const entries = Object.entries(accounts);
    if (entries.length === 0) {
        container.innerHTML = `<div class="empty-state"><p>No accounts configured. Using demo data.</p></div>`;
        return;
    }
    container.innerHTML = entries.map(([name, status]) => `
        <div class="account-row">
            <span class="account-name">${escapeHtml(name)}</span>
            <span>
                <span class="status-dot ${status}"></span>
                <span class="status-text">${status === "ok" ? "Connected" : "Error"}</span>
            </span>
        </div>
    `).join("");
}

// ── Filters ─────────────────────────────────────────────────
function setupFilters() {
    // Account filter tabs
    document.querySelectorAll(".filter-tab").forEach(tab => {
        tab.addEventListener("click", () => {
            document.querySelectorAll(".filter-tab").forEach(t => t.classList.remove("active"));
            tab.classList.add("active");
            activeAccount = tab.dataset.account;
            renderEmails();
            renderEvents();
        });
    });

    // Priority pills
    document.querySelectorAll(".pill").forEach(pill => {
        pill.addEventListener("click", () => {
            document.querySelectorAll(".pill").forEach(p => p.classList.remove("active"));
            pill.classList.add("active");
            activePriority = pill.dataset.priority;
            renderEmails();
        });
    });
}

// ── Modal ───────────────────────────────────────────────────
function setupModal() {
    const overlay = document.getElementById("modal-overlay");
    document.getElementById("modal-close").addEventListener("click", () => overlay.classList.add("hidden"));
    overlay.addEventListener("click", (e) => {
        if (e.target === overlay) overlay.classList.add("hidden");
    });
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") overlay.classList.add("hidden");
    });
}

function openModal(email) {
    if (!email) return;
    const overlay = document.getElementById("modal-overlay");

    const badge = document.getElementById("modal-badge");
    badge.textContent = email.priority_label;
    badge.className = `modal-badge ${email.priority_label}`;

    document.getElementById("modal-account").textContent = email.account;
    document.getElementById("modal-subject").textContent = email.subject;
    document.getElementById("modal-from").textContent = `From: ${email.from}`;
    document.getElementById("modal-date").textContent = formatDate(email.date);

    // Dates / deadlines
    const datesContainer = document.getElementById("modal-dates");
    const dates = email.extracted_dates || [];
    if (dates.length > 0) {
        datesContainer.innerHTML = dates.map(d => {
            const dt = new Date(d.date);
            const now = new Date();
            const diffDays = Math.ceil((dt - now) / (1000 * 60 * 60 * 24));
            const label = diffDays < 0 ? `${Math.abs(diffDays)}d ago` :
                          diffDays === 0 ? "Today" :
                          `${diffDays}d away`;
            return `<span class="modal-date-chip">
                <span class="days">${label}</span>
                ${d.date}
                ${d.context ? " — " + escapeHtml(d.context.substring(0, 60)) : ""}
            </span>`;
        }).join("");
    } else {
        datesContainer.innerHTML = "";
    }

    // Body
    document.getElementById("modal-body").textContent = email.body_plain || email.preview || "(No text content)";

    // Attachments
    const attContainer = document.getElementById("modal-attachments");
    if (email.attachments && email.attachments.length > 0) {
        attContainer.innerHTML = "<strong>Attachments:</strong> " +
            email.attachments.map(a => `<span class="attachment-tag">${escapeHtml(a)}</span>`).join("");
    } else {
        attContainer.innerHTML = "";
    }

    overlay.classList.remove("hidden");
}

// ── Refresh ─────────────────────────────────────────────────
function setupRefresh() {
    const btn = document.getElementById("btn-refresh");
    btn.addEventListener("click", async () => {
        btn.classList.add("spinning");
        btn.disabled = true;
        try {
            await fetch("/api/refresh", { method: "POST" });
            // Wait a moment for the background refresh to kick in
            await new Promise(r => setTimeout(r, 2000));
            await loadDashboard();
        } finally {
            btn.classList.remove("spinning");
            btn.disabled = false;
        }
    });
}

function updateRefreshTime(isoStr) {
    const el = document.getElementById("last-refresh");
    if (!isoStr) { el.textContent = ""; return; }
    const dt = new Date(isoStr);
    el.textContent = `Last refresh: ${dt.toLocaleTimeString()}`;
}

// ── Utilities ───────────────────────────────────────────────
function setText(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val ?? "-";
}

function escapeHtml(str) {
    if (!str) return "";
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}

function extractName(fromStr) {
    if (!fromStr) return "Unknown";
    // "John Doe <john@example.com>" → "John Doe"
    const match = fromStr.match(/^([^<]+)/);
    if (match) return match[1].trim();
    return fromStr;
}

function formatDate(isoStr) {
    if (!isoStr) return "";
    try {
        const dt = new Date(isoStr);
        const now = new Date();
        const diffMs = now - dt;
        const diffHrs = diffMs / (1000 * 60 * 60);

        if (diffHrs < 1) return `${Math.floor(diffMs / 60000)}m ago`;
        if (diffHrs < 24) return `${Math.floor(diffHrs)}h ago`;
        if (diffHrs < 48) return "Yesterday";
        return dt.toLocaleDateString("en-US", { month: "short", day: "numeric" });
    } catch {
        return isoStr;
    }
}

function formatEventDate(isoStr) {
    if (!isoStr) return "";
    try {
        const dt = new Date(isoStr);
        return dt.toLocaleDateString("en-US", {
            weekday: "short", month: "short", day: "numeric", year: "numeric"
        });
    } catch {
        return isoStr;
    }
}
