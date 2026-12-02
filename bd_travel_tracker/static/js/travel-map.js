/* Cholo Bd personal travel map: district map drawing, editing, photo map and image export. */
(function () {
    "use strict";

    const NS = "http://www.w3.org/2000/svg";
    const EMPTY_FILL = "#e3e9e5";
    const STROKE = "#ffffff";
    const LOCAL_MARKS_KEY = "cholo_map_marks_v1";
    const LOCAL_PHOTOS_KEY = "cholo_map_photos_v1";
    const LOCAL_TITLE_KEY = "cholo_map_title_v1";
    let shapesPromise = null;

    function loadShapes(url) {
        if (!shapesPromise) {
            shapesPromise = fetch(url, { credentials: "same-origin" }).then(function (response) {
                if (!response.ok) {
                    throw new Error("map shapes " + response.status);
                }
                return response.json();
            });
        }
        return shapesPromise;
    }

    function readJson(key, fallback) {
        try {
            const raw = window.localStorage.getItem(key);
            return raw ? JSON.parse(raw) : fallback;
        } catch (error) {
            return fallback;
        }
    }

    function writeJson(key, value) {
        try {
            window.localStorage.setItem(key, JSON.stringify(value));
            return true;
        } catch (error) {
            return false;
        }
    }

    function buildSvg(shapes, label) {
        const svg = document.createElementNS(NS, "svg");
        svg.setAttribute("viewBox", "0 0 " + shapes.w + " " + shapes.h);
        svg.setAttribute("xmlns", NS);
        svg.setAttribute("role", "img");
        svg.setAttribute("aria-label", label || "Bangladesh district map");
        svg.classList.add("bd-map-svg");
        const defs = document.createElementNS(NS, "defs");
        svg.appendChild(defs);
        const group = document.createElementNS(NS, "g");
        svg.appendChild(group);
        const paths = {};
        Object.keys(shapes.districts).forEach(function (slug) {
            const path = document.createElementNS(NS, "path");
            path.setAttribute("d", shapes.districts[slug].d);
            path.setAttribute("data-slug", slug);
            path.setAttribute("stroke", STROKE);
            path.setAttribute("stroke-width", "0.9");
            path.setAttribute("stroke-linejoin", "round");
            path.setAttribute("fill", EMPTY_FILL);
            path.classList.add("bd-district");
            group.appendChild(path);
            paths[slug] = path;
        });
        return { svg: svg, defs: defs, paths: paths };
    }

    function paint(map, state, statuses, options) {
        const opts = options || {};
        const photos = opts.photos || {};
        while (map.defs.firstChild) {
            map.defs.removeChild(map.defs.firstChild);
        }
        Object.keys(map.paths).forEach(function (slug) {
            const path = map.paths[slug];
            const status = state[slug];
            const color = status && statuses[status] ? statuses[status].color : EMPTY_FILL;
            if (opts.photoMode && photos[slug]) {
                const id = "ph-" + slug;
                const pattern = document.createElementNS(NS, "pattern");
                pattern.setAttribute("id", id);
                pattern.setAttribute("patternUnits", "objectBoundingBox");
                pattern.setAttribute("patternContentUnits", "objectBoundingBox");
                pattern.setAttribute("width", "1");
                pattern.setAttribute("height", "1");
                const image = document.createElementNS(NS, "image");
                image.setAttribute("href", photos[slug]);
                image.setAttribute("width", "1");
                image.setAttribute("height", "1");
                image.setAttribute("preserveAspectRatio", "xMidYMid slice");
                pattern.appendChild(image);
                map.defs.appendChild(pattern);
                path.setAttribute("fill", "url(#" + id + ")");
                path.setAttribute("fill-opacity", "1");
            } else {
                path.setAttribute("fill", color);
                path.setAttribute("fill-opacity", opts.photoMode && status ? "0.55" : "1");
            }
            path.classList.toggle("is-marked", Boolean(status));
        });
    }

    function countBeen(state) {
        return Object.keys(state).filter(function (slug) {
            return state[slug] && state[slug] !== "wish";
        }).length;
    }

    function travelScore(state, statuses) {
        return Object.keys(state).reduce(function (sum, slug) {
            const meta = statuses[state[slug]];
            return sum + (meta ? meta.score : 0);
        }, 0);
    }

    function toBanglaDigits(value, isBangla) {
        const text = String(value);
        if (!isBangla) {
            return text;
        }
        return text.replace(/[0-9]/g, function (digit) {
            return "০১২৩৪৫৬৭৮৯"[Number(digit)];
        });
    }

    function downscalePhoto(file) {
        return new Promise(function (resolve, reject) {
            const reader = new FileReader();
            reader.onerror = reject;
            reader.onload = function () {
                const img = new Image();
                img.onerror = reject;
                img.onload = function () {
                    const max = 360;
                    const scale = Math.min(1, max / Math.max(img.width, img.height));
                    const canvas = document.createElement("canvas");
                    canvas.width = Math.round(img.width * scale);
                    canvas.height = Math.round(img.height * scale);
                    canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
                    resolve(canvas.toDataURL("image/jpeg", 0.74));
                };
                img.src = reader.result;
            };
            reader.readAsDataURL(file);
        });
    }

    function svgToImage(svg, width, height) {
        const clone = svg.cloneNode(true);
        clone.setAttribute("width", width);
        clone.setAttribute("height", height);
        const markup = new XMLSerializer().serializeToString(clone);
        const blob = new Blob([markup], { type: "image/svg+xml;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        return new Promise(function (resolve, reject) {
            const img = new Image();
            img.onload = function () {
                URL.revokeObjectURL(url);
                resolve(img);
            };
            img.onerror = function (error) {
                URL.revokeObjectURL(url);
                reject(error);
            };
            img.src = url;
        });
    }

    function roundRect(ctx, x, y, w, h, r) {
        ctx.beginPath();
        ctx.moveTo(x + r, y);
        ctx.arcTo(x + w, y, x + w, y + h, r);
        ctx.arcTo(x + w, y + h, x, y + h, r);
        ctx.arcTo(x, y + h, x, y, r);
        ctx.arcTo(x, y, x + w, y, r);
        ctx.closePath();
    }

    /* Draws a 1080x1350 share card: title, map, stats and legend. */
    function renderShareCard(map, shapes, state, statuses, info) {
        const W = 1080;
        const H = 1350;
        const canvas = document.createElement("canvas");
        canvas.width = W;
        canvas.height = H;
        const ctx = canvas.getContext("2d");
        const font = info.isBangla ? '"Hind Siliguri", "Manrope", sans-serif' : '"Manrope", "Hind Siliguri", sans-serif';

        const bg = ctx.createLinearGradient(0, 0, W, H);
        bg.addColorStop(0, "#f3faf5");
        bg.addColorStop(1, "#dcefe3");
        ctx.fillStyle = bg;
        ctx.fillRect(0, 0, W, H);

        ctx.fillStyle = "#0b5d3b";
        ctx.font = "700 30px " + font;
        ctx.fillText("CHOLO BD", 72, 96);
        ctx.fillStyle = "#12261b";
        ctx.font = "800 58px " + font;
        ctx.fillText(info.title, 72, 168, W - 144);

        const been = countBeen(state);
        ctx.font = "600 30px " + font;
        ctx.fillStyle = "#3d5447";
        ctx.fillText(info.subtitle(been), 72, 218, W - 144);

        const mapBoxH = 920;
        const mapBoxW = Math.round((mapBoxH * shapes.w) / shapes.h);
        const mapX = 48;
        const mapY = 270;
        return svgToImage(map.svg, mapBoxW, mapBoxH).then(function (img) {
            ctx.drawImage(img, mapX, mapY, mapBoxW, mapBoxH);

            // stats column on the right (the Bay of Bengal side of the map)
            const colX = mapX + mapBoxW + 36;
            let y = 340;
            ctx.textBaseline = "alphabetic";
            Object.keys(statuses).forEach(function (key) {
                const count = Object.keys(state).filter(function (slug) {
                    return state[slug] === key;
                }).length;
                ctx.fillStyle = statuses[key].color;
                roundRect(ctx, colX, y - 30, 38, 38, 10);
                ctx.fill();
                ctx.fillStyle = "#12261b";
                ctx.font = "700 30px " + font;
                ctx.fillText(toBanglaDigits(count, info.isBangla), colX + 54, y);
                ctx.font = "500 24px " + font;
                ctx.fillStyle = "#3d5447";
                ctx.fillText(statuses[key][info.isBangla ? "bn" : "en"], colX + 54, y + 30, W - colX - 80);
                y += 96;
            });
            ctx.fillStyle = "#0b5d3b";
            ctx.font = "800 64px " + font;
            ctx.fillText(toBanglaDigits(travelScore(state, statuses), info.isBangla), colX, y + 50);
            ctx.font = "600 24px " + font;
            ctx.fillStyle = "#3d5447";
            ctx.fillText(info.scoreLabel, colX, y + 84, W - colX - 40);

            ctx.fillStyle = "#12261b";
            ctx.font = "700 28px " + font;
            ctx.fillText(info.footer, 72, H - 76, W - 144);
            ctx.font = "400 18px " + font;
            ctx.fillStyle = "#5b7064";
            ctx.fillText("Boundaries: geoBoundaries, CC BY 4.0", 72, H - 44);
            return canvas;
        });
    }

    function canvasToBlob(canvas) {
        return new Promise(function (resolve) {
            canvas.toBlob(resolve, "image/png");
        });
    }

    function csrfToken(root) {
        const input = (root || document).querySelector("input[name=csrfmiddlewaretoken]");
        return input ? input.value : "";
    }

    /* ---------- Studio (My travel map page) ---------- */
    function initStudio(root) {
        const configNode = document.getElementById("travel-map-config");
        if (!configNode) {
            return;
        }
        const config = JSON.parse(configNode.textContent || "{}");
        const isBangla = root.dataset.lang === "bn";
        const t = function (en, bn) {
            return isBangla ? bn : en;
        };
        const statuses = config.statuses;
        const editable = Boolean(config.editable);
        const loggedIn = Boolean(config.saveUrl);
        let state = Object.assign({}, config.state || {});
        const fromTrips = new Set(config.fromTrips || []);
        if (editable && !loggedIn) {
            state = Object.assign(state, readJson(LOCAL_MARKS_KEY, {}));
        }
        let photos = editable ? readJson(LOCAL_PHOTOS_KEY, {}) : {};
        let photoMode = false;
        let activeSlug = null;

        const stage = root.querySelector("[data-map-stage]");
        const tooltip = root.querySelector("[data-map-tooltip]");
        const picker = root.querySelector("[data-map-picker]");
        const titleInput = root.querySelector("[data-map-title]");
        const photoInput = root.querySelector("[data-photo-input]");
        if (titleInput && editable) {
            const savedTitle = loggedIn ? titleInput.value : readJson(LOCAL_TITLE_KEY, "");
            if (savedTitle) {
                titleInput.value = savedTitle;
            }
            titleInput.addEventListener("input", function () {
                if (!loggedIn) {
                    writeJson(LOCAL_TITLE_KEY, titleInput.value.slice(0, 80));
                }
            });
        }

        function nameOf(slug) {
            const names = config.names[slug] || [slug, slug];
            return isBangla ? names[1] : names[0];
        }

        function refreshStats() {
            const been = countBeen(state);
            root.querySelectorAll("[data-stat-been]").forEach(function (node) {
                node.textContent = toBanglaDigits(been, isBangla);
            });
            root.querySelectorAll("[data-stat-score]").forEach(function (node) {
                node.textContent = toBanglaDigits(travelScore(state, statuses), isBangla);
            });
            root.querySelectorAll("[data-stat-percent]").forEach(function (node) {
                node.textContent = toBanglaDigits(Math.round((100 * been) / 64), isBangla) + "%";
            });
            root.querySelectorAll("[data-ring]").forEach(function (node) {
                node.style.setProperty("--value", Math.round((100 * been) / 64));
            });
            root.querySelectorAll("[data-status-count]").forEach(function (node) {
                const key = node.getAttribute("data-status-count");
                const count = Object.keys(state).filter(function (slug) {
                    return state[slug] === key;
                }).length;
                node.textContent = toBanglaDigits(count, isBangla);
            });
        }

        function setStatus(slug, status) {
            if (status) {
                state[slug] = status;
            } else {
                delete state[slug];
            }
            repaint();
            if (!editable) {
                return;
            }
            if (!loggedIn) {
                const local = {};
                Object.keys(state).forEach(function (key) {
                    local[key] = state[key];
                });
                writeJson(LOCAL_MARKS_KEY, local);
                return;
            }
            const body = {};
            body[slug] = status || "";
            saveMarks(body);
        }

        function saveMarks(marks) {
            const indicator = root.querySelector("[data-save-state]");
            if (indicator) {
                indicator.textContent = t("Saving…", "সেভ হচ্ছে…");
            }
            return fetch(config.saveUrl, {
                method: "POST",
                credentials: "same-origin",
                headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken(root) },
                body: JSON.stringify({ marks: marks }),
            })
                .then(function (response) {
                    return response.json().then(function (data) {
                        if (!response.ok || !data.ok) {
                            throw new Error(data.error || "save failed");
                        }
                        return data;
                    });
                })
                .then(function (data) {
                    state = data.state;
                    fromTrips.clear();
                    (data.fromTrips || []).forEach(function (slug) {
                        fromTrips.add(slug);
                    });
                    repaint();
                    if (indicator) {
                        indicator.textContent = t("Saved", "সেভ হয়েছে");
                    }
                })
                .catch(function () {
                    if (indicator) {
                        indicator.textContent = t("Could not save. Check your connection.", "সেভ হয়নি। ইন্টারনেট দেখুন।");
                    }
                });
        }

        let map = null;
        let shapes = null;

        function repaint() {
            if (map) {
                paint(map, state, statuses, { photoMode: photoMode, photos: photos });
            }
            refreshStats();
        }

        function hidePicker() {
            if (picker) {
                picker.hidden = true;
            }
            if (activeSlug && map && map.paths[activeSlug]) {
                map.paths[activeSlug].classList.remove("is-active");
            }
            activeSlug = null;
        }

        function openPicker(slug, clientX, clientY) {
            if (!picker) {
                return;
            }
            hidePicker();
            activeSlug = slug;
            map.paths[slug].classList.add("is-active");
            picker.querySelector("[data-picker-name]").textContent = nameOf(slug);
            const note = picker.querySelector("[data-picker-note]");
            note.hidden = !fromTrips.has(slug);
            picker.querySelectorAll("[data-set-status]").forEach(function (button) {
                const pressed = button.getAttribute("data-set-status") === (state[slug] || "");
                button.setAttribute("aria-pressed", pressed ? "true" : "false");
            });
            const guideLink = picker.querySelector("[data-picker-guide]");
            guideLink.href = "/districts/" + encodeURIComponent(slug) + "/";
            const photoRow = picker.querySelector("[data-picker-photo]");
            photoRow.hidden = !photoMode;
            picker.querySelector("[data-remove-photo]").hidden = !photos[slug];
            picker.hidden = false;
            const box = stage.getBoundingClientRect();
            const pw = picker.offsetWidth;
            const ph = picker.offsetHeight;
            let left = clientX - box.left + 12;
            let top = clientY - box.top + 12;
            if (left + pw > box.width) {
                left = Math.max(4, clientX - box.left - pw - 12);
            }
            if (top + ph > box.height) {
                top = Math.max(4, box.height - ph - 4);
            }
            picker.style.left = left + "px";
            picker.style.top = top + "px";
            const first = picker.querySelector("[aria-pressed=true]") || picker.querySelector("[data-set-status]");
            if (first) {
                first.focus({ preventScroll: true });
            }
        }

        loadShapes(config.shapes)
            .then(function (data) {
                shapes = data;
                map = buildSvg(shapes, t("Bangladesh district map", "বাংলাদেশের জেলা ম্যাপ"));
                stage.querySelector("[data-map-loading]")?.remove();
                stage.insertBefore(map.svg, stage.firstChild);
                Object.keys(map.paths).forEach(function (slug) {
                    const path = map.paths[slug];
                    path.setAttribute("tabindex", "0");
                    path.setAttribute("aria-label", nameOf(slug));
                    path.addEventListener("pointermove", function (event) {
                        if (!tooltip) {
                            return;
                        }
                        const box = stage.getBoundingClientRect();
                        const status = state[slug];
                        tooltip.textContent = nameOf(slug) + (status ? " · " + statuses[status][isBangla ? "bn" : "en"] : "");
                        tooltip.style.left = event.clientX - box.left + "px";
                        tooltip.style.top = event.clientY - box.top + "px";
                        tooltip.hidden = false;
                    });
                    path.addEventListener("pointerleave", function () {
                        if (tooltip) {
                            tooltip.hidden = true;
                        }
                    });
                    if (editable) {
                        path.addEventListener("click", function (event) {
                            event.stopPropagation();
                            openPicker(slug, event.clientX, event.clientY);
                        });
                        path.addEventListener("keydown", function (event) {
                            if (event.key === "Enter" || event.key === " ") {
                                event.preventDefault();
                                const rect = path.getBoundingClientRect();
                                openPicker(slug, rect.left + rect.width / 2, rect.top + rect.height / 2);
                            }
                        });
                    } else {
                        path.addEventListener("click", function () {
                            window.location.href = "/districts/" + encodeURIComponent(slug) + "/";
                        });
                    }
                });
                repaint();
            })
            .catch(function () {
                const loading = stage.querySelector("[data-map-loading]");
                if (loading) {
                    loading.textContent = t("The map could not load. Please refresh.", "ম্যাপ লোড হয়নি। আবার চেষ্টা করুন।");
                }
            });

        if (picker) {
            picker.addEventListener("click", function (event) {
                event.stopPropagation();
                const button = event.target.closest("[data-set-status]");
                if (button && activeSlug) {
                    setStatus(activeSlug, button.getAttribute("data-set-status"));
                    hidePicker();
                }
            });
            picker.querySelector("[data-picker-close]").addEventListener("click", hidePicker);
            picker.querySelector("[data-add-photo]").addEventListener("click", function () {
                if (photoInput && activeSlug) {
                    photoInput.dataset.slug = activeSlug;
                    photoInput.click();
                }
            });
            picker.querySelector("[data-remove-photo]").addEventListener("click", function () {
                if (activeSlug) {
                    delete photos[activeSlug];
                    writeJson(LOCAL_PHOTOS_KEY, photos);
                    hidePicker();
                    repaint();
                }
            });
            document.addEventListener("click", function (event) {
                if (!picker.hidden && !picker.contains(event.target)) {
                    hidePicker();
                }
            });
            document.addEventListener("keydown", function (event) {
                if (event.key === "Escape") {
                    hidePicker();
                }
            });
        }

        if (photoInput) {
            photoInput.addEventListener("change", function () {
                const file = photoInput.files && photoInput.files[0];
                const slug = photoInput.dataset.slug;
                photoInput.value = "";
                if (!file || !slug) {
                    return;
                }
                downscalePhoto(file)
                    .then(function (dataUrl) {
                        photos[slug] = dataUrl;
                        if (!writeJson(LOCAL_PHOTOS_KEY, photos)) {
                            delete photos[slug];
                            window.alert(t("This browser is out of space for more photos.", "এই ব্রাউজারে আর ছবি রাখার জায়গা নেই।"));
                        }
                        if (!state[slug]) {
                            setStatus(slug, "visited");
                        }
                        hidePicker();
                        repaint();
                    })
                    .catch(function () {});
            });
        }

        root.querySelectorAll("[data-map-mode]").forEach(function (button) {
            button.addEventListener("click", function () {
                photoMode = button.getAttribute("data-map-mode") === "photo";
                root.querySelectorAll("[data-map-mode]").forEach(function (other) {
                    other.classList.toggle("active", other === button);
                    other.setAttribute("aria-pressed", other === button ? "true" : "false");
                });
                const hint = root.querySelector("[data-photo-hint]");
                if (hint) {
                    hint.hidden = !photoMode;
                }
                hidePicker();
                repaint();
            });
        });

        const downloadButton = root.querySelector("[data-download-map]");
        if (downloadButton) {
            downloadButton.addEventListener("click", function () {
                if (!map) {
                    return;
                }
                const original = downloadButton.innerHTML;
                downloadButton.disabled = true;
                const title = (titleInput && titleInput.value.trim()) || config.title || t("My Bangladesh map", "আমার বাংলাদেশ ম্যাপ");
                renderShareCard(map, shapes, state, statuses, {
                    isBangla: isBangla,
                    title: title,
                    subtitle: function (been) {
                        return isBangla
                            ? "৬৪ জেলার মধ্যে " + toBanglaDigits(been, true) + "টি জেলা ঘোরা হয়েছে"
                            : been + " of 64 districts explored";
                    },
                    scoreLabel: t("travel score", "ভ্রমণ স্কোর"),
                    footer: t("Make your own map at ", "নিজের ম্যাপ বানান ") + window.location.host,
                })
                    .then(canvasToBlob)
                    .then(function (blob) {
                        const file = new File([blob], "cholobd-map.png", { type: "image/png" });
                        if (navigator.canShare && navigator.canShare({ files: [file] }) && window.matchMedia("(pointer: coarse)").matches) {
                            return navigator.share({ files: [file], title: title }).catch(function () {});
                        }
                        const link = document.createElement("a");
                        link.href = URL.createObjectURL(blob);
                        link.download = "cholobd-map.png";
                        document.body.appendChild(link);
                        link.click();
                        link.remove();
                        setTimeout(function () {
                            URL.revokeObjectURL(link.href);
                        }, 4000);
                    })
                    .catch(function () {
                        window.alert(t("Could not create the image. Please try again.", "ছবি তৈরি হয়নি। আবার চেষ্টা করুন।"));
                    })
                    .finally(function () {
                        downloadButton.disabled = false;
                        downloadButton.innerHTML = original;
                    });
            });
        }

        const shareForm = root.querySelector("[data-share-form]");
        if (shareForm) {
            shareForm.addEventListener("change", function (event) {
                if (event.target.name === "is_public") {
                    submitShare();
                }
            });
            shareForm.addEventListener("submit", function (event) {
                event.preventDefault();
                submitShare();
            });
            const copyButton = shareForm.querySelector("[data-copy-link]");
            if (copyButton) {
                copyButton.addEventListener("click", function () {
                    const input = shareForm.querySelector("[data-share-url]");
                    if (!input.value) {
                        return;
                    }
                    if (navigator.share && window.matchMedia("(pointer: coarse)").matches) {
                        navigator.share({ title: "Cholo Bd", url: input.value }).catch(function () {});
                        return;
                    }
                    input.select();
                    (navigator.clipboard ? navigator.clipboard.writeText(input.value) : Promise.reject())
                        .then(function () {
                            copyButton.innerHTML = '<i class="bi bi-check2"></i> ' + t("Copied", "কপি হয়েছে");
                        })
                        .catch(function () {});
                });
            }
        }

        function submitShare() {
            const data = new FormData(shareForm);
            data.set("is_public", shareForm.querySelector("[name=is_public]").checked ? "1" : "0");
            data.set("title", titleInput ? titleInput.value : "");
            fetch(shareForm.action, { method: "POST", body: data, credentials: "same-origin" })
                .then(function (response) {
                    return response.json();
                })
                .then(function (result) {
                    const row = shareForm.querySelector("[data-share-row]");
                    const input = shareForm.querySelector("[data-share-url]");
                    input.value = result.share_url || "";
                    row.hidden = !result.share_url;
                })
                .catch(function () {});
        }
        if (titleInput && shareForm) {
            titleInput.addEventListener("change", function () {
                if (shareForm.querySelector("[name=is_public]").checked) {
                    submitShare();
                }
            });
        }

        // Marks made before logging in can be saved to the account in one go.
        const importBox = root.querySelector("[data-import-local]");
        if (importBox && loggedIn) {
            const local = readJson(LOCAL_MARKS_KEY, {});
            const pending = {};
            Object.keys(local).forEach(function (slug) {
                if (config.names[slug] && statuses[local[slug]] && state[slug] !== local[slug]) {
                    pending[slug] = local[slug];
                }
            });
            const count = Object.keys(pending).length;
            if (count) {
                importBox.hidden = false;
                importBox.querySelector("[data-import-count]").textContent = toBanglaDigits(count, isBangla);
                importBox.querySelector("[data-import-yes]").addEventListener("click", function () {
                    saveMarks(pending).then(function () {
                        writeJson(LOCAL_MARKS_KEY, {});
                        importBox.hidden = true;
                    });
                });
                importBox.querySelector("[data-import-no]").addEventListener("click", function () {
                    writeJson(LOCAL_MARKS_KEY, {});
                    importBox.hidden = true;
                });
            }
        }

        const resetButton = root.querySelector("[data-reset-local]");
        if (resetButton) {
            resetButton.addEventListener("click", function () {
                if (!window.confirm(t("Clear all districts you marked on this device?", "এই ডিভাইসে মার্ক করা সব জেলা মুছে ফেলবেন?"))) {
                    return;
                }
                state = {};
                writeJson(LOCAL_MARKS_KEY, {});
                repaint();
            });
        }
    }

    /* ---------- Homepage preview card ---------- */
    function initPreview(card) {
        const configNode = document.getElementById("hero-map-config");
        if (!configNode) {
            return;
        }
        const config = JSON.parse(configNode.textContent || "{}");
        const isBangla = card.dataset.lang === "bn";
        let state = config.state || {};
        let isDemo = Boolean(config.demo);
        if (!config.loggedIn) {
            const local = readJson(LOCAL_MARKS_KEY, {});
            if (Object.keys(local).length) {
                state = local;
                isDemo = false;
            }
        }
        const stage = card.querySelector("[data-map-stage]");
        loadShapes(config.shapes)
            .then(function (shapes) {
                const map = buildSvg(shapes, card.getAttribute("aria-label"));
                stage.innerHTML = "";
                stage.appendChild(map.svg);
                paint(map, state, config.statuses, {});
                if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
                    Object.keys(map.paths).forEach(function (slug, index) {
                        if (state[slug]) {
                            map.paths[slug].classList.add("is-anim");
                            map.paths[slug].style.animationDelay = (120 + index * 18) + "ms";
                        }
                    });
                }
                const been = countBeen(state);
                card.querySelectorAll("[data-ring]").forEach(function (node) {
                    node.style.setProperty("--value", Math.round((100 * been) / 64));
                });
                card.querySelectorAll("[data-stat-been]").forEach(function (node) {
                    node.textContent = toBanglaDigits(been, isBangla);
                });
                card.querySelectorAll("[data-stat-score]").forEach(function (node) {
                    node.textContent = toBanglaDigits(travelScore(state, config.statuses), isBangla);
                });
                card.querySelectorAll("[data-demo-only]").forEach(function (node) {
                    node.hidden = !isDemo;
                });
                card.querySelectorAll("[data-own-only]").forEach(function (node) {
                    node.hidden = isDemo;
                });
            })
            .catch(function () {
                card.hidden = true;
            });
    }

    window.CholoMapCore = { loadShapes: loadShapes, buildSvg: buildSvg, toBanglaDigits: toBanglaDigits };

    document.querySelectorAll("[data-travel-map]").forEach(initStudio);
    document.querySelectorAll("[data-map-preview]").forEach(initPreview);
})();
