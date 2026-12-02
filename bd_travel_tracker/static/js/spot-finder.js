(function () {
    "use strict";

    const root = document.getElementById("spot-finder");
    if (!root) {
        return;
    }

    const bn = root.dataset.lang === "bn";
    const districtSelect = document.getElementById("finderDistrict");
    const searchInput = document.getElementById("finderSearch");
    const resultsBox = document.getElementById("finderResults");
    const detailBox = document.getElementById("finderDetail");
    const plannerForm = document.getElementById("plannerForm");

    const BN_DIGITS = "০১২৩৪৫৬৭৮৯";
    const STYLE_LABELS = {
        budget: ["Budget", "সাশ্রয়ী"],
        standard: ["Standard", "মাঝারি"],
        comfort: ["Comfort", "আরামদায়ক"],
    };

    function t(en, bnText) {
        return bn ? bnText : en;
    }

    function num(value) {
        const text = Number(value || 0).toLocaleString("en-IN");
        return bn ? text.replace(/[0-9]/g, (d) => BN_DIGITS[d]) : text;
    }

    function money(value) {
        return value == null ? "—" : "Tk " + num(value);
    }

    function formatDate(iso) {
        if (!iso) {
            return "—";
        }
        const date = new Date(iso + "T00:00:00");
        return date.toLocaleDateString(bn ? "bn-BD" : "en-GB", {day: "numeric", month: "short", year: "numeric"});
    }

    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) {
            node.className = className;
        }
        if (text != null) {
            node.textContent = text;
        }
        return node;
    }

    function icon(name) {
        return el("i", "bi " + name);
    }

    function plannerSettings() {
        const params = new URLSearchParams();
        if (!plannerForm) {
            return params;
        }
        const from = plannerForm.querySelector("#plannerFrom");
        const days = plannerForm.querySelector("#plannerDays");
        const travelers = plannerForm.querySelector("#plannerTravelers");
        const style = plannerForm.querySelector("input[name=style]:checked");
        if (from) params.set("from", from.value);
        if (days) params.set("days", days.value);
        if (travelers) params.set("travelers", travelers.value);
        if (style) params.set("style", style.value);
        return params;
    }

    // ---- Search -----------------------------------------------------------

    let searchTimer = null;
    let searchController = null;
    let activeSpotId = null;

    function showMessage(box, text) {
        box.replaceChildren(el("p", "text-muted small mb-0 p-2", text));
    }

    function renderResults(results) {
        if (!results.length) {
            showMessage(resultsBox, t("No spot found. Try another name.", "কোনো স্পট পাওয়া যায়নি। অন্য নাম লিখে দেখুন।"));
            return;
        }
        const fragment = document.createDocumentFragment();
        for (const spot of results) {
            const button = el("button", "spot-finder-item");
            button.type = "button";
            button.setAttribute("role", "option");
            button.dataset.spotId = spot.id;
            if (String(spot.id) === activeSpotId) {
                button.classList.add("active");
                button.setAttribute("aria-selected", "true");
            }
            const text = el("span", "spot-finder-item-text");
            text.append(el("strong", null, spot.name));
            const place = [spot.upazila, bn ? spot.district_bn : spot.district_en].filter(Boolean).join(", ");
            text.append(el("small", null, place));
            button.append(text);
            if (spot.visits) {
                const badge = el("span", "spot-finder-visits");
                badge.append(icon("bi-person-walking"), document.createTextNode(" " + num(spot.visits)));
                badge.title = t("Trips logged", "লগ করা ট্রিপ");
                button.append(badge);
            }
            fragment.append(button);
        }
        resultsBox.replaceChildren(fragment);
    }

    async function runSearch() {
        const term = searchInput.value.trim();
        const district = districtSelect.value;
        if (term.length < 2 && !district) {
            showMessage(resultsBox, t("Choose a district or type at least 2 letters.", "একটি জেলা বাছুন বা অন্তত ২টি অক্ষর লিখুন।"));
            return;
        }
        if (searchController) {
            searchController.abort();
        }
        searchController = new AbortController();
        const params = new URLSearchParams();
        if (term) params.set("q", term);
        if (district) params.set("district", district);
        resultsBox.setAttribute("aria-busy", "true");
        try {
            const response = await fetch(root.dataset.searchUrl + "?" + params.toString(), {signal: searchController.signal});
            const payload = await response.json();
            renderResults(payload.results || []);
        } catch (error) {
            if (error.name !== "AbortError") {
                showMessage(resultsBox, t("Could not load spots. Please try again.", "স্পট লোড হয়নি। আবার চেষ্টা করুন।"));
            }
        } finally {
            resultsBox.removeAttribute("aria-busy");
        }
    }

    function scheduleSearch() {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(runSearch, 250);
    }

    // ---- Detail -----------------------------------------------------------

    function statTile(label, value, primary) {
        const tile = el("div", "summary-tile" + (primary ? " is-primary" : ""));
        tile.append(el("span", null, label), el("strong", null, value));
        return tile;
    }

    function budgetRow(iconName, label, amount) {
        const row = el("li");
        const labelNode = el("span", "label");
        labelNode.append(icon(iconName), document.createTextNode(label));
        row.append(labelNode, el("span", "amount", money(amount)));
        return row;
    }

    function renderDetail(data) {
        const spot = data.spot;
        const stats = data.stats;
        const settings = data.settings;
        const wrap = document.createDocumentFragment();

        const head = el("div", "spot-finder-head");
        const title = el("div");
        title.append(el("h3", "h5 mb-1", spot.name));
        const place = [spot.upazila, bn ? spot.district_bn : spot.district_en].filter(Boolean).join(", ");
        const meta = el("p", "small text-muted mb-0");
        meta.append(icon("bi-geo-alt me-1"), document.createTextNode(place + (spot.category ? " · " + spot.category : "")));
        title.append(meta);
        head.append(title);
        if (spot.guide_url) {
            const guideLink = el("a", "btn btn-sm btn-outline-secondary", t("District guide", "জেলা গাইড"));
            guideLink.href = spot.guide_url;
            head.append(guideLink);
        }
        wrap.append(head);

        if (data.estimate) {
            const style = STYLE_LABELS[settings.style] || STYLE_LABELS.standard;
            const tiles = el("div", "summary-strip");
            tiles.append(
                statTile(t("Plan cost per person", "জনপ্রতি প্ল্যান খরচ"), money(data.estimate.per_person), true),
                statTile(t("Group total", "দলের মোট"), money(data.estimate.group_total)),
                statTile(t("Real average", "আসল গড় খরচ"), money(stats.avg_cost))
            );
            wrap.append(tiles);
            wrap.append(
                el(
                    "p",
                    "small text-muted mb-2",
                    t(
                        `From ${settings.from_en} · ${settings.days} day(s) · ${settings.travelers} people · ${style[0]}. Change these in the planner form above.`,
                        `${settings.from_bn} থেকে · ${num(settings.days)} দিন · ${num(settings.travelers)} জন · ${style[1]}। ওপরের ফর্মে বদলাতে পারবেন।`
                    )
                )
            );
            const rows = el("ul", "budget-rows mb-3");
            rows.append(
                budgetRow("bi-bus-front", t("Transport", "যাতায়াত"), data.estimate.transport),
                budgetRow("bi-building", t("Hotel", "হোটেল"), data.estimate.hotel),
                budgetRow("bi-cup-hot", t("Food", "খাবার"), data.estimate.food),
                budgetRow("bi-ticket-perforated", t("Local transport and tickets", "স্থানীয় যাতায়াত ও টিকিট"), data.estimate.local)
            );
            wrap.append(rows);
        }

        const visitHead = el("h4", "h6 mt-3 mb-2");
        visitHead.append(icon("bi-clock-history me-1"), document.createTextNode(t("Latest visits", "সাম্প্রতিক ভ্রমণ")));
        wrap.append(visitHead);

        const summary = el("p", "small mb-2");
        if (stats.visits) {
            summary.textContent = t(
                `${num(stats.visits)} trip(s) by ${num(stats.visitors)} traveler(s). Last visit: ${formatDate(stats.last_visit)}.`,
                `${num(stats.visitors)} জন ভ্রমণকারীর ${num(stats.visits)}টি ট্রিপ। শেষ ভ্রমণ: ${formatDate(stats.last_visit)}।`
            );
        } else {
            summary.textContent = t(
                "Nobody has logged a trip here yet. Be the first after your visit!",
                "এখানে এখনো কেউ ট্রিপ লগ করেনি। ঘুরে এসে আপনিই প্রথম হোন!"
            );
        }
        wrap.append(summary);

        if (data.recent.length) {
            const list = el("ul", "spot-finder-history");
            for (const visit of data.recent) {
                const item = el("li");
                const who = el("div", "spot-finder-history-who");
                who.append(el("strong", null, visit.visitor || t("A traveler", "একজন ভ্রমণকারী")));
                who.append(el("small", "text-muted", formatDate(visit.date) + " · " + num(visit.days) + " " + t("day(s)", "দিন")));
                const extra = [];
                if (visit.hotel) extra.push(t("Stay: ", "থাকা: ") + visit.hotel);
                if (visit.agency) extra.push(t("With ", "এজেন্সি: ") + visit.agency);
                if (extra.length) {
                    who.append(el("small", "text-muted d-block", extra.join(" · ")));
                }
                item.append(who, el("span", "spot-finder-history-cost", money(visit.cost)));
                list.append(item);
            }
            wrap.append(list);

            if (stats.avg_transport != null) {
                wrap.append(
                    el(
                        "p",
                        "small text-muted mt-2 mb-0",
                        t(
                            `Average spend: transport ${money(stats.avg_transport)}, hotel ${money(stats.avg_hotel)}, food ${money(stats.avg_food)}, tickets ${money(stats.avg_ticket)}.`,
                            `গড় খরচ: যাতায়াত ${money(stats.avg_transport)}, হোটেল ${money(stats.avg_hotel)}, খাবার ${money(stats.avg_food)}, টিকিট ${money(stats.avg_ticket)}।`
                        )
                    )
                );
            }
        }

        const actions = el("div", "d-flex flex-wrap gap-2 mt-3");
        const planLink = el("a", "btn btn-primary btn-sm");
        planLink.href = data.plan_url;
        planLink.append(icon("bi-magic me-1"), document.createTextNode(t("Full day-by-day plan", "পুরো দিনভিত্তিক প্ল্যান")));
        actions.append(planLink);
        wrap.append(actions);

        detailBox.replaceChildren(wrap);
    }

    let detailController = null;

    async function loadDetail(spotId) {
        activeSpotId = String(spotId);
        resultsBox.querySelectorAll(".spot-finder-item").forEach((item) => {
            const on = item.dataset.spotId === activeSpotId;
            item.classList.toggle("active", on);
            item.setAttribute("aria-selected", String(on));
        });
        if (detailController) {
            detailController.abort();
        }
        detailController = new AbortController();
        detailBox.setAttribute("aria-busy", "true");
        detailBox.classList.add("is-loading");
        try {
            const url = root.dataset.detailUrl.replace(/0\/$/, spotId + "/") + "?" + plannerSettings().toString();
            const response = await fetch(url, {signal: detailController.signal});
            if (!response.ok) {
                throw new Error("bad status");
            }
            const data = await response.json();
            renderDetail(data);
            if (!searchInput.value.trim() && !districtSelect.value) {
                searchInput.value = data.spot.name;
                runSearch();
            }
        } catch (error) {
            if (error.name !== "AbortError") {
                showMessage(detailBox, t("Could not load this spot. Please try again.", "স্পটটি লোড হয়নি। আবার চেষ্টা করুন।"));
            }
        } finally {
            detailBox.removeAttribute("aria-busy");
            detailBox.classList.remove("is-loading");
        }
    }

    resultsBox.addEventListener("click", (event) => {
        const button = event.target.closest(".spot-finder-item");
        if (button) {
            loadDetail(button.dataset.spotId);
        }
    });
    searchInput.addEventListener("input", scheduleSearch);
    districtSelect.addEventListener("change", runSearch);

    // Keep the estimate in step with the planner form.
    if (plannerForm) {
        plannerForm.addEventListener("change", (event) => {
            if (activeSpotId && !event.target.closest("#districtPicker")) {
                loadDetail(activeSpotId);
            }
        });
    }

    // Deep link: /trip-planner/?spot=123#spot-finder
    const initialSpot = new URLSearchParams(window.location.search).get("spot");
    if (initialSpot && /^\d+$/.test(initialSpot)) {
        loadDetail(initialSpot);
    }
})();
