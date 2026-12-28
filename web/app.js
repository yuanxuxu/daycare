/**
 * Greater Vancouver Daycare Explorer - Frontend Application
 * Powered by live daily BC Data Catalogue + Official BC $10 a Day directory.
 * Supports EN / 中文, interactive Leaflet map, 10-point ratings, price/age/vacancy/$10-a-day filters.
 */

const PAGE_SIZE = 24;

const AGE_LABELS = {
    en: {
        under_36: "Under 36 Mos",
        "30mos_5yrs": "30 Mos–5 Yrs",
        preschool: "Preschool",
        kindergarten: "Kindergarten",
        school_age: "School Age (Gr 1–12)",
    },
    zh: {
        under_36: "36个月以下",
        "30mos_5yrs": "30个月–5岁",
        preschool: "学前班",
        kindergarten: "幼儿园课后",
        school_age: "学龄 (1–12岁)",
    },
};

const translations = {
    en: {
        heroBadge: "Official BC Data Catalogue • Daily 5 AM PST Sync",
        heroTitle: "Greater Vancouver",
        heroTitleHighlight: "Daycare & $10/Day Finder",
        heroSubtitle:
            "All licensed child care facilities and official $10 a Day ChildCareBC centres across Metro Vancouver — filterable by price, age, open registration, and 10-point rating.",
        statCenters: "Licensed Centres",
        statTenADay: "$10 a Day Sites",
        statOpen: "Open for Registration",
        statCities: "Municipalities",
        exploreNow: "Explore Daycares",
        browseTenADay: "✨ Browse $10 a Day Centres",
        filterTitle: "Find Your Perfect Greater Vancouver Daycare",
        filterSubtitle:
            "Filter by city, price, age group, $10/day status, open registration, and rating (out of 10)",
        searchPlaceholder: "Search by daycare name, address, city, or postal code...",
        pillTenADay: "$10 a Day Only",
        pillOpen: "Open for Registration",
        pillCcfri: "CCFRI Fee Reduction",
        pillWebsite: "Has Website",
        pillCurated: "Parent-Reviewed Picks",
        applyShort: "Apply",
        officialWebsite: "Official Website",
        cityLabel: "City / Municipality",
        allCities: "All Greater Vancouver",
        ageGroup: "Age Group",
        allAges: "All Ages",
        priceLabel: "Max Monthly Price",
        allPrices: "All Prices",
        ratingLabel: "Min Rating (Max 10)",
        anyRating: "Any",
        sortLabel: "Sort By",
        resetFilters: "Reset Filters",
        viewGrid: "Grid",
        viewList: "List",
        viewMap: "Map",
        viewDetails: "View Details",
        compare: "Compare",
        added: "✓ Added",
        openRegBadge: "Open for Registration",
        tenADayBadge: "✨ $10 a Day",
        curatedBadge: "🏆 Parent Reviewed",
        parentReviewSource: "Parent Reviews",
        bcScoreSource: "BC Quality Score",
        compareTitle: "Compare Daycares",
        compareSubtitle: "Select up to 3 daycares to compare side-by-side",
        compareEmpty: 'Click "Compare" on any daycare card to add it here',
        compareSelected: "Compare Selected",
        loadMore: "Load More",
        noMatches: "No daycares match your current filters.",
        maxCompare: "You can compare up to 3 daycares at a time.",
        subsidyTitle: "💡 BC Childcare Programs & Transparent Scoring",
        subsidySubtitle:
            "Data is synced daily at 5:00 AM PST from the official BC Data Catalogue and Province of BC $10 a Day ChildCareBC directory:",
        tenDollar: "Official $10 a Day sites cap full-time parent fees at $200/month per child.",
        ccfri:
            "Automatically lowers monthly fees up to $900/mo (under 36 mos) & $545/mo (3–5 yrs). Non-$10/day prices shown are clearly labeled CCFRI-adjusted estimates.",
        ratingMethod:
            "Curated centres display parent review ratings scaled to /10. All other centres show a transparent 0–10 BC Official Quality Score (ECE, ELF, affordability, meals, vacancies).",
        footerTitle: "Greater Vancouver Daycare Explorer",
        footerDesc:
            "Official BC Data Catalogue (Child Care Map Data) + Province of BC $10 a Day ChildCareBC Centres + curated parent reviews.",
        footerDisclaimer:
            "Synced daily via Google Cloud Scheduler. Please confirm openings and exact fees directly with each facility.",
        resources: "Official BC Sources",
        copyright: "Hosted on Google Cloud Run • Updated daily at 5:00 AM PST.",
    },
    zh: {
        heroBadge: "BC省政府官方数据 • 每日早5点(PST)自动同步",
        heroTitle: "大温哥华地区",
        heroTitleHighlight: "托儿所与$10/天查询",
        heroSubtitle:
            "收录大温哥华全部持牌托儿所及BC省官方$10/天托儿中心 — 支持按价格、年龄段、$10/天、开放报名及10分制评分筛选。",
        statCenters: "持牌托儿中心",
        statTenADay: "$10/天中心",
        statOpen: "开放报名/有空位",
        statCities: "覆盖城市",
        exploreNow: "开始探索",
        browseTenADay: "✨ 浏览$10/天托儿所",
        filterTitle: "查找您理想的大温托儿所",
        filterSubtitle: "按城市、月费、年龄段、$10/天、开放报名及评分（满分10分）精准筛选",
        searchPlaceholder: "搜索托儿所名称、地址、城市或邮编...",
        pillTenADay: "仅看 $10/天",
        pillOpen: "开放报名/有空位",
        pillCcfri: "CCFRI 政府减免",
        pillWebsite: "有官方网站",
        pillCurated: "精选家长评价",
        applyShort: "申请/排队",
        officialWebsite: "官方网站",
        cityLabel: "城市 / 区域",
        allCities: "全部大温哥华地区",
        ageGroup: "年龄段",
        allAges: "所有年龄",
        priceLabel: "最高月费预算",
        allPrices: "所有价格",
        ratingLabel: "最低评分（满分10）",
        anyRating: "不限",
        sortLabel: "排序方式",
        resetFilters: "重置筛选",
        viewGrid: "卡片",
        viewList: "列表",
        viewMap: "地图",
        viewDetails: "查看详情",
        compare: "对比",
        added: "✓ 已添加",
        openRegBadge: "开放报名",
        tenADayBadge: "✨ $10/天",
        curatedBadge: "🏆 家长精选",
        parentReviewSource: "家长评分",
        bcScoreSource: "BC官方质量分",
        compareTitle: "托儿所对比",
        compareSubtitle: "最多选择3家托儿所进行并排对比",
        compareEmpty: '点击任意托儿所卡片上的"对比"按钮添加到此处',
        compareSelected: "开始对比",
        loadMore: "加载更多",
        noMatches: "没有符合当前筛选条件的托儿所。",
        maxCompare: "最多可同时对比3家托儿所。",
        subsidyTitle: "💡 BC省托儿补贴与透明评分说明",
        subsidySubtitle: "数据每天太平洋时间早上5:00自动从BC省开放数据目录与官方$10/天名录同步：",
        tenDollar: "BC官方$10/天托儿所全职月费封顶$200/月。",
        ccfri:
            "CCFRI计划自动减免月费（36个月以下最高减$900/月，3-5岁最高减$545/月）。非$10/天中心显示的是明确标注的CCFRI预估月费。",
        ratingMethod:
            "精选托儿所展示换算为10分制的真实家长评分；其余持牌中心展示基于BC官方指标（ECE师资、ELF课程、补贴、供餐、空位更新）计算的10分制透明质量分。",
        footerTitle: "大温哥华托儿所导航",
        footerDesc: "数据来源：BC省政府开放数据目录 + 官方$10/天名录 + 家长精选评价。",
        footerDisclaimer: "通过 Google Cloud Scheduler 每日自动更新。请直接联系托儿所确认最新名额和费用。",
        resources: "BC官方数据源",
        copyright: "托管于 Google Cloud Run • 每日早5:00 PST 自动更新。",
    },
};

