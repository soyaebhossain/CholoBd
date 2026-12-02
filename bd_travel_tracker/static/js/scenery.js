// Gentle depth effect for the background scenery: each layer moves a little
// with scroll and pointer, nearer layers move more. Disabled for reduced motion.
(function () {
    const layers = Array.prototype.slice.call(document.querySelectorAll(".scenery-layer"));
    if (!layers.length || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        return;
    }
    let pointerX = 0;
    let ticking = false;

    function render() {
        const scroll = Math.min(window.scrollY || 0, 1600);
        layers.forEach(function (layer) {
            const depth = Number(layer.dataset.depth || 0);
            const y = scroll * depth * 0.04;
            const x = pointerX * depth * 18;
            layer.style.transform = "translate3d(" + x.toFixed(1) + "px," + y.toFixed(1) + "px,0)";
        });
        ticking = false;
    }

    function request() {
        if (!ticking) {
            ticking = true;
            window.requestAnimationFrame(render);
        }
    }

    window.addEventListener("scroll", request, { passive: true });
    if (window.matchMedia("(pointer: fine)").matches) {
        window.addEventListener("pointermove", function (event) {
            pointerX = (event.clientX / window.innerWidth - 0.5) * -1;
            request();
        }, { passive: true });
    }
    render();
})();
