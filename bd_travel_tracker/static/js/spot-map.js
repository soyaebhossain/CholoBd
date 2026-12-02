/* Cholo Bd spot map: district outlines shaded by spot count, spot dots, zoom, search and filters. */
(function () {
    "use strict";

    const root = document.querySelector("[data-spot-map]");
    const configNode = document.getElementById("spot-map-config");
    if (!root || !configNode || !window.CholoMapCore) {
        return;
    }
    const core = window.CholoMapCore;
    const config = JSON.parse(configNode.textContent || "{}");
    const isBangla = root.dataset.lang === "bn";
    const t = function (en, bn) {
        return isBangla ? bn : en;
    };
    const num = function (value) {
        return core.toBanglaDigits(value, isBangla);
    };
    const NS = "http://www.w3.org/2000/svg";
    const PAGE_SIZE = 60;
    // spot tuple: [id, name, slug, lat, lng, visits, mine, group, upazila]
    const ID = 0, NAME = 1, SLUG = 2, LAT = 3, LNG = 4, VISITS = 5, MINE = 6, GROUP = 7, UPAZILA = 8;

    const stage = root.querySelector("[data-map-stage]");
    const tooltip = root.querySelector("[data-map-tooltip]");
    const list = root.querySelector("[data-spot-list]");
    const listTitle = root.querySelector("[data-list-title]");
    const listCount = root.querySelector("[data-list-count]");
    const showMore = root.querySelector("[data-show-more]");
    const emptyState = root.querySelector("[data-empty]");
    const guideLink = root.querySelector("[data-guide-link]");
    const zoomOut = root.querySelector("[data-zoom-out]");
    const searchInput = root.querySelector("[data-spot-search]");
    const onlyMine = root.querySelector("[data-only-mine]");

    let spots = [];
    let shapes = null;
    let map = null;
    let dotLayer = null;
    let fullBox = null;
    let currentBox = null;
    let selectedSlug = "";
    let group = "";
    let query = "";
    let shown = PAGE_SIZE;
    let animation = null;
    const dots = new Map();

    function nameOf(slug) {
        const names = config.names[slug] || [slug, slug];
        return isBangla ? names[1] : names[0];
    }

    function project(lat, lng) {
        const p = shapes.proj;
        return [(lng - p.minLng) * p.kx, (p.maxLat - lat) * p.ky];
    }

    function normalize(text) {
        return String(text || "").toLowerCase().normalize("NFC");
    }

    function matches(spot, ignoreDistrict) {
        if (!ignoreDistrict && selectedSlug && spot[SLUG] !== selectedSlug) {
            return false;
        }
        if (group && spot[GROUP] !== group) {
            return false;
        }
        if (onlyMine && onlyMine.checked && !spot[MINE]) {
            return false;
        }
        if (query) {
            const names = config.names[spot[SLUG]] || [];
            const hay = normalize(spot[NAME] + " " + spot[UPAZILA] + " " + names.join(" "));
            if (hay.indexOf(query) === -1) {
                return false;
            }
        }
        return true;
    }

    function shadeFor(count, max) {
        if (!count) {
            return "#e6ebe8";
        }
        const ratio = Math.sqrt(count / max);
        const stops = ["#d4eedd", "#a8dcbb", "#6cc38f", "#2f9a5c", "#14663a"];
        return stops[Math.min(stops.length - 1, Math.floor(ratio * stops.length))];
    }

    function setViewBox(box, animate) {
        if (animation) {
            cancelAnimationFrame(animation);
            animation = null;
        }
        const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        const from = currentBox || box;
        const apply = function (b) {
            map.svg.setAttribute("viewBox", b.map(function (v) {
                return v.toFixed(1);
            }).join(" "));
            currentBox = b;
            // keep dots readable: constant on-screen size, a bit larger when zoomed in
            const scale = b[2] / fullBox[2];
            const grow = 1 + (1 - Math.min(scale, 1)) * 1.6;
            dotLayer.querySelectorAll("circle").forEach(function (circle) {
                circle.setAttribute("r", (Number(circle.dataset.r) * scale * grow).toFixed(2));
                circle.setAttribute("stroke-width", (0.6 * scale * grow).toFixed(2));
            });
        };
        if (!animate || reduce) {
            apply(box);
            return;
        }
        const start = performance.now();
        const step = function (now) {
            const k = Math.min(1, (now - start) / 450);
            const e = 1 - Math.pow(1 - k, 3);
            apply(from.map(function (v, i) {
                return v + (box[i] - v) * e;
            }));
            if (k < 1) {
                animation = requestAnimationFrame(step);
            }
        };
        animation = requestAnimationFrame(step);
    }

    function boxFor(slug) {
        const bbox = map.paths[slug].getBBox();
        const pad = Math.max(bbox.width, bbox.height) * 0.18 + 6;
        let w = bbox.width + pad * 2;
        let h = bbox.height + pad * 2;
        const ratio = fullBox[2] / fullBox[3];
        if (w / h > ratio) {
            h = w / ratio;
        } else {
            w = h * ratio;
        }
        const cx = bbox.x + bbox.width / 2;
        const cy = bbox.y + bbox.height / 2;
        return [cx - w / 2, cy - h / 2, w, h];
    }

    function selectDistrict(slug) {
        selectedSlug = slug;
        Object.keys(map.paths).forEach(function (key) {
            map.paths[key].classList.toggle("is-active", key === slug);
            map.paths[key].classList.toggle("is-dimmed", Boolean(slug) && key !== slug);
        });
        setViewBox(slug ? boxFor(slug) : fullBox, true);
        zoomOut.hidden = !slug;
        guideLink.hidden = !slug;
        if (slug) {
            guideLink.href = "/districts/" + encodeURIComponent(slug) + "/";
        }
        shown = PAGE_SIZE;
        refresh();
    }

    function refresh() {
        const max = Math.max(1, ...Object.values(countByDistrict(true)));
        const counts = countByDistrict(true);
        Object.keys(map.paths).forEach(function (slug) {
            map.paths[slug].setAttribute("fill", shadeFor(counts[slug] || 0, max));
            map.paths[slug].dataset.count = counts[slug] || 0;
        });
        dots.forEach(function (circle, index) {
            circle.style.display = matches(spots[index], true) ? "" : "none";
        });
        renderList();
    }

    function countByDistrict(ignoreDistrict) {
        const counts = {};
        spots.forEach(function (spot) {
            if (matches(spot, ignoreDistrict)) {
                counts[spot[SLUG]] = (counts[spot[SLUG]] || 0) + 1;
            }
        });
        return counts;
    }

    function spotUrl(spot) {
        return config.loggedIn ? "/destinations/" + spot[ID] + "/" : "/districts/" + encodeURIComponent(spot[SLUG]) + "/";
    }

    function renderList() {
        const rows = spots.filter(function (spot) {
            return matches(spot, false);
        });
        const rank = { nature: 0, water: 0, history: 0, culture: 1, leisure: 2, other: 3, stay: 4 };
        const startsWithDigit = /^[0-9০-৯]/;
        rows.sort(function (a, b) {
            return (
                b[VISITS] - a[VISITS] ||
                rank[a[GROUP]] - rank[b[GROUP]] ||
                startsWithDigit.test(a[NAME]) - startsWithDigit.test(b[NAME]) ||
                a[NAME].localeCompare(b[NAME])
            );
        });
        listTitle.textContent = selectedSlug ? nameOf(selectedSlug) : t("All Bangladesh", "পুরো বাংলাদেশ");
        listCount.textContent = num(rows.length);
        list.innerHTML = "";
        rows.slice(0, shown).forEach(function (spot) {
            const item = document.createElement("li");
            const link = document.createElement("a");
            link.className = "spot-item";
            link.href = spotUrl(spot);
            const dot = document.createElement("span");
            dot.className = "spot-item-dot";
            dot.style.background = config.groups[spot[GROUP]].color;
            const body = document.createElement("span");
            body.className = "spot-item-body";
            const title = document.createElement("strong");
            title.textContent = spot[NAME];
            const meta = document.createElement("small");
            meta.textContent = [spot[UPAZILA], nameOf(spot[SLUG])].filter(Boolean).join(", ") +
                " · " + config.groups[spot[GROUP]][isBangla ? "bn" : "en"];
            body.appendChild(title);
            body.appendChild(meta);
            link.appendChild(dot);
            link.appendChild(body);
            const badges = document.createElement("span");
            badges.className = "spot-item-badges";
            if (spot[MINE]) {
                const mine = document.createElement("span");
                mine.className = "badge text-bg-success";
                mine.textContent = t("Visited", "ঘুরেছি");
                badges.appendChild(mine);
            }
            if (spot[VISITS]) {
                const visits = document.createElement("span");
                visits.className = "badge text-bg-light";
                visits.innerHTML = '<i class="bi bi-people"></i> ';
                visits.appendChild(document.createTextNode(num(spot[VISITS])));
                badges.appendChild(visits);
            }
            link.appendChild(badges);
            const index = spots.indexOf(spot);
            link.addEventListener("mouseenter", function () {
                highlight(index, true);
            });
            link.addEventListener("mouseleave", function () {
                highlight(index, false);
            });
            item.appendChild(link);
            list.appendChild(item);
        });
        showMore.hidden = rows.length <= shown;
        emptyState.hidden = rows.length > 0;
    }

    function highlight(index, on) {
        const circle = dots.get(index);
        if (circle) {
            circle.classList.toggle("is-hot", on);
            if (on) {
                dotLayer.appendChild(circle);
            }
        }
    }

    function showTooltip(event, text) {
        const box = stage.getBoundingClientRect();
        tooltip.textContent = text;
        tooltip.style.left = event.clientX - box.left + "px";
        tooltip.style.top = event.clientY - box.top + "px";
        tooltip.hidden = false;
    }

    function hideTooltip() {
        tooltip.hidden = true;
    }

    function buildDots() {
        dotLayer = document.createElementNS(NS, "g");
        dotLayer.setAttribute("class", "spot-dots");
        map.svg.appendChild(dotLayer);
        spots.forEach(function (spot, index) {
            if (spot[LAT] === null || spot[LNG] === null) {
                return;
            }
            const xy = project(spot[LAT], spot[LNG]);
            const circle = document.createElementNS(NS, "circle");
            const r = spot[VISITS] ? 3.4 : 2.4;
            circle.setAttribute("cx", xy[0].toFixed(1));
            circle.setAttribute("cy", xy[1].toFixed(1));
            circle.dataset.r = r;
            circle.setAttribute("r", r);
            circle.setAttribute("fill", config.groups[spot[GROUP]].color);
            circle.setAttribute("stroke", "#ffffff");
            circle.classList.add("spot-dot");
            if (spot[MINE]) {
                circle.classList.add("is-mine");
            }
            circle.addEventListener("pointermove", function (event) {
                event.stopPropagation();
                showTooltip(event, spot[NAME] + " · " + nameOf(spot[SLUG]));
            });
            circle.addEventListener("pointerleave", hideTooltip);
            circle.addEventListener("click", function (event) {
                event.stopPropagation();
                window.location.href = spotUrl(spot);
            });
            dotLayer.appendChild(circle);
            dots.set(index, circle);
        });
    }

    Promise.all([
        core.loadShapes(config.shapes),
        fetch(config.dataUrl, { credentials: "same-origin" }).then(function (response) {
            if (!response.ok) {
                throw new Error("spots " + response.status);
            }
            return response.json();
        }),
    ])
        .then(function (results) {
            shapes = results[0];
            spots = results[1].spots || [];
            map = core.buildSvg(shapes, t("Map of tour spots in Bangladesh", "বাংলাদেশের দর্শনীয় স্থানের ম্যাপ"));
            stage.querySelector("[data-map-loading]").remove();
            stage.insertBefore(map.svg, stage.firstChild);
            fullBox = [0, 0, shapes.w, shapes.h];
            currentBox = fullBox;
            buildDots();
            Object.keys(map.paths).forEach(function (slug) {
                const path = map.paths[slug];
                path.setAttribute("tabindex", "0");
                path.setAttribute("aria-label", nameOf(slug));
                path.addEventListener("pointermove", function (event) {
                    showTooltip(event, nameOf(slug) + " · " + num(path.dataset.count || 0) + " " + t("spots", "টি স্পট"));
                });
                path.addEventListener("pointerleave", hideTooltip);
                path.addEventListener("click", function () {
                    selectDistrict(selectedSlug === slug ? "" : slug);
                });
                path.addEventListener("keydown", function (event) {
                    if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        selectDistrict(selectedSlug === slug ? "" : slug);
                    }
                });
            });
            const districtsCovered = new Set(spots.map(function (spot) {
                return spot[SLUG];
            })).size;
            root.querySelectorAll("[data-kpi-spots]").forEach(function (node) {
                node.textContent = num(spots.length);
            });
            root.querySelectorAll("[data-kpi-districts]").forEach(function (node) {
                node.textContent = num(districtsCovered) + "/" + num(64);
            });
            root.querySelectorAll("[data-kpi-mine]").forEach(function (node) {
                node.textContent = num(spots.filter(function (spot) {
                    return spot[MINE];
                }).length);
            });
            const params = new URLSearchParams(window.location.search);
            if (params.get("q")) {
                searchInput.value = params.get("q");
                query = normalize(params.get("q").trim());
            }
            const district = params.get("district");
            if (district && map.paths[district]) {
                selectDistrict(district);
            } else {
                refresh();
            }
        })
        .catch(function () {
            const loading = stage.querySelector("[data-map-loading]");
            if (loading) {
                loading.textContent = t("The map could not load. Please refresh.", "ম্যাপ লোড হয়নি। আবার চেষ্টা করুন।");
            }
        });

    let searchTimer = null;
    searchInput.addEventListener("input", function () {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(function () {
            query = normalize(searchInput.value.trim());
            shown = PAGE_SIZE;
            if (map) {
                refresh();
            }
        }, 150);
    });
    root.querySelectorAll("[data-group]").forEach(function (chip) {
        chip.addEventListener("click", function () {
            group = chip.getAttribute("data-group");
            root.querySelectorAll("[data-group]").forEach(function (other) {
                other.classList.toggle("active", other === chip);
                other.setAttribute("aria-pressed", other === chip ? "true" : "false");
            });
            shown = PAGE_SIZE;
            if (map) {
                refresh();
            }
        });
    });
    if (onlyMine) {
        onlyMine.addEventListener("change", function () {
            shown = PAGE_SIZE;
            if (map) {
                refresh();
            }
        });
    }
    zoomOut.addEventListener("click", function () {
        selectDistrict("");
    });
    showMore.addEventListener("click", function () {
        shown += PAGE_SIZE;
        renderList();
    });
})();