// Application State
let currentLang = localStorage.getItem("daycare-lang") || "en";
let allDaycares = [];
let datasetMeta = {};
let filteredDaycares = [];
let visibleLimit = PAGE_SIZE;
let currentView = "grid";
let selectedForComparison = [];

const pillState = {
    tenADay: false,
    openOnly: false,
    ccfriOnly: false,
    websiteOnly: false,
    curatedOnly: false,
};

let leafletMap = null;
let markerCluster = null;

function t(key) {
    return (translations[currentLang] && translations[currentLang][key]) || translations.en[key] || key;
}

function escapeHtml(str) {
    return String(str || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
}

function ageLabel(code) {
    return (AGE_LABELS[currentLang] && AGE_LABELS[currentLang][code]) || AGE_LABELS.en[code] || code;
}

// ============================================
// Initialization & Data Loading
// ============================================

document.addEventListener("DOMContentLoaded", () => {
    const saved = localStorage.getItem("daycare-lang");
    if (saved && translations[saved]) {
        currentLang = saved;
    }
    document.querySelectorAll(".lang-btn").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.lang === currentLang);
    });
    updateStaticTranslations();
    wireFilterEvents();
    fetchDataset();
});

async function fetchDataset() {
    try {
        const res = await fetch("/api/daycares");
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const payload = await res.json();
        allDaycares = payload.daycares || [];
        datasetMeta = payload.meta || {};
        hydrateHeroStats();
        populateCityDropdown();
        applyFilters();
    } catch (err) {
        console.error("Failed to load daycares:", err);
        document.getElementById("daycareGrid").innerHTML = `
            <div class="loading-state">
                Unable to load daycare data right now. Please refresh in a moment.
            </div>
        `;
    }
}

