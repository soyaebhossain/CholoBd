(function () {
    const node = document.getElementById("visitedMap");
    const dataNode = document.getElementById("visited-map-data");
    if (!node || !dataNode || typeof L === "undefined") {
        return;
    }
    const points = JSON.parse(dataNode.textContent || "[]");
    const langNode = document.getElementById("visited-map-lang");
    const isBangla = langNode && langNode.dataset.lang === "bn";

    const map = L.map(node, { scrollWheelZoom: false }).setView([23.7, 90.3], 7);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 12,
        attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);

    const bounds = [];
    points.forEach(function (point) {
        const marker = L.circleMarker([point.lat, point.lng], {
            radius: point.visited ? 11 : 8,
            color: point.visited ? "#14663a" : "#8a978f",
            weight: 2,
            fillColor: point.visited ? "#1f8a4c" : "#b8c4bc",
            fillOpacity: point.visited ? 0.9 : 0.55,
        }).addTo(map);
        const name = isBangla ? point.name_bn : point.name_en;
        const link = document.createElement("a");
        link.href = "/districts/" + encodeURIComponent(point.slug) + "/";
        link.textContent = name;
        marker.bindPopup(link);
        marker.bindTooltip(name);
        bounds.push([point.lat, point.lng]);
    });
    if (bounds.length) {
        map.fitBounds(bounds, { padding: [20, 20] });
    }

    const shareButton = document.getElementById("shareProgress");
    if (shareButton) {
        shareButton.addEventListener("click", function () {
            const text = shareButton.dataset.shareText || "";
            const url = window.location.origin + "/my-bangladesh/";
            if (navigator.share) {
                navigator.share({ title: "Cholo Bd", text: text, url: url }).catch(function () {});
                return;
            }
            if (navigator.clipboard) {
                navigator.clipboard.writeText(text + " " + url).then(function () {
                    shareButton.innerHTML = '<i class="bi bi-check2 me-1"></i>' + (isBangla ? "কপি হয়েছে" : "Link copied");
                });
            }
        });
    }
})();
