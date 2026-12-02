(function () {
    "use strict";

    const form = document.getElementById("trip-form");
    if (!form) {
        return;
    }

    const bn = form.dataset.lang === "bn";
    const BN_DIGITS = "০১২৩৪৫৬৭৮৯";
    const t = (en, bnText) => (bn ? bnText : en);
    const num = (value) => {
        const text = Math.round(Number(value || 0)).toLocaleString("en-IN");
        return bn ? text.replace(/[0-9]/g, (d) => BN_DIGITS[d]) : text;
    };
    const money = (value) => (value == null ? "—" : "Tk " + num(value));

    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text != null) node.textContent = text;
        return node;
    }

    function formatDate(iso) {
        if (!iso) return "—";
        return new Date(iso + "T00:00:00").toLocaleDateString(bn ? "bn-BD" : "en-GB", {
            day: "numeric",
            month: "short",
            year: "numeric",
        });
    }

    // ---- Step 1: one search box for the spot ------------------------------

    const hidden = {
        division: document.getElementById("id_division"),
        district: document.getElementById("id_district"),
        upazila: document.getElementById("id_upazila"),
        spot: document.getElementById("id_spot"),
    };
    const picker = form.querySelector("[data-spot-picker]");
    const chosen = form.querySelector("[data-spot-chosen]");
    const chosenName = form.querySelector("[data-chosen-name]");
    const chosenPlace = form.querySelector("[data-chosen-place]");
    const insight = form.querySelector("[data-spot-insight]");
    const districtSelect = document.getElementById("tripSpotDistrict");
    const searchInput = document.getElementById("tripSpotSearch");
    const resultsBox = document.getElementById("tripSpotResults");
    let lastResults = [];
    let searchTimer = null;
    let searchController = null;

    function message(text) {
        resultsBox.replaceChildren(el("p", "text-muted small mb-0 p-2", text));
    }

    function renderResults(results) {
        lastResults = results;
        if (!results.length) {
            message(t("No spot found. Try another name.", "কোনো স্পট পাওয়া যায়নি। অন্য নাম লিখে দেখুন।"));
            return;
        }
        const fragment = document.createDocumentFragment();
        results.forEach((spot, index) => {
            const button = el("button", "spot-finder-item");
            button.type = "button";
            button.setAttribute("role", "option");
            button.dataset.index = index;
            const text = el("span", "spot-finder-item-text");
            text.append(el("strong", null, spot.name));
            text.append(el("small", null, [spot.upazila, bn ? spot.district_bn : spot.district_en].filter(Boolean).join(", ")));
            button.append(text);
            if (spot.visits) {
                const badge = el("span", "spot-finder-visits", num(spot.visits) + " " + t("trips", "ট্রিপ"));
                button.append(badge);
            }
            fragment.append(button);
        });
        resultsBox.replaceChildren(fragment);
    }

    async function runSearch() {
        const term = searchInput.value.trim();
        const district = districtSelect.value;
        if (term.length < 2 && !district) {
            message(t("Type the spot name or pick a district.", "স্পটের নাম লিখুন বা জেলা বাছুন।"));
            return;
        }
        if (searchController) searchController.abort();
        searchController = new AbortController();
        const params = new URLSearchParams();
        if (term) params.set("q", term);
        if (district) params.set("district", district);
        try {
            const response = await fetch(form.dataset.searchUrl + "?" + params, {signal: searchController.signal});
            renderResults((await response.json()).results || []);
        } catch (error) {
            if (error.name !== "AbortError") {
                message(t("Could not load spots. Please try again.", "স্পট লোড হয়নি। আবার চেষ্টা করুন।"));
            }
        }
    }

    function showChosen(name, place) {
        chosenName.textContent = name;
        chosenPlace.textContent = place;
        chosen.hidden = false;
        picker.hidden = true;
        const error = form.querySelector("[data-location-error]");
        if (error) error.remove();
    }

    function chooseSpot(spot) {
        hidden.division.value = spot.division_id;
        hidden.district.value = spot.district_id;
        hidden.upazila.value = spot.upazila_id;
        hidden.spot.value = spot.id;
        showChosen(spot.name, [spot.upazila, bn ? spot.district_bn : spot.district_en].filter(Boolean).join(", "));
        loadInsight(spot.id);
    }

    resultsBox.addEventListener("click", (event) => {
        const button = event.target.closest(".spot-finder-item");
        if (button) chooseSpot(lastResults[Number(button.dataset.index)]);
    });
    searchInput.addEventListener("input", () => {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(runSearch, 250);
    });
    searchInput.addEventListener("keydown", (event) => {
        // Enter picks the first match instead of submitting the whole form.
        if (event.key === "Enter") {
            event.preventDefault();
            if (lastResults.length) chooseSpot(lastResults[0]);
        }
    });
    districtSelect.addEventListener("change", runSearch);
    form.querySelector("[data-change-spot]").addEventListener("click", () => {
        chosen.hidden = true;
        insight.hidden = true;
        picker.hidden = false;
        searchInput.focus();
    });

    form.addEventListener("submit", (event) => {
        if (!hidden.spot.value) {
            event.preventDefault();
            picker.hidden = false;
            searchInput.focus();
            message(t("Please choose a spot first.", "আগে একটি স্পট বাছুন।"));
        }
    });

    // ---- What others spent here ------------------------------------------

    async function loadInsight(spotId) {
        try {
            const url = form.dataset.detailUrl.replace(/0\/$/, spotId + "/") + "?days=2&travelers=1";
            const response = await fetch(url);
            if (!response.ok) return;
            renderInsight(await response.json());
        } catch (error) {
            insight.hidden = true;
        }
    }

    function renderInsight(data) {
        const stats = data.stats;
        const box = document.createDocumentFragment();
        const title = el("h3", "h6 mb-2");
        title.append(el("i", "bi bi-people me-1"), document.createTextNode(t("What others spent here", "এখানে অন্যরা কত খরচ করেছেন")));
        box.append(title);
        if (!stats.visits) {
            box.append(el("p", "small text-muted mb-0", t(
                "You are the first to log this spot. Your costs will help the next traveler.",
                "এই স্পটে আপনিই প্রথম ট্রিপ লগ করছেন। আপনার খরচ পরের ভ্রমণকারীকে সাহায্য করবে।"
            )));
        } else {
            const strip = el("div", "summary-strip mb-2");
            const tile = (label, value, primary) => {
                const node = el("div", "summary-tile" + (primary ? " is-primary" : ""));
                node.append(el("span", null, label), el("strong", null, value));
                return node;
            };
            strip.append(
                tile(t("Average cost", "গড় খরচ"), money(stats.avg_cost), true),
                tile(t("Trips logged", "লগ করা ট্রিপ"), num(stats.visits)),
                tile(t("Last visit", "শেষ ভ্রমণ"), formatDate(stats.last_visit))
            );
            box.append(strip);
            const latest = data.recent[0];
            if (latest) {
                const line = el("p", "small mb-0");
                line.append(el("i", "bi bi-clock-history me-1"));
                const who = latest.visitor || t("A traveler", "একজন ভ্রমণকারী");
                const stay = latest.hotel ? t(", stayed at ", ", থেকেছেন ") + latest.hotel : "";
                line.append(document.createTextNode(t(
                    `Latest: ${who} on ${formatDate(latest.date)} spent ${money(latest.cost)}${stay}.`,
                    `সর্বশেষ: ${who}, ${formatDate(latest.date)} — খরচ ${money(latest.cost)}${stay}।`
                )));
                box.append(line);
            }
        }
        insight.replaceChildren(box);
        insight.hidden = false;
    }

    if (hidden.spot.value) {
        loadInsight(hidden.spot.value);
    }

    // ---- Step 2: agency name only for agency trips -------------------------

    const agencyGroup = form.querySelector("[data-agency-name-group]");
    const agencyInput = document.getElementById("id_agency_name");
    function syncAgency() {
        const checked = form.querySelector("[data-trip-source-field]:checked");
        const isAgency = checked && checked.value === "agency";
        if (agencyGroup) agencyGroup.hidden = !isAgency;
        if (agencyInput) {
            agencyInput.required = Boolean(isAgency);
            if (!isAgency) agencyInput.value = "";
        }
    }
    form.querySelectorAll("[data-trip-source-field]").forEach((radio) => radio.addEventListener("change", syncAgency));
    syncAgency();

    // ---- Step 3: live total -------------------------------------------------

    const costInputs = ["transport", "hotel", "food", "ticket", "other"]
        .map((name) => document.getElementById(`id_${name}_cost`))
        .filter(Boolean);
    const totalNode = form.querySelector("[data-cost-total]");
    function updateTotal() {
        const total = costInputs.reduce((sum, input) => sum + (parseFloat(input.value) || 0), 0);
        totalNode.textContent = t("Total ", "মোট ") + money(total);
    }
    costInputs.forEach((input) => input.addEventListener("input", updateTotal));
    updateTotal();
})();