function hydrateHeroStats() {
    const cities = datasetMeta.cities || {};
    document.getElementById("statTotal").textContent = (datasetMeta.total_count || allDaycares.length).toLocaleString();
    document.getElementById("statTenADay").textContent = (datasetMeta.ten_a_day_count || 0).toLocaleString();
    document.getElementById("statOpen").textContent = (datasetMeta.open_count || 0).toLocaleString();
    document.getElementById("statCities").textContent = Object.keys(cities).length.toString();

    if (datasetMeta.synced_at) {
        const dt = new Date(datasetMeta.synced_at);
        const formatted = dt.toLocaleString("en-CA", {
            timeZone: "America/Vancouver",
            year: "numeric",
            month: "short",
            day: "numeric",
            hour: "2-digit",
            minute: "2-digit",
            timeZoneName: "short",
        });
        document.getElementById("lastSyncedText").textContent =
            currentLang === "zh" ? `最近同步时间：${formatted}` : `Last synced from BC Gov: ${formatted}`;
    }
}

function populateCityDropdown() {
    const select = document.getElementById("cityFilter");
    const current = select.value;
    const cities = datasetMeta.cities || {};
    select.innerHTML = `<option value="all">${t("allCities")} (${allDaycares.length.toLocaleString()})</option>`;
    Object.entries(cities).forEach(([city, count]) => {
        const opt = document.createElement("option");
        opt.value = city;
        opt.textContent = `${city} (${count})`;
        select.appendChild(opt);
    });
    if ([...select.options].some((o) => o.value === current)) {
        select.value = current;
    }
}

// ============================================
// Language Switching
// ============================================

function switchLanguage(lang) {
    currentLang = lang;
    localStorage.setItem("daycare-lang", lang);
    document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
    document.querySelectorAll(".lang-btn").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.lang === lang);
    });
    updateStaticTranslations();
    hydrateHeroStats();
    populateCityDropdown();
    renderResults();
    updateCompareSelection();
}

function updateStaticTranslations() {
    document.querySelectorAll("[data-i18n]").forEach((el) => {
        const key = el.dataset.i18n;
        if (translations[currentLang][key]) {
            el.textContent = translations[currentLang][key];
        }
    });
    const searchInput = document.getElementById("searchInput");
    if (searchInput) searchInput.placeholder = t("searchPlaceholder");
    updateRatingSliderLabel();
}

// ============================================
// Filtering & Sorting
// ============================================

function wireFilterEvents() {
    let searchTimer = null;
    const searchInput = document.getElementById("searchInput");
    searchInput.addEventListener("input", () => {
        document.getElementById("clearSearchBtn").style.display = searchInput.value ? "block" : "none";
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => {
            visibleLimit = PAGE_SIZE;
            applyFilters();
        }, 180);
    });

    ["cityFilter", "ageFilter", "priceFilter", "sortFilter"].forEach((id) => {
        document.getElementById(id).addEventListener("change", () => {
            visibleLimit = PAGE_SIZE;
            applyFilters();
        });
    });

    const ratingSlider = document.getElementById("ratingFilter");
    ratingSlider.addEventListener("input", () => {
        updateRatingSliderLabel();
        visibleLimit = PAGE_SIZE;
        applyFilters();
    });
}

function updateRatingSliderLabel() {
    const val = parseFloat(document.getElementById("ratingFilter").value);
    document.getElementById("ratingValueLabel").textContent = val > 0 ? `${val.toFixed(1)}+ / 10` : t("anyRating");
}

function togglePill(key) {
    pillState[key] = !pillState[key];
    const idMap = {
        tenADay: "pillTenADay",
        openOnly: "pillOpen",
        ccfriOnly: "pillCcfri",
        websiteOnly: "pillWebsite",
        curatedOnly: "pillCurated",
    };
    document.getElementById(idMap[key]).classList.toggle("active", pillState[key]);
    visibleLimit = PAGE_SIZE;
    applyFilters();
}

function quickFilterTenADay() {
    if (!pillState.tenADay) togglePill("tenADay");
    document.getElementById("explorer").scrollIntoView({ behavior: "smooth" });
}

function clearSearch() {
    const input = document.getElementById("searchInput");
    input.value = "";
    document.getElementById("clearSearchBtn").style.display = "none";
    visibleLimit = PAGE_SIZE;
    applyFilters();
}

function resetFilters() {
    document.getElementById("searchInput").value = "";
    document.getElementById("clearSearchBtn").style.display = "none";
    document.getElementById("cityFilter").value = "all";
    document.getElementById("ageFilter").value = "all";
    document.getElementById("priceFilter").value = "all";
    document.getElementById("ratingFilter").value = "0";
    document.getElementById("sortFilter").value = "rating_desc";
    Object.keys(pillState).forEach((k) => (pillState[k] = false));
    ["pillTenADay", "pillOpen", "pillCcfri", "pillWebsite", "pillCurated"].forEach((id) => {
        document.getElementById(id).classList.remove("active");
    });
    updateRatingSliderLabel();
    visibleLimit = PAGE_SIZE;
    applyFilters();
}

