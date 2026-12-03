(function () {
    "use strict";

    document.querySelectorAll("[data-profile-share]").forEach((box) => {
        const input = box.querySelector("[data-share-url]");
        const copyButton = box.querySelector("[data-share-copy]");
        const shareButton = box.querySelector("[data-share-native]");
        if (!input) return;

        input.addEventListener("focus", () => input.select());

        if (copyButton) {
            const label = copyButton.querySelector("span");
            const original = label ? label.textContent : "";
            copyButton.addEventListener("click", async () => {
                try {
                    await navigator.clipboard.writeText(input.value);
                } catch (error) {
                    input.select();
                    document.execCommand("copy");
                }
                if (label) {
                    label.textContent = copyButton.dataset.copiedText || original;
                    setTimeout(() => { label.textContent = original; }, 1800);
                }
            });
        }

        if (shareButton && navigator.share) {
            shareButton.hidden = false;
            shareButton.addEventListener("click", () => {
                navigator.share({title: shareButton.dataset.shareTitle || document.title, url: input.value}).catch(() => {});
            });
        }
    });
})();
