(() => {
  /* ==================== DOM REFERENCES ==================== */
  const navTabs = document.querySelectorAll(".nav-tab");
  const views = {
    discover: document.getElementById("view-discover"),
    detail: document.getElementById("view-discover-detail"),
    chat: document.getElementById("view-chat"),
    saved: document.getElementById("view-saved"),
  };

  const brandHomeLink = document.getElementById("brand-home");
  const navSavedShortcut = document.getElementById("nav-saved-shortcut");
  const savedCountBadge = document.getElementById("saved-count-badge");

  const heroEyebrow = document.getElementById("hero-eyebrow");
  const cityPickerBtn = document.getElementById("city-picker-btn");
  const cityMenu = document.getElementById("city-menu");
  const currentCityLabel = document.getElementById("current-city-label");
  const citySearchInput = document.getElementById("city-search-input");
  const citySearchClear = document.getElementById("city-search-clear");
  const detectLocationBtn = document.getElementById("detect-location-btn");
  const detectLocationLabel = document.getElementById("detect-location-label");
  const cityOnlineBtn = document.getElementById("city-online-btn");
  const cityGeoStatus = document.getElementById("city-geo-status");
  const cityRecentSection = document.getElementById("city-recent-section");
  const cityRecentChips = document.getElementById("city-recent-chips");
  const cityListHeading = document.getElementById("city-list-heading");
  const cityOptionsList = document.getElementById("city-options-list");

  const filterPills = document.querySelectorAll(".filter-pill[data-filter]");
  const openFiltersBtn = document.getElementById("open-filters-btn");
  const filtersCountBadge = document.getElementById("filters-count-badge");
  const activeFiltersBar = document.getElementById("active-filters-bar");
  const regionClocksBar = document.getElementById("region-clocks-bar");
  const timelineDateHeading = document.getElementById("timeline-date-heading");
  const discoverTimeline = document.getElementById("discover-timeline");
  const endedSummaryNote = document.getElementById("ended-summary-note");
  const savedList = document.getElementById("saved-list");

  const categoryGrid = document.getElementById("category-grid");

  const detailBackBtn = document.getElementById("detail-back-btn");
  const detailIconBadge = document.getElementById("detail-icon-badge");
  const detailKicker = document.getElementById("detail-kicker");
  const detailHeading = document.getElementById("detail-heading");
  const detailSubtitle = document.getElementById("detail-subtitle");
  const detailClocksBar = document.getElementById("detail-clocks-bar");
  const detailEventsList = document.getElementById("detail-events-list");
  const detailEndedNote = document.getElementById("detail-ended-note");

  const filtersModal = document.getElementById("filters-modal");
  const filtersModalClose = document.getElementById("filters-modal-close");
  const filtersForm = document.getElementById("filters-form");
  const filterStartDate = document.getElementById("filter-start-date");
  const filterEndDate = document.getElementById("filter-end-date");
  const filterEarliestTime = document.getElementById("filter-earliest-time");
  const filterLatestTime = document.getElementById("filter-latest-time");
  const filterInterests = document.getElementById("filter-interests");
  const filtersError = document.getElementById("filters-error");
  const filtersClearBtn = document.getElementById("filters-clear-btn");
  const filtersAiSearchBtn = document.getElementById("filters-ai-search-btn");
  const datePresetBtns = document.querySelectorAll("[data-date-preset]");
  const timePresetBtns = document.querySelectorAll("[data-time-preset]");
  const priceSegBtns = document.querySelectorAll(".price-seg-btn");

  const chatBackBtn = document.getElementById("chat-back-btn");
  const newChatBtn = document.getElementById("new-chat-btn");
  const resumeChatBtn = document.getElementById("resume-chat-btn");
  const historyPanel = document.getElementById("chat-history");
  const historyList = document.getElementById("history-list");
  const historyItem = document.getElementById("history-item");
  const historyEmpty = document.getElementById("history-empty");
  const historyStorage = document.getElementById("history-storage");
  const chatFeed = document.getElementById("chat-feed");
  const chatForm = document.getElementById("chat-form");
  const chatInput = document.getElementById("chat-input");
  const sendButton = document.getElementById("send-button");
  const micButton = document.getElementById("mic-button");
  const followupChips = document.querySelectorAll(".followup-chip[data-prompt]");

  const compareModal = document.getElementById("compare-modal");
  const compareModalClose = document.getElementById("compare-modal-close");
  const compareModalTitle = document.getElementById("compare-modal-title");
  const compareModalMeta = document.getElementById("compare-modal-meta");
  const compareSavingsBanner = document.getElementById("compare-savings-banner");
  const compareOffersList = document.getElementById("compare-offers-list");

  /* ==================== ILLUSTRATION SVGS ==================== */
  const ART = {
    coffee: `
      <svg viewBox="0 0 320 200" preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id="c-bg" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#f6e6cf"/>
            <stop offset="100%" stop-color="#d7b38c"/>
          </linearGradient>
        </defs>
        <rect width="320" height="200" fill="url(#c-bg)"/>
        <rect x="0" y="128" width="320" height="72" fill="#b88456" opacity="0.55"/>
        <ellipse cx="122" cy="148" rx="68" ry="20" fill="#2c3e50" opacity="0.22"/>
        <ellipse cx="122" cy="136" rx="58" ry="18" fill="#1e3a5f"/>
        <path d="M74 96 h96 v34 a48 22 0 0 1 -96 0 z" fill="#274c77"/>
        <ellipse cx="122" cy="96" rx="48" ry="16" fill="#9c6644"/>
        <path d="M104 96 q18 -14 36 0 q-18 14 -36 0 z" fill="#f5ebe0" opacity="0.9"/>
        <path d="M170 104 c18 0 18 24 0 24" fill="none" stroke="#274c77" stroke-width="8"/>
        <rect x="206" y="74" width="114" height="76" rx="8" fill="#334155"/>
        <rect x="214" y="82" width="98" height="58" rx="4" fill="#94a3b8" opacity="0.4"/>
      </svg>`,
    clay: `
      <svg viewBox="0 0 320 200" preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id="cl-bg" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#fef3c7"/>
            <stop offset="100%" stop-color="#fde68a"/>
          </linearGradient>
        </defs>
        <rect width="320" height="200" fill="url(#cl-bg)"/>
        <rect x="0" y="142" width="320" height="58" fill="#f5d08a" opacity="0.65"/>
        <path d="M70 148 C56 112 68 62 110 56 C152 62 164 112 150 148 Z" fill="#3b5bdb"/>
        <ellipse cx="110" cy="56" rx="22" ry="7" fill="#1e3a8a"/>
        <path d="M172 152 C164 128 174 102 206 102 C238 102 248 128 240 152 Z" fill="#e5d9c5"/>
        <ellipse cx="206" cy="102" rx="28" ry="8" fill="#cbb799"/>
        <circle cx="96" cy="96" r="2.2" fill="#93c5fd" opacity="0.7"/>
        <circle cx="122" cy="112" r="2.5" fill="#93c5fd" opacity="0.65"/>
        <circle cx="108" cy="126" r="2" fill="#93c5fd" opacity="0.65"/>
      </svg>`,
    sunset: `
      <svg viewBox="0 0 480 260" preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id="sun-sky" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#f79256"/>
            <stop offset="48%" stop-color="#fbd1a2"/>
            <stop offset="100%" stop-color="#f3a683"/>
          </linearGradient>
          <linearGradient id="sun-sea" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#4b6b8a"/>
            <stop offset="100%" stop-color="#22334b"/>
          </linearGradient>
        </defs>
        <rect width="480" height="260" fill="url(#sun-sky)"/>
        <circle cx="168" cy="98" r="66" fill="#ff5e1a"/>
        <path d="M0 150 Q120 112 245 144 T480 132 L480 185 L0 185 Z" fill="#c06c5c" opacity="0.65"/>
        <rect x="0" y="168" width="480" height="92" fill="url(#sun-sea)"/>
        <g stroke="#d94826" fill="none">
          <line x1="220" y1="154" x2="480" y2="154" stroke-width="4"/>
          <path d="M235 142 Q315 92 395 144 Q435 162 478 118" stroke-width="2.2"/>
          <path d="M310 68 L310 172 M324 68 L324 172" stroke-width="5"/>
          <line x1="310" y1="90" x2="324" y2="90" stroke-width="3.5"/>
          <line x1="310" y1="118" x2="324" y2="118" stroke-width="3.5"/>
          <path d="M430 98 L430 172 M440 98 L440 172" stroke-width="4"/>
        </g>
        <polygon points="240,186 248,166 252,186" fill="#ffffff" opacity="0.9"/>
        <polygon points="342,190 347,178 350,190" fill="#ffffff" opacity="0.85"/>
        <!-- Crowd silhouettes -->
        <g fill="#1b263b">
          <circle cx="52" cy="212" r="24"/><rect x="22" y="232" width="60" height="34" rx="18"/>
          <circle cx="122" cy="204" r="22"/><path d="M98 194 h58 l-8 -12 h-42 z"/>
          <rect x="88" y="226" width="68" height="40" rx="20"/>
          <circle cx="196" cy="218" r="21"/><rect x="166" y="236" width="60" height="32" rx="16"/>
          <circle cx="378" cy="214" r="22"/><rect x="348" y="234" width="60" height="34" rx="18"/>
          <circle cx="442" cy="220" r="20"/><rect x="414" y="238" width="56" height="30" rx="16"/>
        </g>
      </svg>`,
    ai: `
      <svg viewBox="0 0 320 200" preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id="ai-bg" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#ede9fe"/>
            <stop offset="100%" stop-color="#c4b5fd"/>
          </linearGradient>
        </defs>
        <rect width="320" height="200" fill="url(#ai-bg)"/>
        <circle cx="250" cy="48" r="64" fill="#7c3aed" opacity="0.16"/>
        <circle cx="84" cy="166" r="72" fill="#4f46e5" opacity="0.14"/>
        <rect x="64" y="48" width="192" height="104" rx="16" fill="#ffffff" opacity="0.92"/>
        <circle cx="114" cy="100" r="22" fill="#5b3df5"/>
        <text x="114" y="107" text-anchor="middle" fill="#ffffff" font-size="18" font-weight="800" font-family="Inter,sans-serif">AI</text>
        <rect x="150" y="84" width="84" height="10" rx="5" fill="#cbd5e1"/>
        <rect x="150" y="104" width="60" height="10" rx="5" fill="#a78bfa"/>
      </svg>`,
  };

  /* ==================== DATE & TIME HELPERS ==================== */
  function toIsoDate(d) {
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function addDays(baseDate, days) {
    const copy = new Date(baseDate.getFullYear(), baseDate.getMonth(), baseDate.getDate());
    copy.setDate(copy.getDate() + days);
    return copy;
  }

  function getUpcomingWeekend(baseDate) {
    const dow = baseDate.getDay(); // 0=Sun .. 6=Sat
    const daysUntilSat = dow === 6 ? 0 : dow === 0 ? 6 : 6 - dow;
    const sat = addDays(baseDate, daysUntilSat);
    const sun = addDays(sat, 1);
    return { sat, sun };
  }

  function formatHeadingDate(isoStr) {
    if (!isoStr) return "";
    const [y, m, d] = isoStr.split("-").map(Number);
    const dt = new Date(y, m - 1, d);
    return dt.toLocaleDateString("en-US", { weekday: "long", month: "short", day: "numeric" });
  }

  function formatShortDate(isoStr) {
    if (!isoStr) return "";
    const [y, m, d] = isoStr.split("-").map(Number);
    const dt = new Date(y, m - 1, d);
    return dt.toLocaleDateString("en-US", { month: "short", day: "numeric" });
  }

  function formatTime12h(hhmm) {
    if (!hhmm) return "";
    const [hStr, mStr] = hhmm.split(":");
    let h = Number(hStr);
    const m = Number(mStr || 0);
    const suffix = h >= 12 ? "PM" : "AM";
    h = h % 12 || 12;
    return m === 0 ? `${h} ${suffix}` : `${h}:${String(m).padStart(2, "0")} ${suffix}`;
  }

  let todayDate = new Date();
  let { sat: upcomingSat, sun: upcomingSun } = getUpcomingWeekend(todayDate);
  let satIso = toIsoDate(upcomingSat);
  const satShort = upcomingSat.toLocaleDateString("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
  });
  let discoverFetchSeq = 0;

  /* ==================== SAMPLE DISCOVER CATALOG ==================== */
  const EVENTS = [
    {
      id: "coffee-code",
      eventDate: satIso,
      time24: "10:00",
      time: "10 AM",
      dateLabel: `${satShort} · 10 AM`,
      title: "Coffee & Code",
      organizer: "Bay Builders",
      orgColor: "#4f46e5",
      location: "Mission District",
      city: "San Francisco",
      categories: ["weekend", "tech", "free"],
      attendees: 37,
      artKey: "coffee",
      art: ART.coffee,
      priceLabel: "Free",
      isFree: true,
      bestPrice: 0,
      currency: "$",
      offers: [
        { site: "Meetup", tier: "Community RSVP", price: 0, fees: 0, status: "Available", url: "https://www.meetup.com/" },
        { site: "Luma", tier: "General", price: 0, fees: 0, status: "Available", url: "https://lu.ma/" },
      ],
    },
    {
      id: "clay-club",
      eventDate: satIso,
      time24: "14:00",
      time: "2 PM",
      dateLabel: `${satShort} · 2 PM`,
      title: "Clay Club",
      organizer: "Soft Forms",
      orgColor: "#d97706",
      location: "Hayes Valley",
      city: "San Francisco",
      categories: ["weekend"],
      attendees: 18,
      artKey: "clay",
      art: ART.clay,
      priceLabel: "$24",
      isFree: false,
      bestPrice: 24,
      currency: "$",
      offers: [
        { site: "Official Studio", tier: "Workshop Pass", price: 24, fees: 0, status: "Available", url: "https://example.com/" },
        { site: "Eventbrite", tier: "Workshop Pass", price: 27, fees: 3, status: "Available", url: "https://www.eventbrite.com/" },
      ],
    },
    {
      id: "sunset-sessions",
      eventDate: satIso,
      time24: "19:00",
      time: "7 PM",
      dateLabel: `${satShort} · 7 PM`,
      title: "Sunset Sessions",
      organizer: "Pacific Sounds",
      orgColor: "#0f766e",
      location: "Fort Mason Center",
      city: "San Francisco",
      categories: ["weekend", "music"],
      attendees: 124,
      artKey: "sunset",
      art: ART.sunset,
      priceLabel: "From $34",
      isFree: false,
      bestPrice: 34,
      currency: "$",
      offers: [
        { site: "Eventbrite", tier: "General Admission", price: 34, fees: 0, status: "Available", url: "https://www.eventbrite.com/" },
        { site: "Dice", tier: "General Admission", price: 38, fees: 0, status: "Available", url: "https://dice.fm/" },
        { site: "StubHub", tier: "General Admission", price: 44, fees: 0, status: "Few left", url: "https://www.stubhub.com/" },
      ],
    },
    {
      id: "blr-ai-builders",
      eventDate: satIso,
      time24: "17:00",
      time: "5 PM",
      dateLabel: `${satShort} · 5 PM`,
      title: "Bangalore AI Builders Meetup",
      organizer: "Indiranagar AI",
      orgColor: "#6d28d9",
      location: "Koramangala",
      city: "Bangalore",
      categories: ["weekend", "tech"],
      attendees: 92,
      artKey: "ai",
      art: ART.ai,
      priceLabel: "From ₹499",
      isFree: false,
      bestPrice: 499,
      currency: "₹",
      offers: [
        { site: "Eventbrite", tier: "General", price: 499, fees: 0, status: "Available", url: "https://www.eventbrite.com/" },
        { site: "Official Site", tier: "General", price: 599, fees: 0, status: "Available", url: "https://example.com/" },
        { site: "BookMyShow", tier: "General", price: 799, fees: 0, status: "Available", url: "https://in.bookmyshow.com/" },
      ],
    },
    {
      id: "nyc-rooftop-jazz",
      eventDate: satIso,
      time24: "20:00",
      time: "8 PM",
      dateLabel: `${satShort} · 8 PM`,
      title: "Brooklyn Rooftop Jazz",
      organizer: "Blue Note Collective",
      orgColor: "#2563eb",
      location: "Williamsburg",
      city: "New York",
      categories: ["weekend", "music"],
      attendees: 64,
      artKey: "sunset",
      art: ART.sunset,
      priceLabel: "From $29",
      isFree: false,
      bestPrice: 29,
      currency: "$",
      offers: [
        { site: "Dice", tier: "Standing", price: 29, fees: 0, status: "Available", url: "https://dice.fm/" },
        { site: "Eventbrite", tier: "Standing", price: 35, fees: 0, status: "Available", url: "https://www.eventbrite.com/" },
        { site: "Ticketmaster", tier: "Standing", price: 41, fees: 0, status: "Available", url: "https://www.ticketmaster.com/" },
      ],
    },
  ];

  /* ==================== STATE ==================== */
  let selectedCity = loadStoredCity() || "All Cities";
  let activeFilter = "all"; // Quick topic pill: "all" | "music" | "tech"
  let serverTimezone = "";
  let eventSearchEnabled = false;
  const advancedFilters = {
    startDate: "",
    endDate: "",
    earliestTime: "",
    latestTime: "",
    interests: "",
    price: "any",
  };
  let draftPrice = "any";
  let lastDraftStartDate = "";
  /* ==================== SAVED STORE (DISCOVER + LIVE DB EVENTS) ==================== */
  const ART_KEYS = ["sunset", "ai", "coffee", "clay"];

  function getArtMarkup(ev) {
    if (ev.artKey && ART[ev.artKey]) return ART[ev.artKey];
    if (ev.art) return ev.art;
    return ART.sunset;
  }

  function normalizeForStorage(ev) {
    return {
      id: ev.id,
      eventDate: ev.eventDate || "",
      time24: ev.time24 || "",
      time: ev.time || (ev.dateLabel ? ev.dateLabel.split("·").pop().trim() : "TBA"),
      dateLabel: ev.dateLabel || "",
      title: ev.title || "Saved Event",
      organizer: ev.organizer || "",
      registrationStatus: ev.registrationStatus || "",
      orgColor: ev.orgColor || "#5b3df5",
      location: ev.location || "Location TBA",
      city: ev.city || "",
      categories: Array.isArray(ev.categories) ? ev.categories : [],
      attendees: typeof ev.attendees === "number" ? ev.attendees : 0,
      artKey: ev.artKey || "sunset",
      priceLabel:
        ev.priceLabel ||
        (ev.bestPrice === 0
          ? "Free"
          : ev.bestPrice != null
          ? `${ev.offers && ev.offers.length > 1 ? "From " : ""}${ev.currency || "$"}${ev.bestPrice}`
          : "See offers"),
      isFree: Boolean(ev.isFree || ev.bestPrice === 0),
      bestPrice: ev.bestPrice != null ? ev.bestPrice : null,
      currency: ev.currency || "$",
      recommendation: ev.recommendation || "",
      offers: Array.isArray(ev.offers) ? ev.offers : [],
    };
  }

  function loadSavedStore() {
    const map = new Map();
    try {
      const rawObjects = localStorage.getItem("askpg_saved_event_items");
      if (rawObjects) {
        const parsed = JSON.parse(rawObjects);
        if (Array.isArray(parsed)) {
          parsed.forEach((item) => {
            if (item && item.id) {
              const staticMatch = EVENTS.find((e) => e.id === item.id);
              map.set(item.id, staticMatch ? normalizeForStorage(staticMatch) : normalizeForStorage(item));
            }
          });
          return map;
        }
      }

      // Migrate legacy ID-only storage if present
      const legacyRaw = localStorage.getItem("askpg_saved_events");
      const legacyIds = legacyRaw ? JSON.parse(legacyRaw) : ["sunset-sessions"];
      if (Array.isArray(legacyIds)) {
        legacyIds.forEach((id) => {
          const match = EVENTS.find((e) => e.id === id);
          if (match) map.set(match.id, normalizeForStorage(match));
        });
      }
    } catch {
      const fallback = EVENTS.find((e) => e.id === "sunset-sessions");
      if (fallback) map.set(fallback.id, normalizeForStorage(fallback));
    }
    return map;
  }

  let savedEventsMap = loadSavedStore();
  const historyKey = "askpg_chat_history";
  const historyLimit = 30;
  const pendingReplies = new Map();
  let temporaryHistory = false;
  let recentChats = loadHistory();
  let currentChat = { id: createSessionId(), messages: [] };

  function createSessionId() {
    return typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
      ? crypto.randomUUID()
      : `session-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  }

  if (typeof marked !== "undefined" && typeof marked.setOptions === "function") {
    marked.setOptions({ gfm: true, breaks: true });
  }

  function isEventSaved(id) {
    return savedEventsMap.has(id);
  }

  function persistSaved() {
    try {
      const list = [...savedEventsMap.values()];
      localStorage.setItem("askpg_saved_event_items", JSON.stringify(list));
      localStorage.setItem("askpg_saved_events", JSON.stringify(list.map((e) => e.id)));
    } catch {
      // Ignore storage quota / private mode errors
    }
    updateSavedBadge();
  }

  function updateSavedBadge() {
    const count = savedEventsMap.size;
    savedCountBadge.textContent = String(count);
    savedCountBadge.hidden = count === 0;
  }

  function syncSaveButtonsInDom(eventId) {
    const saved = isEventSaved(eventId);
    document.querySelectorAll(`[data-save-id="${CSS.escape(eventId)}"]`).forEach((btn) => {
      if (btn.classList.contains("bookmark-btn")) {
        btn.classList.toggle("is-saved", saved);
        btn.setAttribute("aria-label", saved ? "Remove bookmark" : "Save event");
      }
      if (btn.classList.contains("heart-btn")) {
        btn.classList.toggle("is-liked", saved);
        btn.setAttribute("aria-label", saved ? "Remove from saved" : "Save event");
      }
    });
  }

  function toggleSaveEvent(ev) {
    if (!ev || !ev.id) return;
    if (savedEventsMap.has(ev.id)) {
      savedEventsMap.delete(ev.id);
    } else {
      savedEventsMap.set(ev.id, normalizeForStorage(ev));
    }
    persistSaved();
    syncSaveButtonsInDom(ev.id);
    renderDiscoverTimeline();
    renderSavedView();
  }

  /* ==================== VIEW SWITCHING ==================== */
  function switchView(viewName, detailCity) {
    closeHistory();
    Object.entries(views).forEach(([key, el]) => {
      if (el) el.classList.toggle("is-active", key === viewName);
    });
    const activeTabKey = viewName === "detail" ? "discover" : viewName;
    if (activeTabKey === "discover") showCityPhoto(detailCity || selectedCity);
    navTabs.forEach((tab) => {
      tab.classList.toggle("is-active", tab.dataset.view === activeTabKey);
    });

    if (viewName === "discover" && !discoverTimeline.firstElementChild) {
      renderDiscoverTimeline();
    }
    if (viewName === "saved") {
      renderSavedView();
    }
    if (viewName === "chat") {
      chatInput.focus();
    }
    if (viewName !== "detail" && window.location.hash) {
      history.replaceState(null, "", window.location.pathname + window.location.search);
    }
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  navTabs.forEach((tab) => {
    tab.addEventListener("click", () => switchView(tab.dataset.view));
  });

  function showHome() {
    // Keep the conversation and draft available while showing centered search.
    chatFeed.hidden = true;
    switchView("chat");
    updateSendState();
  }

  brandHomeLink.addEventListener("click", (event) => {
    if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    showHome();
  });
  if (navSavedShortcut) {
    navSavedShortcut.addEventListener("click", () => switchView("saved"));
  }
  chatBackBtn.addEventListener("click", () => switchView("discover"));

  document.querySelectorAll("[data-jump-chat]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const prompt = btn.getAttribute("data-jump-chat");
      switchView("chat");
      if (prompt) {
        chatInput.value = prompt;
        sendMessage();
      }
    });
  });

  /* ==================== CITY SELECTION STATE & CONTROLS ==================== */
  const backdrop = document.getElementById("city-backdrop");
  const photoCredit = document.getElementById("photo-credit");
  const photoSource = document.getElementById("photo-source");
  const photos = fetch("static/cities/photos.json")
    .then((response) => response.ok ? response.json() : null)
    .catch(() => null);
  let photoRequest = 0;

  function citySearchText(city) {
    return city.trim().toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }

  function cityPhotoKey(city) {
    const slug = citySearchText(city).replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
    switch (slug) {
      case "virtual":
      case "remote":
      case "online-virtual": return "online";
      case "blr":
      case "bengaluru": return "bangalore";
      case "new-york-city":
      case "nyc": return "new-york";
      case "sf": return "san-francisco";
      case "washington-d-c":
      case "washington-dc": return "washington";
      default: return slug || citySearchText(city);
    }
  }

  async function showCityPhoto(city) {
    const request = ++photoRequest;
    const catalog = await photos;
    if (!catalog || request !== photoRequest) return;

    // Only request known local assets, even for free-text locations and URL hashes.
    const key = cityPhotoKey(city);
    for (const id of new Set([key, "default"])) {
      if (!Object.hasOwn(catalog, id)) continue;
      if (backdrop.lastElementChild?.dataset.photo === id) return;
      const photo = catalog[id];
      const image = new Image();
      image.alt = "";
      image.style.objectPosition = photo.position || "50% 50%";
      image.src = `static/cities/${id}.webp`;
      try {
        await image.decode();
      } catch {
        if (request !== photoRequest) return;
        continue;
      }
      // A slow download must never overwrite a more recent selection.
      if (request !== photoRequest) return;
      const scene = document.createElement("div");
      scene.dataset.photo = id;
      scene.style.setProperty("--scene-image", `url("${image.src}")`);
      scene.append(image);
      const previous = backdrop.lastElementChild;
      backdrop.append(scene);
      if (previous) {
        if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
          previous.remove();
        } else {
          const fade = scene.animate([{ opacity: 0 }, { opacity: 1 }], {
            duration: 450, easing: "ease-out",
          });
          fade.finished.then(() => previous.remove());
        }
      }
      photoSource.textContent = photo.title;
      photoSource.href = photo.source;
      document.getElementById("photo-author").textContent = photo.author;
      const license = document.getElementById("photo-license");
      license.textContent = photo.license;
      license.href = photo.licenseUrl;
      photoCredit.hidden = false;
      return;
    }
    // The CSS background also works offline if both images are missing.
    backdrop.replaceChildren();
    photoCredit.hidden = true;
  }

  let cityCatalog = [
    { name: "All Cities", count: EVENTS.length, isAll: true },
    { name: "San Francisco", count: EVENTS.filter((e) => e.city === "San Francisco").length },
    { name: "Bangalore", count: EVENTS.filter((e) => e.city === "Bangalore").length },
    { name: "New York", count: EVENTS.filter((e) => e.city === "New York").length },
  ];
  let cityHighlightIndex = -1;

  function findCity(name) {
    const key = cityPhotoKey(name);
    return cityCatalog.find((item) => cityPhotoKey(item.name) === key);
  }

  function locationQuery(name) {
    if (name === "All Cities") return "";
    return findCity(name)?.regionName || name;
  }

  function loadStoredCity() {
    try {
      return localStorage.getItem("askpg_selected_city") || "";
    } catch {
      return "";
    }
  }

  function loadRecentCities() {
    try {
      const parsed = JSON.parse(localStorage.getItem("askpg_recent_cities") || "[]");
      return Array.isArray(parsed) ? parsed.filter((c) => typeof c === "string" && c.trim()) : [];
    } catch {
      return [];
    }
  }

  let recentCities = loadRecentCities();

  function saveRecentCity(city) {
    if (!city || city === "All Cities") return;
    recentCities = [city, ...recentCities.filter((c) => c.toLowerCase() !== city.toLowerCase())].slice(0, 4);
    try {
      localStorage.setItem("askpg_recent_cities", JSON.stringify(recentCities));
    } catch {
      // ignore storage errors
    }
  }

  function updateCityHeaderCopy() {
    currentCityLabel.textContent = selectedCity;
    if (views.discover.classList.contains("is-active")) showCityPhoto(selectedCity);
    if (selectedCity === "All Cities") {
      heroEyebrow.textContent = "Exploring events across";
    } else if (selectedCity === "Online") {
      heroEyebrow.textContent = "Join from anywhere";
    } else {
      heroEyebrow.textContent = "Upcoming events in";
    }
    cityOnlineBtn.classList.toggle("is-active", selectedCity === "Online");
  }

  function selectCity(city, { close = true, refresh = true } = {}) {
    const cleaned = String(city || "").trim() || "All Cities";
    selectedCity = findCity(cleaned)?.name || cleaned;
    try {
      localStorage.setItem("askpg_selected_city", selectedCity);
    } catch {
      // ignore storage errors
    }
    saveRecentCity(selectedCity);
    updateCityHeaderCopy();
    syncQuickPillStates();
    renderRecentCities();
    renderCityOptions(citySearchInput.value);
    if (close) closeCityMenu();
    if (refresh) renderDiscoverTimeline();
  }

  function openCityMenu() {
    cityGeoStatus.hidden = true;
    cityGeoStatus.classList.remove("is-error");
    citySearchInput.value = "";
    citySearchClear.hidden = true;
    cityHighlightIndex = -1;
    renderRecentCities();
    renderCityOptions("");
    cityMenu.hidden = false;
    cityPickerBtn.setAttribute("aria-expanded", "true");
    setTimeout(() => citySearchInput.focus(), 10);
  }

  function closeCityMenu() {
    cityMenu.hidden = true;
    cityPickerBtn.setAttribute("aria-expanded", "false");
    cityHighlightIndex = -1;
  }

  function renderRecentCities() {
    const filtered = recentCities.filter((c) => c !== selectedCity);
    if (filtered.length === 0) {
      cityRecentSection.hidden = true;
      cityRecentChips.innerHTML = "";
      return;
    }
    cityRecentSection.hidden = false;
    cityRecentChips.innerHTML = "";
    filtered.forEach((city) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "city-recent-chip";
      btn.textContent = city;
      btn.addEventListener("click", () => selectCity(city));
      cityRecentChips.appendChild(btn);
    });
  }

  function renderCityOptions(query = "") {
    const q = citySearchText(query);
    // Put exact matches first so pressing Enter on "York" never picks New York.
    const exact = q ? findCity(q) : null;
    const matches = cityCatalog.filter((item) =>
      item !== exact && (!q || citySearchText(item.name).includes(q) || cityPhotoKey(item.name).includes(q))
    );
    if (exact) matches.unshift(exact);
    cityListHeading.textContent = q ? "Matching locations" : "Available locations";
    cityOptionsList.innerHTML = "";

    const pinSvg = `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>`;
    const globeSvg = `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>`;

    matches.forEach((item) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.role = "option";
      btn.className = `city-option ${item.name.toLowerCase() === selectedCity.toLowerCase() ? "is-selected" : ""}`;
      btn.dataset.city = item.name;
      const countBadge =
        typeof item.count === "number"
          ? `<span class="city-option-count">${item.count}</span>`
          : "";
      btn.innerHTML = `
        <span class="city-option-left">
          ${item.isAll || item.name === "Online" ? globeSvg : pinSvg}
          <span class="city-option-name"></span>
        </span>
        ${countBadge}
      `;
      btn.querySelector(".city-option-name").textContent = item.name;
      btn.addEventListener("click", () => selectCity(item.name));
      cityOptionsList.appendChild(btn);
    });

    if (q && !exact) {
      const customBtn = document.createElement("button");
      customBtn.type = "button";
      customBtn.role = "option";
      customBtn.className = "city-option city-option-custom";
      customBtn.dataset.city = query.trim();
      customBtn.innerHTML = `
        <span class="city-option-left">
          ${pinSvg}
          <span class="city-option-name"></span>
        </span>
        <span class="city-option-count">Filter</span>
      `;
      customBtn.querySelector(".city-option-name").textContent = `Search "${query.trim()}"`;
      customBtn.addEventListener("click", () => selectCity(query.trim()));
      cityOptionsList.appendChild(customBtn);
    }

    if (cityOptionsList.children.length === 0) {
      cityOptionsList.innerHTML = `<p class="city-empty-hint">No locations found. Type any city or neighborhood to filter.</p>`;
    }
    cityHighlightIndex = -1;
  }

  function updateCityHighlight(delta) {
    const options = [...cityOptionsList.querySelectorAll(".city-option")];
    if (options.length === 0) return;
    cityHighlightIndex = (cityHighlightIndex + delta + options.length) % options.length;
    options.forEach((opt, idx) => {
      opt.classList.toggle("is-highlighted", idx === cityHighlightIndex);
    });
    options[cityHighlightIndex].scrollIntoView({ block: "nearest" });
  }

  cityPickerBtn.addEventListener("click", () => {
    if (cityMenu.hidden) {
      openCityMenu();
    } else {
      closeCityMenu();
    }
  });

  document.addEventListener("click", (event) => {
    if (!cityMenu.hidden && !cityPickerBtn.contains(event.target) && !cityMenu.contains(event.target)) {
      closeCityMenu();
    }
  });

  citySearchInput.addEventListener("input", () => {
    const val = citySearchInput.value;
    citySearchClear.hidden = val.length === 0;
    renderCityOptions(val);
  });

  citySearchClear.addEventListener("click", () => {
    citySearchInput.value = "";
    citySearchClear.hidden = true;
    renderCityOptions("");
    citySearchInput.focus();
  });

  citySearchInput.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      updateCityHighlight(1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      updateCityHighlight(-1);
    } else if (event.key === "Enter") {
      event.preventDefault();
      const options = [...cityOptionsList.querySelectorAll(".city-option")];
      if (cityHighlightIndex >= 0 && options[cityHighlightIndex]) {
        options[cityHighlightIndex].click();
      } else if (options.length > 0) {
        options[0].click();
      } else if (citySearchInput.value.trim()) {
        selectCity(citySearchInput.value.trim());
      }
    } else if (event.key === "Escape") {
      event.preventDefault();
      closeCityMenu();
      cityPickerBtn.focus();
    }
  });

  cityOnlineBtn.addEventListener("click", () => {
    if (selectedCity === "Online") {
      selectCity("All Cities");
    } else {
      selectCity("Online");
    }
  });

  detectLocationBtn.addEventListener("click", () => {
    if (!navigator.geolocation) {
      cityGeoStatus.textContent = "Geolocation is not supported in this browser.";
      cityGeoStatus.classList.add("is-error");
      cityGeoStatus.hidden = false;
      return;
    }

    detectLocationBtn.disabled = true;
    detectLocationLabel.textContent = "Locating...";
    cityGeoStatus.textContent = "Detecting your city...";
    cityGeoStatus.classList.remove("is-error");
    cityGeoStatus.hidden = false;

    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        try {
          const { latitude, longitude } = pos.coords;
          const resp = await fetch(
            `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${encodeURIComponent(latitude)}&lon=${encodeURIComponent(longitude)}`,
            { headers: { Accept: "application/json" } }
          );
          if (!resp.ok) throw new Error("Lookup failed");
          const data = await resp.json();
          const addr = data.address || {};
          const detected =
            addr.city || addr.town || addr.village || addr.county || addr.state || "";
          if (!detected) throw new Error("City not found");

          // Match against available DB regions first if there is a close match
          const matchedRegion = findCity(detected) || cityCatalog.find(
            (c) =>
              !c.isAll &&
              (c.name.toLowerCase().includes(detected.toLowerCase()) ||
                detected.toLowerCase().includes(c.name.toLowerCase()))
          );
          const chosen = matchedRegion ? matchedRegion.name : detected;
          cityGeoStatus.textContent = `Detected: ${chosen}`;
          selectCity(chosen);
        } catch {
          cityGeoStatus.textContent = "Couldn't resolve city name. Type your city above to filter.";
          cityGeoStatus.classList.add("is-error");
        } finally {
          detectLocationBtn.disabled = false;
          detectLocationLabel.textContent = "Near me";
        }
      },
      () => {
        cityGeoStatus.textContent = "Location permission denied. Search or choose a city below.";
        cityGeoStatus.classList.add("is-error");
        detectLocationBtn.disabled = false;
        detectLocationLabel.textContent = "Near me";
      },
      { timeout: 8000 }
    );
  });

  /* ==================== PER-CITY TIMEZONE DATE HELPERS ==================== */
  function getActiveCityTimezone() {
    const hit = findCity(selectedCity);
    if (hit?.timezone) return hit.timezone;
    return serverTimezone || Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  }

  function getLocalTodayIso() {
    const tz = getActiveCityTimezone();
    try {
      // en-CA reliably formats as YYYY-MM-DD
      const formatted = new Intl.DateTimeFormat("en-CA", {
        timeZone: tz,
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
      }).format(new Date());
      if (/^\d{4}-\d{2}-\d{2}$/.test(formatted)) {
        return formatted;
      }
    } catch {
      // Fallback to local clock if IANA timezone isn't supported
    }
    return toIsoDate(todayDate);
  }

  function getLocalTodayDate() {
    const [y, m, d] = getLocalTodayIso().split("-").map(Number);
    return new Date(y, m - 1, d);
  }

  function getLocalWeekendRange() {
    const base = getLocalTodayDate();
    const { sat, sun } = getUpcomingWeekend(base);
    return { satIso: toIsoDate(sat), sunIso: toIsoDate(sun) };
  }

  function syncQuickPillStates() {
    const { satIso: wkSat, sunIso: wkSun } = getLocalWeekendRange();
    const isWeekendActive =
      advancedFilters.startDate === wkSat && advancedFilters.endDate === wkSun;
    const isFreeActive = advancedFilters.price === "free";

    filterPills.forEach((p) => {
      const f = p.dataset.filter;
      if (f === "weekend") {
        p.classList.toggle("is-active", isWeekendActive);
      } else if (f === "free") {
        p.classList.toggle("is-active", isFreeActive);
      } else {
        p.classList.toggle("is-active", activeFilter === f);
      }
    });
  }

  filterPills.forEach((pill) => {
    pill.addEventListener("click", () => {
      const next = pill.dataset.filter;
      if (next === "weekend") {
        const { satIso: wkSat, sunIso: wkSun } = getLocalWeekendRange();
        const isAlreadyWeekend =
          advancedFilters.startDate === wkSat && advancedFilters.endDate === wkSun;
        if (isAlreadyWeekend) {
          advancedFilters.startDate = "";
          advancedFilters.endDate = "";
        } else {
          advancedFilters.startDate = wkSat;
          advancedFilters.endDate = wkSun;
        }
        updateActiveFilterChips();
        syncQuickPillStates();
        renderDiscoverTimeline();
        return;
      }

      if (next === "free") {
        advancedFilters.price = advancedFilters.price === "free" ? "any" : "free";
        updateActiveFilterChips();
        syncQuickPillStates();
        renderDiscoverTimeline();
        return;
      }

      // Music / Tech quick pills
      activeFilter = activeFilter === next ? "all" : next;
      syncQuickPillStates();
      renderDiscoverTimeline();
    });
  });

  /* ==================== FILTERS MODAL (DATE & TIME SELECTION) ==================== */
  function syncPresetHighlights() {
    const s = filterStartDate.value;
    const e = filterEndDate.value;
    const matchedDate = !s && !e ? "any" : "";

    datePresetBtns.forEach((btn) => {
      btn.classList.toggle("is-selected", btn.dataset.datePreset === matchedDate);
    });

    const t1 = filterEarliestTime.value;
    const t2 = filterLatestTime.value;
    let matchedTime = "";
    if (!t1 && !t2) matchedTime = "any";
    else if (t1 === "08:00" && t2 === "12:00") matchedTime = "morning";
    else if (t1 === "12:00" && t2 === "17:00") matchedTime = "afternoon";
    else if (t1 === "17:00" && (t2 === "23:59" || t2 === "22:00")) matchedTime = "evening";

    timePresetBtns.forEach((btn) => {
      btn.classList.toggle("is-selected", btn.dataset.timePreset === matchedTime);
    });

    priceSegBtns.forEach((btn) => {
      btn.classList.toggle("is-selected", btn.dataset.price === draftPrice);
    });
  }

  function openFiltersModal() {
    const minTodayIso = getLocalTodayIso();
    filterStartDate.min = minTodayIso;
    filterEndDate.min = minTodayIso;
    filterStartDate.value = advancedFilters.startDate;
    filterEndDate.value = advancedFilters.endDate;
    lastDraftStartDate = advancedFilters.startDate;
    filterEarliestTime.value = advancedFilters.earliestTime;
    filterLatestTime.value = advancedFilters.latestTime;
    filterInterests.value = advancedFilters.interests;
    draftPrice = advancedFilters.price;
    filtersError.hidden = true;
    syncPresetHighlights();
    filtersModal.hidden = false;
  }

  function closeFiltersModal() {
    filtersModal.hidden = true;
  }

  function validateFilterInputs() {
    const start = filterStartDate.value;
    const end = filterEndDate.value;
    const earliest = filterEarliestTime.value;
    const latest = filterLatestTime.value;
    const minTodayIso = getLocalTodayIso();

    if ((start && start < minTodayIso) || (end && end < minTodayIso)) {
      filtersError.textContent = "Please choose today or an upcoming date (past events are hidden).";
      filtersError.hidden = false;
      return false;
    }
    if (start && end && end < start) {
      filtersError.textContent = "End date must be on or after the start date.";
      filtersError.hidden = false;
      return false;
    }
    if (earliest && latest && latest < earliest) {
      filtersError.textContent = "Latest time must be on or after the earliest time.";
      filtersError.hidden = false;
      return false;
    }
    filtersError.hidden = true;
    return true;
  }

  function commitDraftFilters({ refresh = true } = {}) {
    let start = filterStartDate.value;
    let end = filterEndDate.value;

    // Selecting a single date filters that exact date rather than all future dates.
    if (start && !end) {
      end = start;
      filterEndDate.value = end;
    } else if (end && !start) {
      start = end;
      filterStartDate.value = start;
    }

    advancedFilters.startDate = start;
    advancedFilters.endDate = end;
    advancedFilters.earliestTime = filterEarliestTime.value;
    advancedFilters.latestTime = filterLatestTime.value;
    advancedFilters.interests = filterInterests.value.trim();
    advancedFilters.price = draftPrice;
    lastDraftStartDate = start;

    updateActiveFilterChips();
    syncQuickPillStates();
    if (refresh) {
      renderDiscoverTimeline();
    }
  }

  function clearDraftFilterInputs() {
    draftPrice = "any";
    lastDraftStartDate = "";
    filterStartDate.value = "";
    filterEndDate.value = "";
    filterEarliestTime.value = "";
    filterLatestTime.value = "";
    filterInterests.value = "";
    filtersError.hidden = true;
    syncPresetHighlights();
  }

  function clearAllAdvancedFilters() {
    advancedFilters.startDate = "";
    advancedFilters.endDate = "";
    advancedFilters.earliestTime = "";
    advancedFilters.latestTime = "";
    advancedFilters.interests = "";
    advancedFilters.price = "any";
    activeFilter = "all";
    clearDraftFilterInputs();
    updateActiveFilterChips();
    syncQuickPillStates();
    renderDiscoverTimeline();
  }

  function updateActiveFilterChips() {
    const chips = [];
    if (advancedFilters.startDate || advancedFilters.endDate) {
      const label =
        advancedFilters.startDate && advancedFilters.endDate
          ? advancedFilters.startDate === advancedFilters.endDate
            ? `Date: ${formatShortDate(advancedFilters.startDate)}`
            : `Dates: ${formatShortDate(advancedFilters.startDate)} – ${formatShortDate(advancedFilters.endDate)}`
          : advancedFilters.startDate
          ? `From ${formatShortDate(advancedFilters.startDate)}`
          : `Until ${formatShortDate(advancedFilters.endDate)}`;
      chips.push({ key: "date", label });
    }
    if (advancedFilters.earliestTime || advancedFilters.latestTime) {
      const latestLabel =
        advancedFilters.latestTime === "23:59" ? "Late" : formatTime12h(advancedFilters.latestTime);
      const label =
        advancedFilters.earliestTime && advancedFilters.latestTime
          ? `Time: ${formatTime12h(advancedFilters.earliestTime)} – ${latestLabel}`
          : advancedFilters.earliestTime
          ? `After ${formatTime12h(advancedFilters.earliestTime)}`
          : `Before ${latestLabel}`;
      chips.push({ key: "time", label });
    }
    if (advancedFilters.interests) {
      chips.push({ key: "interests", label: `Interest: ${advancedFilters.interests}` });
    }
    if (advancedFilters.price !== "any") {
      chips.push({
        key: "price",
        label: advancedFilters.price === "free" ? "Free only" : "Under $40",
      });
    }

    filtersCountBadge.textContent = String(chips.length);
    filtersCountBadge.hidden = chips.length === 0;
    openFiltersBtn.classList.toggle("is-active", chips.length > 0);

    if (chips.length === 0) {
      activeFiltersBar.hidden = true;
      activeFiltersBar.innerHTML = "";
      return;
    }

    activeFiltersBar.hidden = false;
    activeFiltersBar.innerHTML = "";
    chips.forEach((chip) => {
      const el = document.createElement("span");
      el.className = "active-filter-chip";
      el.appendChild(document.createTextNode(chip.label));

      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.setAttribute("aria-label", `Remove ${chip.label}`);
      removeBtn.textContent = "×";
      removeBtn.addEventListener("click", () => {
        if (chip.key === "date") {
          advancedFilters.startDate = "";
          advancedFilters.endDate = "";
        } else if (chip.key === "time") {
          advancedFilters.earliestTime = "";
          advancedFilters.latestTime = "";
        } else if (chip.key === "interests") {
          advancedFilters.interests = "";
        } else if (chip.key === "price") {
          advancedFilters.price = "any";
        }
        updateActiveFilterChips();
        syncQuickPillStates();
        renderDiscoverTimeline();
      });
      el.appendChild(removeBtn);
      activeFiltersBar.appendChild(el);
    });

    const clearBtn = document.createElement("button");
    clearBtn.type = "button";
    clearBtn.className = "active-filter-clear";
    clearBtn.textContent = "Clear all";
    clearBtn.addEventListener("click", clearAllAdvancedFilters);
    activeFiltersBar.appendChild(clearBtn);
  }

  openFiltersBtn.addEventListener("click", openFiltersModal);
  filtersModalClose.addEventListener("click", closeFiltersModal);
  filtersModal.addEventListener("click", (e) => {
    if (e.target === filtersModal) closeFiltersModal();
  });

  datePresetBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.datePreset === "any") {
        filterStartDate.value = "";
        filterEndDate.value = "";
        lastDraftStartDate = "";
        filtersError.hidden = true;
        syncPresetHighlights();
      }
    });
  });

  timePresetBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const preset = btn.dataset.timePreset;
      if (preset === "any") {
        filterEarliestTime.value = "";
        filterLatestTime.value = "";
      } else if (preset === "morning") {
        filterEarliestTime.value = "08:00";
        filterLatestTime.value = "12:00";
      } else if (preset === "afternoon") {
        filterEarliestTime.value = "12:00";
        filterLatestTime.value = "17:00";
      } else if (preset === "evening") {
        filterEarliestTime.value = "17:00";
        filterLatestTime.value = "23:59";
      }
      filtersError.hidden = true;
      syncPresetHighlights();
    });
  });

  priceSegBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      draftPrice = btn.dataset.price;
      syncPresetHighlights();
    });
  });

  filterStartDate.addEventListener("change", () => {
    if (!filterStartDate.value) {
      // If user cleared Start date and End date was matching that single day, clear End date too.
      if (lastDraftStartDate && filterEndDate.value === lastDraftStartDate) {
        filterEndDate.value = "";
      }
    } else if (!filterEndDate.value || filterEndDate.value < filterStartDate.value) {
      filterEndDate.value = filterStartDate.value;
    }
    lastDraftStartDate = filterStartDate.value;
    filtersError.hidden = true;
    syncPresetHighlights();
  });

  filterEndDate.addEventListener("change", () => {
    if (filterEndDate.value && !filterStartDate.value) {
      filterStartDate.value = filterEndDate.value;
      lastDraftStartDate = filterStartDate.value;
    }
    filtersError.hidden = true;
    syncPresetHighlights();
  });

  filterEarliestTime.addEventListener("change", () => {
    if (filterEarliestTime.value && filterLatestTime.value && filterLatestTime.value < filterEarliestTime.value) {
      filterLatestTime.value = "";
    }
    filtersError.hidden = true;
    syncPresetHighlights();
  });

  filterLatestTime.addEventListener("change", () => {
    filtersError.hidden = true;
    syncPresetHighlights();
  });

  // Inside modal, Clear all resets draft inputs only (Cancel preserves previous live filters).
  filtersClearBtn.addEventListener("click", clearDraftFilterInputs);

  filtersForm.addEventListener("submit", (e) => {
    e.preventDefault();
    if (!validateFilterInputs()) return;
    commitDraftFilters({ refresh: true });
    closeFiltersModal();
  });

  filtersAiSearchBtn.addEventListener("click", () => {
    if (!validateFilterInputs()) return;
    // Commit filter state without firing an extra Discover fetch before switching to Chat.
    commitDraftFilters({ refresh: false });
    closeFiltersModal();

    const parts = [];
    if (advancedFilters.interests) parts.push(`about ${advancedFilters.interests}`);
    if (selectedCity !== "All Cities") parts.push(`in ${selectedCity}`);
    if (advancedFilters.startDate && advancedFilters.endDate) {
      parts.push(
        advancedFilters.startDate === advancedFilters.endDate
          ? `on ${advancedFilters.startDate}`
          : `from ${advancedFilters.startDate} to ${advancedFilters.endDate}`
      );
    } else if (advancedFilters.startDate) {
      parts.push(`from ${advancedFilters.startDate}`);
    } else if (advancedFilters.endDate) {
      parts.push(`until ${advancedFilters.endDate}`);
    }
    if (advancedFilters.earliestTime && advancedFilters.latestTime) {
      const latestText =
        advancedFilters.latestTime === "23:59" ? "late" : formatTime12h(advancedFilters.latestTime);
      parts.push(`between ${formatTime12h(advancedFilters.earliestTime)} and ${latestText}`);
    } else if (advancedFilters.earliestTime) {
      parts.push(`after ${formatTime12h(advancedFilters.earliestTime)}`);
    } else if (advancedFilters.latestTime) {
      parts.push(`before ${formatTime12h(advancedFilters.latestTime)}`);
    }
    if (advancedFilters.price === "free") parts.push("(free events only)");
    else if (advancedFilters.price === "under40") parts.push("(under $40)");

    const prompt = `Recommend events ${parts.join(" ") || "this weekend"} with ticket price comparisons`;
    const eventSearchPayload = eventSearchEnabled
      ? {
          interests: advancedFilters.interests || "",
          location: locationQuery(selectedCity),
          start_date: advancedFilters.startDate || null,
          end_date: advancedFilters.endDate || null,
          earliest: advancedFilters.earliestTime ? `${advancedFilters.earliestTime}:00` : null,
          latest: advancedFilters.latestTime ? `${advancedFilters.latestTime}:00` : null,
          price: advancedFilters.price || "any",
          limit: 5,
        }
      : null;

    startNewChat();
    sendMessage(prompt, eventSearchPayload);
  });

  /* ==================== EVENT CARD BUILDER (DISCOVER) ==================== */
  // Event fields can also come from a reopened conversation in browser storage.
  function escapeHtml(value) {
    return String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;").replaceAll('"', "&quot;");
  }

  function getRegistrationStatusBadge(rawStatus, isFree) {
    const text = String(rawStatus || "").trim() || (isFree ? "Free" : "Open");
    const low = text.toLowerCase();
    let tone = "is-open";
    if (low.includes("sold out") || low.includes("closed") || low.includes("cancel")) {
      tone = "is-closed";
    } else if (low.includes("waitlist") || low.includes("near capacity") || low.includes("few") || low.includes("approval")) {
      tone = "is-warn";
    } else if (low.includes("tba") || low.includes("tbd") || low.includes("unknown")) {
      tone = "is-muted";
    }
    return { text, tone };
  }

  function buildTimelineRow(ev) {
    const isSaved = isEventSaved(ev.id);
    const offers = Array.isArray(ev.offers) ? ev.offers : [];
    const hasMultiSite = offers.length > 1 && !ev.isFree;
    const regInfo = getRegistrationStatusBadge(ev.registrationStatus, ev.isFree);
    const timeDisplay = ev.time || (ev.dateLabel ? ev.dateLabel.split("·").pop().trim() : "TBA");
    const priceDisplay =
      ev.priceLabel ||
      (ev.bestPrice === 0
        ? "Free"
        : ev.bestPrice != null
        ? `${ev.currency || "$"}${ev.bestPrice}`
        : "See offers");
    const attendeesHtml =
      ev.attendees > 0
        ? `<div class="attendees-stack" aria-label="${ev.attendees} attending">
             <span class="mini-avatar" style="background:#6366f1">A</span>
             <span class="mini-avatar" style="background:#ec4899">M</span>
             <span class="mini-avatar" style="background:#14b8a6">R</span>
             <span class="attendee-count">+${ev.attendees}</span>
           </div>`
        : `<div class="attendees-stack">
             <span class="attendee-count">Live DB</span>
           </div>`;

    const row = document.createElement("div");
    row.className = "timeline-row";
    const tzMarkup = ev.timezoneAbbr ? `<span class="timeline-tz">${ev.timezoneAbbr}</span>` : "";
    const statusMarkup = ev.statusLabel
      ? `<span class="event-active-badge"><span class="active-dot" aria-hidden="true"></span>${ev.statusLabel}</span>`
      : "";

    row.innerHTML = `
      <div class="timeline-rail">
        <span class="timeline-dot" aria-hidden="true"></span>
        <div class="timeline-time-wrap">
          <span class="timeline-time">${escapeHtml(timeDisplay)}</span>
          ${tzMarkup}
        </div>
      </div>
      <article class="event-row-card">
        <div class="event-thumb">${getArtMarkup(ev)}</div>
        <div class="event-info">
          <button class="event-title-btn" type="button">${escapeHtml(ev.title)}</button>
          <div class="event-meta-line reg-status-line">
            <span class="reg-status-dot ${regInfo.tone}" aria-hidden="true"></span>
            <span class="reg-status-label">Registration:</span>
            <span class="reg-status-value ${regInfo.tone}"></span>
          </div>
          <div class="event-meta-line">
            <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>
            <span>${escapeHtml(ev.location)}${selectedCity === "All Cities" && ev.city ? ` · ${escapeHtml(ev.city)}` : ""}</span>
          </div>
          ${statusMarkup}
        </div>
        ${attendeesHtml}
        <div class="event-price-col">
          <span class="price-main ${hasMultiSite ? "is-best" : ""}">${escapeHtml(priceDisplay)}</span>
          ${
            hasMultiSite
              ? `<button class="compare-link-btn" type="button">Compare ${offers.length} sites ›</button>`
              : `<button class="compare-link-btn" type="button">Ask AI ›</button>`
          }
        </div>
        <button class="bookmark-btn ${isSaved ? "is-saved" : ""}" data-save-id="${escapeHtml(ev.id)}" type="button" aria-label="${isSaved ? "Remove bookmark" : "Save event"}">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
            <path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z" />
          </svg>
        </button>
      </article>
    `;

    row.querySelector(".reg-status-value").textContent = regInfo.text;

    row.querySelector(".bookmark-btn").addEventListener("click", (e) => {
      e.stopPropagation();
      toggleSaveEvent(ev);
    });

    row.querySelector(".event-title-btn").addEventListener("click", () => {
      if (offers.length > 0) {
        openCompareModal(ev);
      } else {
        switchView("chat");
        sendMessage(`Tell me more about ${ev.title}`);
      }
    });

    row.querySelector(".compare-link-btn").addEventListener("click", () => {
      if (hasMultiSite) {
        openCompareModal(ev);
      } else {
        switchView("chat");
        sendMessage(`Tell me more about ${ev.title}${ev.city ? ` in ${ev.city}` : ""}`);
      }
    });

    return row;
  }

  function buildDiscoverHeadingBase() {
    if (advancedFilters.startDate && advancedFilters.endDate) {
      return advancedFilters.startDate === advancedFilters.endDate
        ? formatHeadingDate(advancedFilters.startDate)
        : `${formatShortDate(advancedFilters.startDate)} – ${formatShortDate(advancedFilters.endDate)}`;
    }
    if (advancedFilters.startDate) {
      return `From ${formatHeadingDate(advancedFilters.startDate)}`;
    }
    if (advancedFilters.endDate) {
      return `Until ${formatHeadingDate(advancedFilters.endDate)}`;
    }
    if (activeFilter === "weekend") {
      return formatHeadingDate(satIso);
    }
    return "Upcoming Events";
  }

  function populateCityMenu(locations, regionCounts, totalUpcoming) {
    // Keep the configured order, then append other places from the live calendar.
    const places = new Map([["all-cities", { name: "All Cities", count: totalUpcoming, isAll: true }]]);
    for (const [name, timezone] of Object.entries(locations)) {
      if (name !== "All Cities") places.set(cityPhotoKey(name), { name, timezone });
    }
    for (const item of regionCounts) {
      const name = (typeof item === "string" ? item : item?.name)?.trim();
      if (!name) continue;
      const key = cityPhotoKey(name);
      if (key === "all-cities") continue;
      const place = places.get(key) || { name, timezone: item.timezone };
      // Keep the calendar's spelling for searches, e.g. Montréal shown as one option.
      place.regionName = name;
      if (typeof item.count === "number") place.count = (place.count || 0) + item.count;
      places.set(key, place);
    }
    cityCatalog = [...places.values()];
    const displayName = (name) => findCity(name)?.name || name;
    const selectedName = displayName(selectedCity);
    if (selectedName !== selectedCity) {
      selectedCity = selectedName;
      updateCityHeaderCopy();
    }
    recentCities = [...new Set(recentCities.filter((c) => typeof c === "string").map(displayName))];
    renderRecentCities();
    renderCityOptions(citySearchInput.value);
  }

  function renderRegionClocks(clocks) {
    if (!regionClocksBar) return;
    if (!Array.isArray(clocks) || clocks.length === 0) {
      regionClocksBar.hidden = true;
      regionClocksBar.innerHTML = "";
      return;
    }
    regionClocksBar.hidden = false;
    regionClocksBar.innerHTML = `<span class="active-tz-badge"><span class="active-dot" aria-hidden="true"></span>Active events only (Region TZ)</span>`;
    clocks.forEach((c) => {
      const pill = document.createElement("span");
      pill.className = "clock-pill";
      pill.innerHTML = `<strong>${c.region}</strong> · ${c.clock} ${c.timezone_abbr}`;
      regionClocksBar.appendChild(pill);
    });
  }

  function buildActiveSearchPayload(overrides = {}) {
    const interestParts = [];
    if (advancedFilters.interests) interestParts.push(advancedFilters.interests);
    let effectiveCategory = overrides.category || "";
    if (!effectiveCategory) {
      if (activeFilter === "tech") {
        effectiveCategory = "tech";
      } else if (activeFilter === "music") {
        interestParts.push("music, concert, jazz, acoustic, dj, band, karaoke, listen");
      }
    }

    return {
      interests: interestParts.join(", "),
      category: effectiveCategory,
      host: overrides.host || "",
      location: locationQuery(overrides.location ?? selectedCity),
      start_date: advancedFilters.startDate || null,
      end_date: advancedFilters.endDate || null,
      earliest: advancedFilters.earliestTime ? `${advancedFilters.earliestTime}:00` : null,
      latest: advancedFilters.latestTime ? `${advancedFilters.latestTime}:00` : null,
      price: advancedFilters.price || "any",
      limit: overrides.limit || 200,
    };
  }

  function buildActiveFilterSummary() {
    const parts = [];
    if (selectedCity && selectedCity !== "All Cities") {
      parts.push(selectedCity);
    } else {
      parts.push("All Cities");
    }
    if (advancedFilters.startDate && advancedFilters.endDate) {
      parts.push(
        advancedFilters.startDate === advancedFilters.endDate
          ? formatShortDate(advancedFilters.startDate)
          : `${formatShortDate(advancedFilters.startDate)} – ${formatShortDate(advancedFilters.endDate)}`
      );
    }
    if (advancedFilters.earliestTime || advancedFilters.latestTime) {
      const latestLabel =
        advancedFilters.latestTime === "23:59" ? "Late" : formatTime12h(advancedFilters.latestTime);
      parts.push(
        advancedFilters.earliestTime && advancedFilters.latestTime
          ? `${formatTime12h(advancedFilters.earliestTime)} – ${latestLabel}`
          : advancedFilters.earliestTime
          ? `After ${formatTime12h(advancedFilters.earliestTime)}`
          : `Before ${latestLabel}`
      );
    }
    if (advancedFilters.price === "free") parts.push("Free only");
    else if (advancedFilters.price === "under40") parts.push("Under $40");
    if (advancedFilters.interests) parts.push(`"${advancedFilters.interests}"`);
    return parts.join(" · ");
  }

  async function renderLiveDiscoverTimeline() {
    const seq = ++discoverFetchSeq;
    const headingBase = buildDiscoverHeadingBase();
    timelineDateHeading.textContent = headingBase;
    if (endedSummaryNote) endedSummaryNote.hidden = true;
    discoverTimeline.innerHTML = `
      <div class="empty-state">
        <h3>Loading active events from PostgreSQL...</h3>
        <p>Checking each event against its local region timezone.</p>
      </div>
    `;

    const payload = buildActiveSearchPayload({ limit: 200 });

    try {
      const resp = await fetch("api/events/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (seq !== discoverFetchSeq) return;
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      const apiEvents = Array.isArray(data.events) ? data.events : [];
      const filteredEnded = Number(data.filtered_ended || 0);
      renderRegionClocks(data.region_clocks || []);
      if (data.category_counts) {
        renderCategoryGrid(data.category_counts);
      }

      timelineDateHeading.textContent = `${headingBase} (${apiEvents.length} active ${apiEvents.length === 1 ? "event" : "events"})`;
      discoverTimeline.innerHTML = "";

      if (apiEvents.length === 0) {
        const endedHint =
          filteredEnded > 0
            ? ` (${filteredEnded} ended ${filteredEnded === 1 ? "event was" : "events were"} filtered out based on local region timezones.)`
            : "";
        discoverTimeline.innerHTML = `
          <div class="empty-state">
            <h3>No active events found for these filters</h3>
            <p>Try choosing a later date/time, switching to <strong>All Cities</strong>, or clearing filters.${endedHint}</p>
          </div>
        `;
        if (endedSummaryNote) endedSummaryNote.hidden = true;
        return;
      }

      apiEvents.forEach((apiEv, idx) => {
        const cardData = mapApiEventToCard(apiEv, idx);
        discoverTimeline.appendChild(buildTimelineRow(cardData));
      });

      if (endedSummaryNote) {
        if (filteredEnded > 0) {
          endedSummaryNote.textContent = `${filteredEnded} past/ended ${filteredEnded === 1 ? "event" : "events"} automatically hidden based on local region timezones.`;
          endedSummaryNote.hidden = false;
        } else {
          endedSummaryNote.hidden = true;
        }
      }
    } catch {
      if (seq !== discoverFetchSeq) return;
      discoverTimeline.innerHTML = `
        <div class="empty-state">
          <h3>Could not load live events</h3>
          <p>Check that the local AskPG server and PostgreSQL database are running.</p>
        </div>
      `;
    }
  }

  function renderDiscoverTimeline() {
    if (eventSearchEnabled) {
      renderLiveDiscoverTimeline();
      return;
    }

    const headingBase = buildDiscoverHeadingBase();
    const interestTokens = advancedFilters.interests
      .toLowerCase()
      .split(/[\s,]+/)
      .filter(Boolean);

    const filtered = EVENTS.filter((ev) => {
      const cityOk =
        selectedCity === "All Cities" ||
        (selectedCity === "Online" && /online|virtual|remote|zoom/i.test(ev.location)) ||
        (selectedCity === "India" && findCity(ev.city)?.timezone === "Asia/Kolkata") ||
        cityPhotoKey(ev.city) === cityPhotoKey(selectedCity) ||
        citySearchText(ev.location).includes(citySearchText(selectedCity));
      const filterOk = activeFilter === "all" || ev.categories.includes(activeFilter);

      const startOk = !advancedFilters.startDate || ev.eventDate >= advancedFilters.startDate;
      const endOk = !advancedFilters.endDate || ev.eventDate <= advancedFilters.endDate;
      const earliestOk = !advancedFilters.earliestTime || ev.time24 >= advancedFilters.earliestTime;
      const latestOk = !advancedFilters.latestTime || ev.time24 <= advancedFilters.latestTime;

      const priceOk =
        advancedFilters.price === "any" ||
        (advancedFilters.price === "free" && ev.isFree) ||
        (advancedFilters.price === "under40" && (ev.isFree || (ev.currency === "$" && ev.bestPrice <= 40)));

      const haystack = `${ev.title} ${ev.organizer} ${ev.location} ${ev.categories.join(" ")}`.toLowerCase();
      const interestOk =
        interestTokens.length === 0 || interestTokens.some((token) => haystack.includes(token));

      return cityOk && filterOk && startOk && endOk && earliestOk && latestOk && priceOk && interestOk;
    });

    timelineDateHeading.textContent = `${headingBase} (${filtered.length})`;
    discoverTimeline.innerHTML = "";
    if (filtered.length === 0) {
      discoverTimeline.innerHTML = `
        <div class="empty-state">
          <h3>No matching events for these filters</h3>
          <p>Try widening your date/time range, clearing filters, or click <strong>✦ Search live DB</strong> inside Filters to query PostgreSQL.</p>
        </div>
      `;
      return;
    }

    filtered.forEach((ev) => discoverTimeline.appendChild(buildTimelineRow(ev)));
  }

  function renderSavedView() {
    const items = [...savedEventsMap.values()];
    savedList.innerHTML = "";
    if (items.length === 0) {
      savedList.innerHTML = `
        <div class="empty-state">
          <h3>No saved events yet</h3>
          <p>Tap the bookmark icon on any event in Discover or the heart icon in Ask AI to save it here.</p>
        </div>
      `;
      return;
    }
    items.forEach((ev) => savedList.appendChild(buildTimelineRow(ev)));
  }

  /* ==================== COMPARE TICKETS MODAL ==================== */
  function openCompareModal(ev) {
    const sorted = [...ev.offers].sort((a, b) => {
      const pa = a.price == null ? Number.POSITIVE_INFINITY : a.price;
      const pb = b.price == null ? Number.POSITIVE_INFINITY : b.price;
      return pa - pb;
    });
    const best = sorted[0];
    const next = sorted[1];

    compareModalTitle.textContent = ev.title;
    compareModalMeta.textContent = `${ev.dateLabel} · ${ev.location}`;

    if (best && next && best.price != null && next.price != null && next.price > best.price) {
      const diff = next.price - best.price;
      compareSavingsBanner.textContent = `✓ Best of ${sorted.length} sites: ${ev.currency}${best.price} total on ${best.site} (${ev.currency}${diff} less than the next offer)`;
      compareSavingsBanner.hidden = false;
    } else if (best && best.price === 0) {
      compareSavingsBanner.textContent = `✓ Free entry available on ${best.site}`;
      compareSavingsBanner.hidden = false;
    } else if (ev.recommendation) {
      compareSavingsBanner.textContent = `✓ ${ev.recommendation}`;
      compareSavingsBanner.hidden = false;
    } else {
      compareSavingsBanner.hidden = true;
    }

    compareOffersList.innerHTML = "";
    sorted.forEach((offer, idx) => {
      const isBest = idx === 0 && offer.price != null;
      const item = document.createElement("div");
      item.className = `offer-row ${isBest ? "is-best" : ""}`;
      const curr = offer.currency || ev.currency || "$";
      const priceText = offer.price == null ? "Check site" : offer.price === 0 ? "Free" : `${curr}${offer.price}`;
      item.innerHTML = `
        <div>
          <div class="offer-site">
            ${escapeHtml(offer.site)}
            ${isBest ? '<span class="offer-best-badge">Best Price</span>' : ""}
          </div>
          <div class="offer-sub">${escapeHtml(offer.tier)} · ${escapeHtml(offer.status)}</div>
        </div>
        <div class="offer-right">
          <span class="offer-price">${escapeHtml(priceText)}</span>
          <a class="offer-book-link" target="_blank" rel="noopener noreferrer">Book →</a>
        </div>
      `;
      if (/^https?:\/\//i.test(offer.url)) item.querySelector("a").href = offer.url;
      compareOffersList.appendChild(item);
    });

    compareModal.hidden = false;
  }

  function closeCompareModal() {
    compareModal.hidden = true;
  }

  compareModalClose.addEventListener("click", closeCompareModal);
  compareModal.addEventListener("click", (e) => {
    if (e.target === compareModal) closeCompareModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (!compareModal.hidden) closeCompareModal();
      if (!filtersModal.hidden) closeFiltersModal();
    }
  });

  /* ==================== CHAT HISTORY ==================== */
  function loadHistory() {
    try {
      const chats = JSON.parse(localStorage.getItem(historyKey) || "[]");
      if (!Array.isArray(chats)) return [];
      return chats.filter((chat) =>
        typeof chat?.id === "string" && chat.id.length > 0 && chat.id.length <= 128 &&
        Number.isFinite(new Date(chat.updatedAt).getTime()) &&
        Array.isArray(chat.messages) && chat.messages[0]?.role === "user" &&
        chat.messages.every((m) => (m?.role === "user" || m?.role === "bot") && typeof m.text === "string")
      ).slice(0, historyLimit);
    } catch (error) {
      temporaryHistory = !(error instanceof SyntaxError);
      return [];
    }
  }

  function saveHistory() {
    try {
      localStorage.setItem(historyKey, JSON.stringify(recentChats));
      temporaryHistory = false;
    } catch {
      // Keep chats usable in this tab if storage is blocked or full.
      temporaryHistory = true;
    }
    if (historyPanel.matches(":popover-open")) renderHistory();
  }

  // A second tab may add or delete a chat. Keep in-flight requests tied to their original objects.
  window.addEventListener("storage", (event) => {
    if (temporaryHistory || (event.key !== historyKey && event.key !== null)) return;
    const previous = new Map(recentChats.map((chat) => [chat.id, chat]));
    recentChats = loadHistory().map((chat) => {
      const existing = previous.get(chat.id);
      return existing && (existing.updatedAt === chat.updatedAt || pendingReplies.has(chat.id))
        ? existing : chat;
    });
    if (historyPanel.matches(":popover-open")) renderHistory();
  });

  function recordMessage(chat, role, text, isError = false, events = []) {
    chat.messages.push({ role, text: String(text), isError, events });
    chat.updatedAt = Date.now();
    recentChats = [chat, ...recentChats.filter((item) => item.id !== chat.id)].slice(0, historyLimit);
    saveHistory();
    if (chat === currentChat) appendMessage(role, String(text), isError, events);
  }

  function closeHistory() {
    if (historyPanel.matches(":popover-open")) historyPanel.hidePopover();
  }

  function renderHistory() {
    historyList.replaceChildren();
    historyEmpty.hidden = recentChats.length > 0;
    historyStorage.textContent = temporaryHistory
      ? "Storage unavailable. Chats stay in this tab."
      : `Last ${historyLimit} chats saved in this browser`;
    const today = new Date();
    const yesterday = new Date(today);
    yesterday.setDate(today.getDate() - 1);
    let lastDay;
    for (const chat of recentChats) {
      const date = new Date(chat.updatedAt);
      const day = date.toDateString();
      if (day !== lastDay) {
        const heading = document.createElement("h3");
        heading.textContent = day === today.toDateString() ? "Today"
          : day === yesterday.toDateString() ? "Yesterday"
          : date.toLocaleDateString(undefined, { dateStyle: "medium" });
        historyList.appendChild(heading);
        lastDay = day;
      }

      const row = historyItem.content.firstElementChild.cloneNode(true);
      const title = chat.messages[0].text;
      const open = row.querySelector(".history-open");
      open.title = title;
      if (chat === currentChat) open.setAttribute("aria-current", "true");
      row.querySelector(".history-title").textContent = title;
      const time = row.querySelector("time");
      time.dateTime = date.toISOString();
      time.textContent = date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
      open.addEventListener("click", () => openChat(chat));

      const remove = row.querySelector(".history-delete");
      remove.setAttribute("aria-label", `Delete chat “${title}”`);
      remove.addEventListener("click", () => {
        if (!window.confirm("Delete this chat from this browser?")) return;
        recentChats = recentChats.filter((item) => item !== chat);
        if (chat === currentChat) resetConversation();
        saveHistory();
        historyPanel.querySelector("button").focus();
      });
      historyList.appendChild(row);
    }
  }

  historyPanel.addEventListener("beforetoggle", (event) => {
    if (event.newState === "open") {
      renderHistory();
      historyList.scrollTop = 0;
    }
  });
  document.getElementById("history-new-chat").addEventListener("click", startNewChat);

  function resetConversation() {
    currentChat = { id: createSessionId(), messages: [] };
    chatFeed.hidden = true;
    chatFeed.replaceChildren();
    chatInput.value = "";
    resizeInput();
    updateSendState();
  }

  function startNewChat() {
    resetConversation();
    showHome();
  }

  function openChat(chat) {
    closeHistory();
    if (chat !== currentChat) {
      currentChat = chat;
      chatFeed.replaceChildren();
      chatInput.value = "";
      for (const message of chat.messages) {
        appendMessage(message.role, message.text, message.isError, message.events);
      }
      const typing = pendingReplies.get(chat.id);
      if (typing) chatFeed.appendChild(typing);
    }
    chatFeed.hidden = false;
    resizeInput();
    updateSendState();
    scrollToBottom();
    chatInput.focus();
  }

  /* ==================== CHAT VIEW & LIVE /api/chat ==================== */
  function scrollToBottom() {
    chatFeed.scrollTop = chatFeed.scrollHeight;
  }

  function resizeInput() {
    chatInput.style.height = "auto";
    chatInput.style.height = `${Math.min(chatInput.scrollHeight, 120)}px`;
  }

  function updateSendState() {
    sendButton.disabled = (!chatFeed.hidden && pendingReplies.has(currentChat.id)) || !chatInput.value.trim();
  }

  function renderBotMarkdown(container, text) {
    if (typeof marked === "undefined" || typeof DOMPurify === "undefined") {
      container.textContent = text;
      return;
    }

    const rawHtml = marked.parse(text);
    container.innerHTML = DOMPurify.sanitize(rawHtml);

    container.querySelectorAll("a").forEach((anchor) => {
      if (anchor.hasAttribute("href")) {
        anchor.setAttribute("target", "_blank");
        anchor.setAttribute("rel", "noopener noreferrer");
      }
    });

    container.querySelectorAll("table").forEach((table) => {
      const wrapper = document.createElement("div");
      wrapper.className = "table-wrap";
      table.parentNode.insertBefore(wrapper, table);
      wrapper.appendChild(table);
    });
  }

  function formatCurrency(currency) {
    if (!currency || typeof currency !== "string") return "$";
    const map = { USD: "$", INR: "₹", EUR: "€", GBP: "£" };
    return map[currency.toUpperCase()] || `${currency} `;
  }

  function formatApiDate(dateStr, timeStr) {
    if (!dateStr) return "";
    const parts = [dateStr];
    if (timeStr) {
      parts.push(String(timeStr).slice(0, 5));
    }
    return parts.join(" · ");
  }

  function mapApiEventToCard(apiEv, idx) {
    const artKey = ART_KEYS[idx % ART_KEYS.length];
    const comparisons = Array.isArray(apiEv.comparisons) ? apiEv.comparisons : [];
    const primary = comparisons[0] || { offers: [], recommendation: "", has_winner: false };
    const offers = (Array.isArray(primary.offers) ? primary.offers : []).filter(Boolean).map((o) => {
      const totalVal = o.total != null ? Number(o.total) : o.price != null ? Number(o.price) : null;
      return {
        site: o.site || "Seller",
        tier: o.ticket_type || primary.ticket_type || "Standard",
        price: totalVal,
        fees: o.fees != null ? Number(o.fees) : 0,
        status: o.recorded ? `Checked ${o.recorded}` : "Available",
        url: o.url || "#",
        currency: formatCurrency(o.currency),
      };
    });

    const priced = offers.filter((o) => o.price !== null && !Number.isNaN(o.price));
    priced.sort((a, b) => a.price - b.price);
    const best = priced[0] || null;
    const currency = best ? best.currency : "$";
    const bestPrice = best ? best.price : null;
    const timeStr = apiEv.time ? formatTime12h(String(apiEv.time).slice(0, 5)) : "TBA";

    return {
      id: `live-${apiEv.id}`,
      eventDate: apiEv.date || "",
      time24: apiEv.time ? String(apiEv.time).slice(0, 5) : "",
      time: timeStr,
      dateLabel: `${formatApiDate(apiEv.date, apiEv.time)}${apiEv.timezone_abbr ? ` ${apiEv.timezone_abbr}` : ""}`,
      title: apiEv.name || "Event",
      organizer: best ? best.site : "Live Calendar",
      registrationStatus: apiEv.registration_status || "",
      orgColor: "#5b3df5",
      location: apiEv.location || "Location TBA",
      city: "",
      timezone: apiEv.timezone || "",
      timezoneAbbr: apiEv.timezone_abbr || "",
      statusLabel: apiEv.status_label || "",
      attendees: 0,
      artKey,
      art: ART[artKey],
      priceLabel:
        bestPrice === 0
          ? "Free"
          : bestPrice != null
          ? `${offers.length > 1 ? "From " : ""}${currency}${bestPrice}`
          : "See offers",
      isFree: bestPrice === 0,
      currency,
      bestPrice,
      recommendation: primary.recommendation || "",
      hasWinner: Boolean(primary.has_winner),
      offers: offers.length > 0 ? offers : [],
    };
  }

  function buildChatEventCard(ev) {
    const card = document.createElement("div");
    card.className = "chat-event-card";

    const priced = (ev.offers || [])
      .filter((o) => o.price !== null && !Number.isNaN(o.price))
      .sort((a, b) => a.price - b.price);
    const best = priced[0];
    const next = priced[1];
    const diff = best && next && next.price > best.price ? next.price - best.price : 0;
    const isLiked = isEventSaved(ev.id);

    const priceDisplay =
      ev.bestPrice === 0
        ? "Free"
        : ev.bestPrice != null
        ? `${ev.currency}${ev.bestPrice} total`
        : "See offers";

    const savingsText =
      ev.recommendation ||
      (diff > 0
        ? `${ev.currency}${diff} less than the next offer`
        : ev.bestPrice === 0
        ? "Free admission"
        : "");

    const siteBadge =
      ev.offers && ev.offers.length > 1
        ? `<span class="best-site-pill"><span class="best-site-check">✓</span> Best of ${ev.offers.length} sites</span>`
        : ev.offers && ev.offers.length === 1
        ? `<span class="best-site-pill"><span class="best-site-check">✓</span> ${escapeHtml(ev.offers[0].site)}</span>`
        : "";

    card.innerHTML = `
      <div class="chat-event-cover">${getArtMarkup(ev)}</div>
      <div class="chat-event-body">
        <div class="chat-event-top">
          <h3 class="chat-event-title">${escapeHtml(ev.title)}</h3>
          <button class="heart-btn ${isLiked ? "is-liked" : ""}" data-save-id="${escapeHtml(ev.id)}" type="button" aria-label="${isLiked ? "Remove from saved" : "Save event"}">
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
              <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/>
            </svg>
          </button>
        </div>
        <div class="chat-event-meta">
          <span>${escapeHtml(ev.dateLabel)}</span>
          <span>
            <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>
            ${escapeHtml(ev.location)}
          </span>
        </div>
        <div class="chat-event-divider"></div>
        <div class="chat-price-row">
          <span class="chat-price-total">${escapeHtml(priceDisplay)}</span>
          ${siteBadge}
        </div>
        ${savingsText ? `<p class="chat-savings-text">${escapeHtml(savingsText)}</p>` : ""}
        ${
          ev.offers && ev.offers.length > 0
            ? `<button class="compare-cta-btn" type="button">Compare tickets →</button>`
            : ""
        }
      </div>
    `;

    const compareBtn = card.querySelector(".compare-cta-btn");
    if (compareBtn) {
      compareBtn.addEventListener("click", () => openCompareModal(ev));
    }

    const heartBtn = card.querySelector(".heart-btn");
    heartBtn.addEventListener("click", () => {
      toggleSaveEvent(ev);
    });

    return card;
  }

  function appendMessage(role, text, isError = false, events = []) {
    const row = document.createElement("div");
    row.className = `message-row ${role}${isError ? " error" : ""}`;

    const content = document.createElement("div");
    if (role === "user") {
      content.className = "user-message";
      content.textContent = text;
    } else {
      content.className = "bot-message";
      if (isError) {
        content.textContent = text;
      } else {
        const lead = document.createElement("div");
        lead.className = "bot-lead";

        const sparkle = document.createElement("span");
        sparkle.className = "bot-sparkle-icon";
        sparkle.setAttribute("aria-hidden", "true");
        sparkle.textContent = "✦";

        const md = document.createElement("div");
        md.className = "bot-markdown";
        renderBotMarkdown(md, text);

        lead.appendChild(sparkle);
        lead.appendChild(md);
        content.appendChild(lead);

        if (Array.isArray(events) && events.length > 0) {
          const cardsWrap = document.createElement("div");
          cardsWrap.className = "chat-events-stack";
          events.forEach((apiEv, idx) => {
            if (!apiEv || typeof apiEv.name !== "string") return;
            cardsWrap.appendChild(buildChatEventCard(mapApiEventToCard(apiEv, idx)));
          });
          content.appendChild(cardsWrap);
        }
      }
    }

    row.appendChild(content);
    chatFeed.appendChild(row);
    scrollToBottom();
    return row;
  }

  function showTypingIndicator() {
    const row = document.createElement("div");
    row.className = "message-row bot";

    const content = document.createElement("div");
    content.className = "bot-message";

    const indicator = document.createElement("div");
    indicator.className = "typing-indicator";
    indicator.setAttribute("aria-label", "Assistant is typing");

    for (let i = 0; i < 3; i += 1) {
      const dot = document.createElement("span");
      dot.className = "typing-dot";
      indicator.appendChild(dot);
    }

    content.appendChild(indicator);
    row.appendChild(content);
    chatFeed.appendChild(row);
    scrollToBottom();
    return row;
  }

  async function sendMessage(overrideText, eventSearch = null) {
    const message = (typeof overrideText === "string" ? overrideText : chatInput.value).trim();
    if (!message) return;

    // A fresh home search starts its own thread. Resume and History continue an existing one.
    closeHistory();
    if (chatFeed.hidden && currentChat.messages.length) resetConversation();
    const chat = currentChat;
    if (pendingReplies.has(chat.id)) return;
    chatFeed.hidden = false;
    chatInput.value = "";
    resizeInput();
    recordMessage(chat, "user", message);
    const typingRow = showTypingIndicator();
    pendingReplies.set(chat.id, typingRow);
    updateSendState();

    const bodyPayload = {
      session_id: chat.id,
      message,
    };
    if (eventSearch) {
      bodyPayload.event_search = eventSearch;
    }

    let reply;
    let isError = false;
    let events = [];
    try {
      const response = await fetch("api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(bodyPayload),
      });

      const data = await response.json().catch(() => ({}));
      if (response.ok) {
        reply = data.reply || "No response received.";
        events = data.events || [];
      } else {
        isError = true;
        reply = data.detail || `Request failed (${response.status}).`;
      }
    } catch {
      isError = true;
      reply = "Unable to reach the local server. Please check if it is running.";
    }
    typingRow.remove();
    pendingReplies.delete(chat.id);
    // The user can switch or delete threads while this request is in flight.
    if (recentChats.includes(chat)) recordMessage(chat, "bot", reply, isError, events);
    if (chat === currentChat) {
      updateSendState();
      if (!chatFeed.hidden && views.chat.classList.contains("is-active") && !historyPanel.matches(":popover-open")) {
        chatInput.focus();
      }
    }
  }

  newChatBtn.addEventListener("click", startNewChat);
  resumeChatBtn?.addEventListener("click", () => openChat(currentChat));

  followupChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      let prompt = chip.dataset.prompt;
      if (prompt && prompt.includes("closer to me") && selectedCity !== "All Cities") {
        prompt = `Show events in ${selectedCity} with the best ticket prices`;
      }
      if (prompt) sendMessage(prompt);
    });
  });

  chatInput.addEventListener("input", () => {
    resizeInput();
    updateSendState();
  });

  chatInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      sendMessage();
    }
  });

  chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    sendMessage();
  });

  /* Optional browser speech recognition for mic button */
  micButton.addEventListener("click", () => {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      chatInput.focus();
      return;
    }
    const recognition = new SpeechRec();
    recognition.lang = "en-US";
    recognition.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript || "";
      if (transcript) {
        chatInput.value = transcript;
        resizeInput();
        updateSendState();
        chatInput.focus();
      }
    };
    recognition.start();
  });

  /* ==================== DISCOVER HUB (CATEGORIES, CALENDARS, LOCAL) ==================== */
  const CATEGORY_META = [
    {
      slug: "family",
      label: "Family",
      color: "#a855f7",
      bg: "#f3e8ff",
      icon: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-9.5z"/><path d="M12 17s-3.5-2.2-3.5-4.6a2 2 0 0 1 3.5-1.3 2 2 0 0 1 3.5 1.3C15.5 14.8 12 17 12 17z"/></svg>`,
    },
    {
      slug: "books",
      label: "Books",
      color: "#ca8a04",
      bg: "#fef9c3",
      icon: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M2 5.5A2.5 2.5 0 0 1 4.5 3H12v18H4.5A2.5 2.5 0 0 1 2 18.5v-13z"/><path d="M22 5.5A2.5 2.5 0 0 0 19.5 3H12v18h7.5a2.5 2.5 0 0 0 2.5-2.5v-13z"/></svg>`,
    },
    {
      slug: "games",
      label: "Games",
      color: "#ea580c",
      bg: "#ffedd5",
      icon: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="4"/><circle cx="8.5" cy="8.5" r="1.2" fill="currentColor"/><circle cx="15.5" cy="8.5" r="1.2" fill="currentColor"/><circle cx="12" cy="12" r="1.2" fill="currentColor"/><circle cx="8.5" cy="15.5" r="1.2" fill="currentColor"/><circle cx="15.5" cy="15.5" r="1.2" fill="currentColor"/></svg>`,
    },
    {
      slug: "tech",
      label: "Tech",
      color: "#4f46e5",
      bg: "#e0e7ff",
      icon: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M2 20h20"/><polyline points="10 8 8 10 10 12"/><polyline points="14 8 16 10 14 12"/></svg>`,
    },
    {
      slug: "food_drink",
      label: "Food & Drink",
      color: "#d97706",
      bg: "#fef3c7",
      icon: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12h16a7 7 0 0 1-7 7h-2a7 7 0 0 1-7-7z"/><path d="M8 12V7"/><path d="M12 12V6"/><path d="M16 12V7"/><path d="M7 5l10-2"/></svg>`,
    },
    {
      slug: "ai",
      label: "AI",
      color: "#db2777",
      bg: "#fce7f3",
      icon: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="3"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M1 9h3M1 15h3M20 9h3M20 15h3"/><circle cx="12" cy="12" r="2"/></svg>`,
    },
    {
      slug: "running",
      label: "Running",
      color: "#65a30d",
      bg: "#ecfccb",
      icon: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="14" cy="4.5" r="2"/><path d="M7 17l3-4 2.5 2 2-4.5"/><path d="M9 9.5l3.5-1.5 3.5 2.5"/><path d="M13 15l3 5"/><path d="M5 20h4"/></svg>`,
    },
    {
      slug: "arts_culture",
      label: "Arts & Culture",
      color: "#a16207",
      bg: "#fef9c3",
      icon: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3a9 9 0 1 0 0 18 2.2 2.2 0 0 0 2.2-2.2c0-.6-.2-1.1-.6-1.5-.3-.4-.5-.8-.5-1.3a1.8 1.8 0 0 1 1.8-1.8h2.1A4 4 0 0 0 21 10.2C21 6.1 17 3 12 3z"/><circle cx="7.5" cy="10.5" r="1" fill="currentColor"/><circle cx="10.5" cy="7.5" r="1" fill="currentColor"/><circle cx="15" cy="7.5" r="1" fill="currentColor"/></svg>`,
    },
    {
      slug: "climate",
      label: "Climate",
      color: "#16a34a",
      bg: "#dcfce7",
      icon: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 14c1.5-3 4.5-5 8-5-1 3.5-3 6.5-6 7.5"/><path d="M8 14l-1.5 3.5"/></svg>`,
    },
    {
      slug: "fitness",
      label: "Fitness",
      color: "#0284c7",
      bg: "#e0f2fe",
      icon: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 6.5l11 11"/><path d="M21 21l-1-1"/><path d="M3 21l9-9"/><path d="M14.5 4.5a4 4 0 0 1 5.5 5.5l-4 4-5.5-5.5 4-4z"/></svg>`,
    },
    {
      slug: "wellness",
      label: "Wellness",
      color: "#0d9488",
      bg: "#ccfbf1",
      icon: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4c2.5 3 3.5 6 3.5 9a3.5 3.5 0 0 1-7 0c0-3 1-6 3.5-9z"/><path d="M12 16.5C8 16.5 4.5 14 3.5 10c3 0 6 1.5 7.5 4"/><path d="M12 16.5c4 0 7.5-2.5 8.5-6.5-3 0-6 1.5-7.5 4"/></svg>`,
    },
    {
      slug: "crypto",
      label: "Crypto",
      color: "#7c3aed",
      bg: "#ede9fe",
      icon: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M9.5 8h4a2 2 0 0 1 0 4h-4h4.5a2 2 0 0 1 0 4H9.5V8z"/><path d="M11 6v2M14 6v2M11 16v2M14 16v2"/></svg>`,
    },
  ];

  let detailFetchSeq = 0;

  function formatCompactCount(count) {
    const n = Number(count || 0);
    if (n >= 1000) return `${(n / 1000).toFixed(n % 1000 === 0 ? 0 : 1)}k Events`;
    return `${n} ${n === 1 ? "Event" : "Events"}`;
  }

  function renderCategoryGrid(countsInput = {}) {
    if (!categoryGrid) return;
    const countMap = new Map();
    if (Array.isArray(countsInput)) {
      countsInput.forEach((c) => countMap.set(c.slug, Number(c.count || 0)));
    } else if (countsInput && typeof countsInput === "object") {
      Object.entries(countsInput).forEach(([slug, val]) => {
        countMap.set(slug, Number(val || 0));
      });
    }
    categoryGrid.innerHTML = "";

    CATEGORY_META.forEach((cat) => {
      const count = countMap.has(cat.slug) ? countMap.get(cat.slug) : 0;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "category-card-btn";
      btn.innerHTML = `
        <span class="category-icon-wrap" style="background:${cat.bg};color:${cat.color}">${cat.icon}</span>
        <span class="category-card-text">
          <span class="category-card-name">${cat.label}</span>
          <span class="category-card-count">${formatCompactCount(count)}</span>
        </span>
      `;
      btn.addEventListener("click", () => {
        openDiscoverDetail({
          type: "category",
          value: cat.slug,
          label: cat.label,
          kicker: "Category",
          subtitle: `Active ${cat.label} events evaluated in each region's local timezone`,
          color: cat.color,
          bg: cat.bg,
          iconHtml: cat.icon,
          pushHash: true,
        });
      });
      categoryGrid.appendChild(btn);
    });
  }

  async function openDiscoverDetail({
    type,
    value,
    label,
    kicker,
    subtitle,
    color,
    bg,
    iconHtml,
    pushHash = false,
  }) {
    const seq = ++detailFetchSeq;
    detailKicker.textContent = kicker || "Discover";
    detailHeading.textContent = label || value;
    detailSubtitle.textContent = subtitle || "";
    detailIconBadge.style.background = bg || "#ede9fe";
    detailIconBadge.style.color = color || "#5b3df5";
    detailIconBadge.innerHTML = iconHtml || "✦";
    detailClocksBar.hidden = true;
    detailClocksBar.innerHTML = "";
    detailEndedNote.hidden = true;

    detailEventsList.innerHTML = `
      <div class="empty-state">
        <h3>Loading active ${label} events...</h3>
        <p>Checking each event against its local region timezone.</p>
      </div>
    `;

    if (pushHash) {
      window.location.hash = `${type}/${encodeURIComponent(value)}`;
    }
    switchView("detail", type === "city" ? value : selectedCity);

    const filterSummary = buildActiveFilterSummary();
    const payload = buildActiveSearchPayload({
      category: type === "category" ? value : "",
      host: type === "host" ? value : "",
      location: type === "city" ? value : undefined,
      limit: 200,
    });

    try {
      const resp = await fetch("api/events/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (seq !== detailFetchSeq) return;
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      const apiEvents = Array.isArray(data.events) ? data.events : [];
      const filteredEnded = Number(data.filtered_ended || 0);
      const clocks = Array.isArray(data.region_clocks) ? data.region_clocks : [];

      detailSubtitle.textContent = `${apiEvents.length} active ${apiEvents.length === 1 ? "event" : "events"} · ${filterSummary}`;

      if (clocks.length > 0) {
        detailClocksBar.hidden = false;
        detailClocksBar.innerHTML = `<span class="active-tz-badge"><span class="active-dot" aria-hidden="true"></span>Active events only (Region TZ)</span>`;
        clocks.forEach((c) => {
          const pill = document.createElement("span");
          pill.className = "clock-pill";
          pill.innerHTML = `<strong>${c.region}</strong> · ${c.clock} ${c.timezone_abbr}`;
          detailClocksBar.appendChild(pill);
        });
      }

      detailEventsList.innerHTML = "";
      if (apiEvents.length === 0) {
        detailEventsList.innerHTML = `
          <div class="empty-state">
            <h3>No active ${label} events right now</h3>
            <p>All past events are automatically hidden based on their region timezone. You can ask AI to search related topics or go back to Discover.</p>
          </div>
        `;
        return;
      }

      apiEvents.forEach((apiEv, idx) => {
        detailEventsList.appendChild(buildTimelineRow(mapApiEventToCard(apiEv, idx)));
      });

      if (filteredEnded > 0) {
        detailEndedNote.textContent = `${filteredEnded} past/ended ${filteredEnded === 1 ? "event" : "events"} automatically hidden based on local region timezones.`;
        detailEndedNote.hidden = false;
      }
    } catch {
      if (seq !== detailFetchSeq) return;
      detailEventsList.innerHTML = `
        <div class="empty-state">
          <h3>Could not load ${label} events</h3>
          <p>Check that the AskPG server and PostgreSQL database are running.</p>
        </div>
      `;
    }
  }

  function handleHashRoute() {
    const raw = (window.location.hash || "").replace(/^#/, "");
    if (!raw) {
      if (views.detail && views.detail.classList.contains("is-active")) {
        switchView("discover");
      }
      return;
    }
    const slashIdx = raw.indexOf("/");
    if (slashIdx === -1) return;
    const type = raw.slice(0, slashIdx);
    const val = decodeURIComponent(raw.slice(slashIdx + 1));
    if (type === "category") {
      const cat = CATEGORY_META.find((c) => c.slug === val);
      if (cat) {
        openDiscoverDetail({
          type: "category",
          value: cat.slug,
          label: cat.label,
          kicker: "Category",
          subtitle: `Active ${cat.label} events evaluated in each region's local timezone`,
          color: cat.color,
          bg: cat.bg,
          iconHtml: cat.icon,
          pushHash: false,
        });
      }
    } else if (type === "host" && val) {
      openDiscoverDetail({
        type: "host",
        value: val,
        label: val,
        kicker: "Featured Calendar",
        subtitle: `Active events hosted by ${val}`,
        color: "#ffffff",
        bg: "#5b3df5",
        iconHtml: `<span style="font-size:1.2rem;font-weight:800">${val[0].toUpperCase()}</span>`,
        pushHash: false,
      });
    } else if (type === "city" && val) {
      openDiscoverDetail({
        type: "city",
        value: val,
        label: val,
        kicker: "Local Events",
        subtitle: `Active events happening in ${val}`,
        color: "#ffffff",
        bg: "#5b3df5",
        iconHtml: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>`,
        pushHash: false,
      });
    }
  }

  if (detailBackBtn) {
    detailBackBtn.addEventListener("click", () => {
      if (window.location.hash) {
        history.pushState(null, "", window.location.pathname);
      }
      switchView("discover");
    });
  }
  window.addEventListener("hashchange", handleHashRoute);

  /* ==================== INIT ==================== */
  Promise.all([
    fetch("static/cities/locations.json").then((r) => r.ok ? r.json() : {}).catch(() => ({})),
    fetch("api/events/options").then((r) => r.ok ? r.json() : {}).catch(() => ({})),
  ]).then(([locations, opts]) => {
    eventSearchEnabled = Boolean(opts.enabled);
    populateCityMenu(locations, opts.region_counts || opts.regions || cityCatalog, opts.total_upcoming);
    serverTimezone = opts.timezone || "";
    if (opts.today) {
      const [y, m, d] = String(opts.today).split("-").map(Number);
      if (y && m && d) {
        todayDate = new Date(y, m - 1, d);
        const wknd = getUpcomingWeekend(todayDate);
        upcomingSat = wknd.sat;
        upcomingSun = wknd.sun;
        satIso = toIsoDate(upcomingSat);
      }
    }
    syncQuickPillStates();
    // Refresh only if Discover was opened before the event options arrived.
    if (discoverTimeline.firstElementChild) renderDiscoverTimeline();
    if (eventSearchEnabled && window.location.hash) handleHashRoute();
  });

  renderCategoryGrid([]);
  updateCityHeaderCopy();
  renderRecentCities();
  renderCityOptions("");
  updateSavedBadge();
  updateActiveFilterChips();
  syncQuickPillStates();
  updateSendState();
})();