function applyFilters() {
    const q = (document.getElementById("searchInput").value || "").trim().toLowerCase();
    const city = document.getElementById("cityFilter").value;
    const age = document.getElementById("ageFilter").value;
    const maxPriceVal = document.getElementById("priceFilter").value;
    const maxPrice = maxPriceVal === "all" ? null : parseInt(maxPriceVal, 10);
    const minRating = parseFloat(document.getElementById("ratingFilter").value) || 0;
    const sortBy = document.getElementById("sortFilter").value;

    filteredDaycares = allDaycares.filter((dc) => {
        if (city !== "all" && dc.city !== city) return false;
        if (age !== "all" && !(dc.age_groups || []).includes(age)) return false;
        if (pillState.tenADay && !dc.is_ten_a_day) return false;
        if (pillState.openOnly && !dc.open_for_registration) return false;
        if (pillState.ccfriOnly && !dc.is_ccfri) return false;
        if (pillState.websiteOnly && !dc.website) return false;
        if (pillState.curatedOnly && !dc.curated) return false;
        if (maxPrice !== null && (dc.monthly_cost_min || 99999) > maxPrice) return false;
        if (minRating > 0 && (dc.rating_10 || 0) < minRating) return false;
        if (q) {
            const hay = `${dc.name} ${dc.address} ${dc.city} ${dc.postal_code} ${dc.community || ""} ${dc.phone || ""} ${dc.email || ""} ${dc.website || ""} ${dc.operator || ""}`.toLowerCase();
            if (!hay.includes(q)) return false;
        }
        return true;
    });

    filteredDaycares.sort((a, b) => {
        if (sortBy === "price_asc") {
            return (a.monthly_cost_min - b.monthly_cost_min) || (b.rating_10 - a.rating_10);
        }
        if (sortBy === "ten_a_day") {
            return (Number(b.is_ten_a_day) - Number(a.is_ten_a_day)) || (b.rating_10 - a.rating_10);
        }
        if (sortBy === "open_first") {
            return (Number(b.open_for_registration) - Number(a.open_for_registration)) || (b.rating_10 - a.rating_10);
        }
        if (sortBy === "name_asc") {
            return a.name.localeCompare(b.name);
        }
        // rating_desc default
        return (
            (b.rating_10 - a.rating_10) ||
            (Number(b.curated) - Number(a.curated)) ||
            (Number(b.is_ten_a_day) - Number(a.is_ten_a_day)) ||
            a.name.localeCompare(b.name)
        );
    });

    renderResults();
}

// ============================================
// Rendering Cards, Pagination & Map
// ============================================

function renderResults() {
    const total = filteredDaycares.length;
    const tenCount = filteredDaycares.filter((d) => d.is_ten_a_day).length;
    const openCount = filteredDaycares.filter((d) => d.open_for_registration).length;

    document.getElementById("resultsHeading").textContent =
        currentLang === "zh"
            ? `大温哥华托儿所 (${total.toLocaleString()})`
            : `Greater Vancouver Daycares (${total.toLocaleString()})`;

    document.getElementById("resultsMeta").textContent =
        currentLang === "zh"
            ? `当前筛选：共 ${total.toLocaleString()} 家 • ${tenCount} 家$10/天 • ${openCount} 家开放报名`
            : `Showing ${Math.min(visibleLimit, total).toLocaleString()} of ${total.toLocaleString()} matching centres • ${tenCount} $10/day • ${openCount} open for registration`;

    if (currentView === "map") {
        renderMap();
    }

    const grid = document.getElementById("daycareGrid");
    if (total === 0) {
        grid.innerHTML = `
            <div class="loading-state">
                <p>${t("noMatches")}</p>
                <button onclick="resetFilters()" class="cta-secondary" style="margin-top:16px">${t("resetFilters")}</button>
            </div>
        `;
        document.getElementById("paginationBar").style.display = "none";
        return;
    }

    const slice = filteredDaycares.slice(0, visibleLimit);
    grid.innerHTML = slice.map(renderCardHtml).join("");

    const pagBar = document.getElementById("paginationBar");
    if (visibleLimit < total) {
        pagBar.style.display = "flex";
        document.getElementById("loadMoreBtn").textContent =
            `${t("loadMore")} (${(total - visibleLimit).toLocaleString()} remaining)`;
    } else {
        pagBar.style.display = "none";
    }
}

function renderCardHtml(dc) {
    const isSelected = selectedForComparison.includes(dc.id);
    const highRating = dc.rating_10 >= 8.0 ? "high" : "";
    const sourceText =
        dc.rating_source === "parent_reviews"
            ? `${t("parentReviewSource")} (${dc.review_count})`
            : t("bcScoreSource");

    const topBadges = [];
    if (dc.is_ten_a_day) topBadges.push(`<span class="pill-tag ten-day">${t("tenADayBadge")}</span>`);
    if (dc.open_for_registration) topBadges.push(`<span class="pill-tag open-reg">🟢 ${t("openRegBadge")}</span>`);
    if (dc.curated) topBadges.push(`<span class="pill-tag curated">${t("curatedBadge")}</span>`);
    if (!dc.is_ten_a_day && dc.is_ccfri) topBadges.push(`<span class="pill-tag ccfri">CCFRI</span>`);

    const ageTags = (dc.age_groups || []).slice(0, 3).map((a) => `<span class="tag age">${ageLabel(a)}</span>`).join("");

    const highlights = [];
    if (dc.ece_certified) highlights.push("ECE Certified");
    if (dc.elf_program) highlights.push("BC Early Learning");
    if (dc.meals && dc.meals !== "Not offered") highlights.push(`Meals: ${dc.meals}`);
    if (dc.special_needs) highlights.push("Special Needs");
    if (dc.languages && dc.languages.length) highlights.push(`Languages: ${dc.languages.join(", ")}`);
    if (dc.ten_a_day_spaces) highlights.push(`$10/Day Spaces: ${dc.ten_a_day_spaces}`);

    const contactRows = [];
    if (dc.phone) {
        contactRows.push(`<div class="contact-row">📞 <a href="tel:${escapeHtml(dc.phone)}">${escapeHtml(dc.phone)}</a></div>`);
    }
    if (dc.email) {
        contactRows.push(`<div class="contact-row">✉️ <a href="mailto:${escapeHtml(dc.email)}" title="${escapeHtml(dc.email)}">${escapeHtml(dc.email)}</a></div>`);
    }
    if (dc.website) {
        const displayHost = dc.website.replace(/^https?:\/\/(www\.)?/i, "").replace(/\/$/, "");
        contactRows.push(`<div class="contact-row">🌐 <a href="${escapeHtml(dc.website)}" target="_blank" rel="noopener" title="${escapeHtml(dc.website)}">${escapeHtml(displayHost)}</a></div>`);
    }

    const applyTarget = dc.apply_url && dc.apply_url.startsWith("mailto:") ? "" : ' target="_blank" rel="noopener"';
    const applyBtnHtml = dc.apply_url
        ? `<a class="card-btn apply" href="${escapeHtml(dc.apply_url)}"${applyTarget} title="${escapeHtml(dc.apply_label || "Apply")}">📝 ${t("applyShort")}</a>`
        : "";

    return `
        <div class="daycare-card ${dc.is_ten_a_day ? "is-ten-a-day" : ""}">
            <div>
                <div class="card-header">
                    <div class="card-badges-top">${topBadges.join("")}</div>
                    <div class="rating-box">
                        <span class="rating-score ${highRating}">${dc.rating_10.toFixed(1)} / 10</span>
                        <span class="rating-source-label">${escapeHtml(sourceText)}</span>
                    </div>
                </div>
                <h3 class="card-title">${escapeHtml(dc.name)}</h3>
                <p class="card-address">📍 ${escapeHtml(dc.address)}</p>
                <div class="card-tags">
                    <span class="tag city">${escapeHtml(dc.city)}</span>
                    <span class="tag cost">${escapeHtml(dc.monthly_cost_display)}</span>
                    ${ageTags}
                </div>
                <p class="card-features-line">${escapeHtml(highlights.slice(0, 3).join(" • ") || dc.service_type)}</p>
                ${contactRows.length ? `<div class="card-contacts">${contactRows.join("")}</div>` : ""}
            </div>
            <div class="card-actions">
                <button class="card-btn primary" onclick="openModal('${escapeHtml(dc.id)}')">${t("viewDetails")}</button>
                ${applyBtnHtml}
                <button class="card-btn secondary ${isSelected ? "active" : ""}" onclick="toggleCompare('${escapeHtml(dc.id)}')">
                    ${isSelected ? t("added") : t("compare")}
                </button>
            </div>
        </div>
    `;
}

function loadMore() {
    visibleLimit += PAGE_SIZE;
    renderResults();
}

function setView(view) {
    currentView = view;
    document.querySelectorAll(".view-btn").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.view === view);
    });

    const grid = document.getElementById("daycareGrid");
    const mapWrap = document.getElementById("mapContainer");

    if (view === "map") {
        mapWrap.style.display = "block";
        grid.classList.remove("list-view");
        renderMap();
    } else {
        mapWrap.style.display = "none";
        grid.classList.toggle("list-view", view === "list");
    }
}

function renderMap() {
    if (typeof L === "undefined") return;
    if (!leafletMap) {
        leafletMap = L.map("leafletMap").setView([49.2488, -122.9805], 11);
        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            attribution: "&copy; OpenStreetMap contributors",
            maxZoom: 18,
        }).addTo(leafletMap);
        markerCluster = L.markerClusterGroup({ chunkedLoading: true });
        leafletMap.addLayer(markerCluster);
    }

    markerCluster.clearLayers();
    const markers = [];
    filteredDaycares.forEach((dc) => {
        if (typeof dc.lat !== "number" || typeof dc.lng !== "number") return;
        const color = dc.is_ten_a_day ? "#f59e0b" : dc.open_for_registration ? "#10b981" : "#6366f1";
        const marker = L.circleMarker([dc.lat, dc.lng], {
            radius: dc.is_ten_a_day ? 8 : 6,
            fillColor: color,
            color: "#ffffff",
            weight: 1.5,
            fillOpacity: 0.92,
        });
        marker.bindPopup(`
            <div style="min-width:210px;font-family:Inter,sans-serif">
                <strong>${escapeHtml(dc.name)}</strong><br/>
                <span style="color:#475569;font-size:12px">${escapeHtml(dc.address)}${dc.coords_approximate ? " <em>(city-level pin)</em>" : ""}</span><br/>
                <div style="margin:6px 0;font-size:12px">
                    <b>${dc.rating_10.toFixed(1)}/10</b> • ${escapeHtml(dc.monthly_cost_display)}
                    ${dc.is_ten_a_day ? "<br/><b style='color:#d97706'>✨ Official $10 a Day Site</b>" : ""}
                    ${dc.open_for_registration ? "<br/><b style='color:#059669'>🟢 Open for Registration</b>" : ""}
                </div>
                <button onclick="openModal('${escapeHtml(dc.id)}')" style="padding:5px 10px;background:#6366f1;color:#fff;border:none;border-radius:6px;cursor:pointer;font-size:12px">
                    ${t("viewDetails")}
                </button>
            </div>
        `);
        markers.push(marker);
    });
    markerCluster.addLayers(markers);
    setTimeout(() => leafletMap.invalidateSize(), 120);
}

// ============================================
// Comparison
// ============================================

function toggleCompare(id) {
    const idx = selectedForComparison.indexOf(id);
    if (idx > -1) {
        selectedForComparison.splice(idx, 1);
    } else {
        if (selectedForComparison.length >= 3) {
            alert(t("maxCompare"));
            return;
        }
        selectedForComparison.push(id);
    }
    updateCompareSelection();
    renderResults();
}

function updateCompareSelection() {
    const container = document.getElementById("selectedComparison");
    const btn = document.getElementById("compareBtn");
    document.getElementById("compareCount").textContent = selectedForComparison.length;
    btn.disabled = selectedForComparison.length < 2;

    if (selectedForComparison.length === 0) {
        container.innerHTML = `<p class="empty-state">${t("compareEmpty")}</p>`;
        document.getElementById("comparisonResult").style.display = "none";
        return;
    }

    container.innerHTML = selectedForComparison
        .map((id) => {
            const dc = allDaycares.find((d) => d.id === id);
            if (!dc) return "";
            return `
                <div class="selected-chip">
                    <span>${escapeHtml(dc.name)}</span>
                    <button onclick="toggleCompare('${escapeHtml(dc.id)}')">&times;</button>
                </div>
            `;
        })
        .join("");
}

function showComparison() {
    const items = selectedForComparison.map((id) => allDaycares.find((d) => d.id === id)).filter(Boolean);
    if (items.length < 2) return;

    const rows = [
        ["City", (d) => escapeHtml(d.city)],
        ["Rating (Max 10)", (d) => `<strong>${d.rating_10.toFixed(1)} / 10</strong> (${d.rating_source === "parent_reviews" ? "Parent Reviews" : "BC Quality Score"})`],
        ["$10 a Day Site", (d) => (d.is_ten_a_day ? "✨ Yes ($200/mo cap)" : "No")],
        ["Monthly Price", (d) => escapeHtml(d.monthly_cost_display)],
        ["Open for Registration", (d) => (d.open_for_registration ? `🟢 Yes (${(d.open_age_groups || []).map(ageLabel).join(", ")})` : "Contact facility")],
        ["Age Groups", (d) => escapeHtml((d.age_groups || []).map(ageLabel).join(", ") || "—")],
        ["CCFRI Approved", (d) => (d.is_ccfri ? "Yes" : "No")],
        ["Meals", (d) => escapeHtml(d.meals || "—")],
        ["ECE Certified", (d) => (d.ece_certified ? "Yes" : "—")],
        ["Languages", (d) => escapeHtml((d.languages || []).join(", ") || "English")],
        ["Phone", (d) => (d.phone ? `<a href="tel:${escapeHtml(d.phone)}" style="color:#a5b4fc">${escapeHtml(d.phone)}</a>` : "—")],
        ["Email", (d) => (d.email ? `<a href="mailto:${escapeHtml(d.email)}" style="color:#a5b4fc">${escapeHtml(d.email)}</a>` : "—")],
        ["Official Website", (d) => (d.website ? `<a href="${escapeHtml(d.website)}" target="_blank" rel="noopener" style="color:#a5b4fc">${escapeHtml(d.website.replace(/^https?:\/\/(www\.)?/i, ""))}</a>` : "—")],
        ["Application Link", (d) => (d.apply_url ? `<a href="${escapeHtml(d.apply_url)}" ${d.apply_url.startsWith("mailto:") ? "" : 'target="_blank" rel="noopener"'} style="color:#6ee7b7;font-weight:600">📝 ${escapeHtml(d.apply_label || "Apply")}</a>` : "—")],
    ];

    const tableHtml = `
        <table class="comparison-table">
            <thead>
                <tr>
                    <th>Criteria</th>
                    ${items.map((d) => `<th>${escapeHtml(d.name)}</th>`).join("")}
                </tr>
            </thead>
            <tbody>
                ${rows
                    .map(
                        ([label, fn]) => `
                    <tr>
                        <td><strong>${label}</strong></td>
                        ${items.map((d) => `<td>${fn(d)}</td>`).join("")}
                    </tr>
                `
                    )
                    .join("")}
            </tbody>
        </table>
    `;

    const el = document.getElementById("comparisonResult");
    el.innerHTML = tableHtml;
    el.style.display = "block";
    el.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

// ============================================
// Detail Modal
// ============================================

function openModal(id) {
    const dc = allDaycares.find((d) => d.id === id);
    if (!dc) return;

    const mapsQuery = encodeURIComponent(`${dc.name}, ${dc.address}`);
    const mapsUrl = `https://www.google.com/maps/search/?api=1&query=${mapsQuery}`;

    const breakdownChips = Object.entries(dc.score_breakdown || {})
        .map(([k, v]) => `<span class="score-chip">${escapeHtml(k)}: <strong>+${v}</strong></span>`)
        .join("");

    const openAgesText = dc.open_for_registration
        ? (dc.open_age_groups || []).map(ageLabel).join(", ")
        : "Not currently listed — contact facility";

    let curatedSection = "";
    if (dc.curated && dc.pros) {
        curatedSection = `
            <div class="modal-section">
                <h4>Parent Review Highlights (${dc.review_count} reviews • ${escapeHtml(dc.curriculum || "")})</h4>
                <p style="color:var(--text-secondary);font-size:0.9rem;margin-bottom:10px">${escapeHtml(dc.why_ranked || "")}</p>
                <ul class="modal-list">
                    ${dc.pros.slice(0, 5).map((p) => `<li>✅ ${escapeHtml(p)}</li>`).join("")}
                    ${(dc.cons || []).slice(0, 3).map((c) => `<li>⚠️ ${escapeHtml(c)}</li>`).join("")}
                </ul>
            </div>
        `;
    }

    document.getElementById("modalBody").innerHTML = `
        <div class="card-badges-top" style="margin-bottom:12px">
            ${dc.is_ten_a_day ? `<span class="pill-tag ten-day">${t("tenADayBadge")}</span>` : ""}
            ${dc.open_for_registration ? `<span class="pill-tag open-reg">🟢 ${t("openRegBadge")}</span>` : ""}
            ${dc.curated ? `<span class="pill-tag curated">${t("curatedBadge")}</span>` : ""}
            ${dc.is_ccfri ? `<span class="pill-tag ccfri">CCFRI Approved</span>` : ""}
        </div>
        <h2 style="font-size:1.5rem;margin-bottom:6px">${escapeHtml(dc.name)}</h2>
        <p style="color:var(--text-secondary);margin-bottom:16px">📍 ${escapeHtml(dc.address)}</p>

        <div class="modal-grid">
            <div class="modal-kv">
                <span>Rating (Max 10)</span>
                <strong>${dc.rating_10.toFixed(1)} / 10 (${dc.rating_source === "parent_reviews" ? `${dc.review_count} Parent Reviews` : "BC Official Quality Score"})</strong>
            </div>
            <div class="modal-kv">
                <span>Monthly Cost</span>
                <strong>${escapeHtml(dc.monthly_cost_display)}</strong>
            </div>
            <div class="modal-kv">
                <span>Service Type</span>
                <strong>${escapeHtml(dc.service_type)}${dc.operator ? ` • ${escapeHtml(dc.operator)}` : dc.org_type ? ` • ${escapeHtml(dc.org_type)}` : ""}</strong>
            </div>
            ${dc.hours ? `<div class="modal-kv"><span>Operating Hours</span><strong>${escapeHtml(dc.hours)}</strong></div>` : ""}
        </div>

        <div class="modal-section">
            <h4>Contact &amp; Application</h4>
            <div class="modal-grid">
                <div class="modal-kv">
                    <span>Phone</span>
                    <strong>${dc.phone ? `<a href="tel:${escapeHtml(dc.phone)}" style="color:#a5b4fc">${escapeHtml(dc.phone)}</a>` : "Not listed"}</strong>
                </div>
                <div class="modal-kv">
                    <span>Email</span>
                    <strong>${dc.email ? `<a href="mailto:${escapeHtml(dc.email)}" style="color:#a5b4fc;word-break:break-all">${escapeHtml(dc.email)}</a>` : "Not listed"}</strong>
                </div>
                <div class="modal-kv">
                    <span>Official Website</span>
                    <strong>${
                        dc.website
                            ? `<a href="${escapeHtml(dc.website)}" target="_blank" rel="noopener" style="color:#a5b4fc;word-break:break-all">${escapeHtml(dc.website.replace(/^https?:\/\/(www\.)?/i, ""))}</a>`
                            : "Not listed"
                    }</strong>
                </div>
                <div class="modal-kv">
                    <span>Application / Waitlist</span>
                    <strong>${
                        dc.apply_url
                            ? `<a href="${escapeHtml(dc.apply_url)}" ${dc.apply_url.startsWith("mailto:") ? "" : 'target="_blank" rel="noopener"'} style="color:#6ee7b7">${escapeHtml(dc.apply_label || "Apply")}</a>`
                            : "Contact facility"
                    }</strong>
                </div>
            </div>
        </div>

        <div class="modal-section">
            <h4>Registration &amp; Ages Served</h4>
            <div class="modal-grid">
                <div class="modal-kv">
                    <span>Ages Served</span>
                    <strong>${escapeHtml((dc.age_groups || []).map(ageLabel).join(", ") || "Contact facility")}</strong>
                </div>
                <div class="modal-kv">
                    <span>Open Spots Reported</span>
                    <strong>${escapeHtml(openAgesText)}</strong>
                </div>
                ${
                    dc.vacancy_last_update
                        ? `<div class="modal-kv"><span>BC Vacancy Last Updated</span><strong>${escapeHtml(dc.vacancy_last_update)}</strong></div>`
                        : ""
                }
                ${
                    dc.ten_a_day_spaces
                        ? `<div class="modal-kv"><span>Official $10 a Day Spaces</span><strong>${escapeHtml(dc.ten_a_day_spaces)}</strong></div>`
                        : ""
                }
            </div>
        </div>

        <div class="modal-section">
            <h4>Program Features</h4>
            <div class="card-tags" style="margin-bottom:0">
                ${dc.ece_certified ? `<span class="tag">ECE Certified</span>` : ""}
                ${dc.elf_program ? `<span class="tag">BC Early Learning Framework</span>` : ""}
                ${dc.meals ? `<span class="tag">Meals: ${escapeHtml(dc.meals)}</span>` : ""}
                ${dc.pickup ? `<span class="tag">Pickup: ${escapeHtml(dc.pickup)}</span>` : ""}
                ${dc.special_needs ? `<span class="tag">Special Needs Accommodated</span>` : ""}
                ${dc.extended_hours ? `<span class="tag">Extended / Weekend Hours</span>` : ""}
                ${(dc.languages || []).map((l) => `<span class="tag">Language: ${escapeHtml(l)}</span>`).join("")}
            </div>
        </div>

        <div class="modal-section">
            <h4>Score Breakdown (Max 10.0)</h4>
            <div class="score-breakdown-list">${breakdownChips}</div>
        </div>

        ${curatedSection}

        <div class="modal-links">
            ${
                dc.apply_url
                    ? `<a class="modal-link-btn apply-cta" href="${escapeHtml(dc.apply_url)}" ${dc.apply_url.startsWith("mailto:") ? "" : 'target="_blank" rel="noopener"'}>📝 ${escapeHtml(dc.apply_label || "Apply / Join Waitlist")}</a>`
                    : ""
            }
            ${dc.website ? `<a class="modal-link-btn" href="${escapeHtml(dc.website)}" target="_blank" rel="noopener">🌐 Official Website</a>` : ""}
            <a class="modal-link-btn secondary" href="${mapsUrl}" target="_blank" rel="noopener">🗺️ Google Maps</a>
            ${dc.inspection_url ? `<a class="modal-link-btn secondary" href="${escapeHtml(dc.inspection_url)}" target="_blank" rel="noopener">🛡️ Health Inspections</a>` : ""}
        </div>
    `;

    document.getElementById("daycareModal").classList.add("open");
}

function closeModal() {
    document.getElementById("daycareModal").classList.remove("open");
}

window.addEventListener("click", (e) => {
    const modal = document.getElementById("daycareModal");
    if (e.target === modal) closeModal();
});

window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeModal();
});
